"""Codificador aritmetico de rango: el que convierte ``P(token | contexto)`` en bytes.

# Por que existe este fichero

La NCM produce una distribucion sobre 4096 subpalabras. Una distribucion no
comprime por si sola: hace falta un codificador que la **use**. Este modulo es ese
codificador, y no depende de nada externo.

# La distincion que importa, y que el ADR 0027 dejo abierta

El ADR 0027 cerro la NCM como **compresor standalone**, entendido como «codificar
los bytes del tokenizador y contar el resultado, incluyendo su cuantizacion». Este
modulo mide otra cosa: la **entropia cruzada del modelo de lenguaje** convertida en
bits reales por un codificador aritmetico. Son dos preguntas distintas:

- ADR 0027: «¿el pipeline NCM completo comprime mejor que zstd?» -> no.
- Este modulo: «¿la distribucion del modelo es una buena distribucion para
  codificar?» -> se mide aqui, y el resultado se publica con sus condiciones.

# Por que el codificador clasico E1/E2/E3 y no un rango-codificador

Se intentaron **dos versiones** antes de esta y las dos tenian defectos medidos:

1. **Rango-codificador de 32 bits con normalizacion por rango.** Fallo con
   ``codigo - bajo`` negativo en cuanto ``bajo`` cruzaba los 32 bits: 3 de 12 tests.
2. **Variante *carryless* de Subbotin con estado de 64 bits.** Paso los tests
   cortos y fallo el roundtrip de 200 simbolos: divergia en el simbolo 38. El
   reajuste de cola ``rango = -bajo mod SUELO`` puede valer cero y entonces el
   estado no avanza.

La version de este fichero es el **codificador aritmetico clasico** con las tres
renormalizaciones E1 (bit bajo), E2 (bit alto) y E3 (subintervalo central con cuenta
de pendientes). Es mas codigo y mas lento, pero cada rama esta demostrada y el
desbordamiento no existe porque el intervalo nunca sale de ``[0, 2**BITS)``.

# Precaucion de uso

Escribe **bit a bit**, asi que es lento en Python puro: sirve para medir y para
archivar, no para un camino caliente. La nota de rendimiento esta en
``docs/benchmarks/ncm-entropy.md``.
"""

from __future__ import annotations

from dataclasses import dataclass

# Bits del intervalo. 32 basta y es lo que usa la literatura; el estado es un par
# (bajo, alto) que nunca sale de [0, 2**32).
BITS = 32
TOTAL_ESTADO = 1 << BITS
MITAD = TOTAL_ESTADO >> 1
CUARTO = MITAD >> 1
TRES_CUARTOS = CUARTO * 3

# Precision de las frecuencias acumuladas. Con 4096 simbolos, cada uno recibe al
# menos 1 unidad; ``2**16`` deja ~16 de media.
BITS_PRECISION = 16
TOTAL_FRECUENCIAS = 1 << BITS_PRECISION


class EntropyCodingError(ValueError):
    """El flujo de entrada no se puede codificar o descodificar."""


@dataclass(frozen=True, slots=True)
class TablaDeFrecuencias:
    """Frecuencias acumuladas de una distribucion sobre ``n`` simbolos."""

    acumulada: tuple[int, ...]

    def __post_init__(self) -> None:
        if len(self.acumulada) < 2:
            raise EntropyCodingError("la tabla necesita al menos un simbolo")
        if self.acumulada[0] != 0:
            raise EntropyCodingError("la acumulada tiene que empezar en 0")
        anterior = self.acumulada[0]
        for valor in self.acumulada[1:]:
            if valor <= anterior:
                raise EntropyCodingError("la acumulada tiene que ser estrictamente creciente")
            anterior = valor
        if self.acumulada[-1] != TOTAL_FRECUENCIAS:
            raise EntropyCodingError(
                f"la acumulada tiene que terminar en {TOTAL_FRECUENCIAS}, termina en "
                f"{self.acumulada[-1]}"
            )

    @property
    def simbolos(self) -> int:
        """Cuantos simbolos describe la tabla."""
        return len(self.acumulada) - 1

    @classmethod
    def desde_probabilidades(cls, probabilidades: list[float]) -> TablaDeFrecuencias:
        """Cuantiza una distribucion de probabilidad a frecuencias enteras.

        Cada simbolo recibe **al menos una unidad**, porque uno con frecuencia cero
        nunca podria codificarse y el roundtrip dejaria de ser exacto. Ese suelo
        castiga a los simbolos improbables, asi que la cifra medida es
        **pesimista** respecto al modelo: el lado seguro por el que equivocarse.

        Raises:
            EntropyCodingError: Si la lista esta vacia, tiene valores negativos o
                su suma no es positiva.
        """
        if not probabilidades:
            raise EntropyCodingError("distribucion vacia")
        if any(p < 0.0 for p in probabilidades):
            raise EntropyCodingError("hay probabilidades negativas")
        suma = sum(probabilidades)
        if suma <= 0.0:
            raise EntropyCodingError("la distribucion suma cero")

        n = len(probabilidades)
        if n > TOTAL_FRECUENCIAS:
            raise EntropyCodingError(
                f"{n} simbolos no caben en {TOTAL_FRECUENCIAS} unidades de frecuencia"
            )
        sobrante = TOTAL_FRECUENCIAS - n
        crudas = [p / suma * sobrante for p in probabilidades]
        enteras = [1 + int(c) for c in crudas]
        falta = TOTAL_FRECUENCIAS - sum(enteras)
        if falta > 0:
            orden = sorted(range(n), key=lambda i: crudas[i] - int(crudas[i]), reverse=True)
            for i in orden[:falta]:
                enteras[i] += 1
        elif falta < 0:
            orden = sorted(range(n), key=lambda i: enteras[i], reverse=True)
            for i in orden:
                if falta == 0:
                    break
                quitar = min(enteras[i] - 1, -falta)
                enteras[i] -= quitar
                falta += quitar
            if falta != 0:
                raise EntropyCodingError("no se pudo repartir la cuantizacion")

        acumulada = [0]
        total = 0
        for valor in enteras:
            total += valor
            acumulada.append(total)
        return cls(tuple(acumulada))

    def buscar(self, valor: int) -> int:
        """Simbolo cuyo intervalo contiene ``valor`` en ``[0, TOTAL)``.

        Busqueda binaria: con 4096 simbolos, lineal seria doce veces mas lenta.
        """
        if not 0 <= valor < TOTAL_FRECUENCIAS:
            raise EntropyCodingError(f"valor {valor} fuera de [0, {TOTAL_FRECUENCIAS})")
        bajo, alto = 0, self.simbolos
        while bajo < alto:
            medio = (bajo + alto) // 2
            if self.acumulada[medio + 1] <= valor:
                bajo = medio + 1
            else:
                alto = medio
        return bajo


class CodificadorDeRango:
    """Codificador aritmetico clasico con renormalizacion E1/E2/E3.

    Example:
        >>> codificador = CodificadorDeRango()
        >>> tabla = TablaDeFrecuencias.desde_probabilidades([0.5, 0.5])
        >>> codificador.codificar(tabla, 1)
        >>> codificador.codificar(tabla, 0)
        >>> len(codificador.terminar()) >= 1
        True
    """

    def __init__(self) -> None:
        self.bajo = 0
        self.alto = TOTAL_ESTADO - 1
        self.pendientes = 0
        self.bits = bytearray()

    def _emitir(self, bit: int) -> None:
        self.bits.append(1 if bit else 0)

    def _emitir_con_pendientes(self, bit: int) -> None:
        self._emitir(bit)
        contrario = 1 - bit
        for _ in range(self.pendientes):
            self._emitir(contrario)
        self.pendientes = 0

    def codificar(self, tabla: TablaDeFrecuencias, simbolo: int) -> None:
        """Estrecha el intervalo al de ``simbolo`` y renorma.

        Raises:
            EntropyCodingError: Si el simbolo no esta en la tabla.
        """
        if not 0 <= simbolo < tabla.simbolos:
            raise EntropyCodingError(f"simbolo {simbolo} fuera de la tabla")

        rango = self.alto - self.bajo + 1
        self.alto = self.bajo + rango * tabla.acumulada[simbolo + 1] // TOTAL_FRECUENCIAS - 1
        self.bajo = self.bajo + rango * tabla.acumulada[simbolo] // TOTAL_FRECUENCIAS

        while True:
            if self.alto < MITAD:
                self._emitir_con_pendientes(0)
            elif self.bajo >= MITAD:
                self._emitir_con_pendientes(1)
                self.bajo -= MITAD
                self.alto -= MITAD
            elif self.bajo >= CUARTO and self.alto < TRES_CUARTOS:
                self.pendientes += 1
                self.bajo -= CUARTO
                self.alto -= CUARTO
            else:
                break
            self.bajo <<= 1
            self.alto = (self.alto << 1) | 1

    def terminar(self) -> bytes:
        """Emite el intervalo final y lo empaqueta en bytes.

        Se emite un bit que distingue el intervalo y despues los pendientes, que es
        el cierre estandar: cualquier valor dentro del intervalo reconstruye la
        secuencia, asi que no hace falta precisar mas.
        """
        self.pendientes += 1
        if self.bajo < CUARTO:
            self._emitir_con_pendientes(0)
        else:
            self._emitir_con_pendientes(1)
        # Empaquetado a bytes, rellenando con ceros.
        salida = bytearray()
        for inicio in range(0, len(self.bits), 8):
            byte = 0
            for bit in self.bits[inicio : inicio + 8]:
                byte = (byte << 1) | bit
            byte <<= max(0, 8 - len(self.bits[inicio : inicio + 8]))
            salida.append(byte)
        return bytes(salida)


class DescodificadorDeRango:
    """Inverso exacto de :class:`CodificadorDeRango`."""

    def __init__(self, datos: bytes) -> None:
        self.datos = datos
        self.posicion_bit = 0
        self.bajo = 0
        self.alto = TOTAL_ESTADO - 1
        self.valor = 0
        for _ in range(BITS):
            self.valor = (self.valor << 1) | self._siguiente()

    def _siguiente(self) -> int:
        indice_byte = self.posicion_bit // 8
        if indice_byte >= len(self.datos):
            self.posicion_bit += 1
            return 0
        desplazamiento = 7 - (self.posicion_bit % 8)
        bit = (self.datos[indice_byte] >> desplazamiento) & 1
        self.posicion_bit += 1
        return bit

    def descodificar(self, tabla: TablaDeFrecuencias) -> int:
        """Devuelve el siguiente simbolo.

        Raises:
            EntropyCodingError: Si el flujo no corresponde al modelo.
        """
        rango = self.alto - self.bajo + 1
        if rango <= 0:
            raise EntropyCodingError("intervalo vacio: el flujo esta corrupto")
        desplazado = ((self.valor - self.bajo + 1) * TOTAL_FRECUENCIAS - 1) // rango
        if not 0 <= desplazado < TOTAL_FRECUENCIAS:
            raise EntropyCodingError(
                f"el valor {desplazado} cae fuera de la tabla: el flujo no corresponde "
                "a este modelo"
            )
        simbolo = tabla.buscar(desplazado)

        self.alto = self.bajo + rango * tabla.acumulada[simbolo + 1] // TOTAL_FRECUENCIAS - 1
        self.bajo = self.bajo + rango * tabla.acumulada[simbolo] // TOTAL_FRECUENCIAS

        while True:
            if self.alto < MITAD:
                pass
            elif self.bajo >= MITAD:
                self.bajo -= MITAD
                self.alto -= MITAD
                self.valor -= MITAD
            elif self.bajo >= CUARTO and self.alto < TRES_CUARTOS:
                self.bajo -= CUARTO
                self.alto -= CUARTO
                self.valor -= CUARTO
            else:
                break
            self.bajo <<= 1
            self.alto = (self.alto << 1) | 1
            self.valor = (self.valor << 1) | self._siguiente()
        return simbolo
