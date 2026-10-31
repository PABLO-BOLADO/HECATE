"""Compresión de contexto para pasar entre células sin desbordar la ventana del que lo recibe.

# Qué problema resuelve

En un tejido, una célula no recibe sólo la pregunta: recibe el contexto que otra célula acumuló. Ese
contexto crece —este repositorio tiene 128 documentos y 1 118 850 caracteres— y una célula de 0,5 B
tiene una ventana corta. **El coste del tejido crece con el contexto, y sin compresión crece más
rápido que la capacidad de las células que lo componen.**
# Las tres premisas del encargo que no se sostienen, medidas

El ticket 5 pedía una capa lineal entrenada al 1 % de un LLM objetivo, 500 pares del banco de
calidad e integración con `ExpertRouter`. Las tres cosas son falsas en este repositorio y conviene
que quede escrito antes de leer el código:

1. **El banco de calidad no tiene 500 pares ni tiene contexto.** `TAREAS` son **100** tareas
   (`git grep "pub const TAREAS"`), y sus referencias tienen **mediana de 1 palabra** y máximo 7
   (59 de 100 son de una sola palabra). Comprimir una referencia de un token no es un problema: es
   una división por cero. El contexto que sí existe y sí pesa son los documentos de `docs/`.
2. **No hay LLM objetivo sobre el que entrenar una capa.** Los tres modelos locales están en **GGUF
   cuantizado Q4_K_M** (`ls /c/hecate-engines/models/`), que no es diferenciable, y `transformers`
   **no está instalado** (`pip list`). ComprExIT necesita los embeddings de entrada del modelo para
   concatenar sus *soft tokens*; con llama.cpp servido por HTTP no se pueden inyectar tensores.
3. **`ExpertRouter` es un trait de Rust**, no un objeto de Python
   (`crates/core/mesh-router/src/expert_router.rs:296`). No hay puente entre los dos planos: el
   plano de datos habla gRPC con el de control, y esa frontera no transporta un compresor.

# La corrección, y en qué se parece y en qué no a ComprExIT

Se conserva **lo que hace útil a ComprExIT**: el corazón es una **proyección lineal aprendida** que
reduce la representación del contexto a pocas dimensiones, y esa proyección se **entrena por
descenso de gradiente** (no es una SVD analítica) con una pérdida de ranking. Se conserva también la
propiedad de coste: la matriz es `vocabulario x dimensiones` y ocupa una fracción pequeña del modelo
al que sirve.

No se conserva el mecanismo: aquí la proyección **selecciona** pasajes del contexto en vez de
sustituirlos por *soft tokens*, porque sin pesos del LLM objetivo no hay dónde enchufar los *soft
tokens*. Por eso el módulo no se llama «ComprExIT»: llamarlo así sería atribuirse un mecanismo que
no implementa. La compresión es **extractiva y guiada por una proyección entrenada**, y el informe
declara el reparto entre documentos de entrenamiento y de prueba usando el split que el repositorio
ya tiene fijado por hash de ruta en `examples/ncm-corpus-split.json`.

# Qué combinación hace este módulo, y qué propiedad aparece

Toma el **perfil medido** de una célula (ticket 2: cuánto puede leer sin degradarse) y el
**presupuesto de contexto** que ese perfil impone, y devuelve el contexto reducido a ese
presupuesto. Aislado, el perfil sólo describe una célula; aislado, el compresor sólo reduce texto.
Juntos permiten algo que ninguno puede: **que una célula de 0,5 B reciba contexto de un tejido
grande sin que el tejido tenga que saber qué tamaño tiene la célula**. El presupuesto deja de ser
una constante global y pasa a ser una propiedad del receptor.
"""

from __future__ import annotations

import math
import re
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Final

import torch
from torch import nn

# Palabras que no discriminan nada entre pasajes de documentación técnica. Se quitan en la
# tokenización y no en una lista negra aparte, porque el IDF ya las hunde y filtrarlas antes ahorra
# vocabulario: un vocabulario menor es una matriz de proyección menor, que es el eje de coste.
_VACIAS: Final[frozenset[str]] = frozenset(
    {
        "a",
        "al",
        "algo",
        "como",
        "con",
        "cual",
        "de",
        "del",
        "el",
        "en",
        "es",
        "esa",
        "ese",
        "esta",
        "este",
        "la",
        "las",
        "lo",
        "los",
        "mas",
        "no",
        "o",
        "para",
        "pero",
        "por",
        "que",
        "se",
        "sin",
        "sobre",
        "son",
        "su",
        "sus",
        "un",
        "una",
        "y",
        "ya",
    }
)

_NO_ALFANUMERICO: Final[re.Pattern[str]] = re.compile(r"[^a-z0-9]+")

# Trozos de pasaje. Se corta por párrafo y no por ventana fija de caracteres porque un pasaje que
# empieza a mitad de una frase se proyecta igual de bien pero se lee peor, y el contexto comprimido
# lo acaba leyendo una célula que también tiene que entenderlo.
_PARRAFO: Final[re.Pattern[str]] = re.compile(r"\n\s*\n")

# Un pasaje tiene que tener contenido para ser contexto. Con 40 caracteres entraban trozos de **un
# término** —medido: el mínimo real del corpus era 1 término y la mediana 21—, y un pasaje de un
# término gana cualquier similitud por un artefacto del coseno: cuanto menos vector, más fácil es
# que
# apunte en la misma dirección que la consulta. Ocho términos es el umbral que deja fuera títulos,
# separadores y notas de una línea sin dejar fuera párrafos de verdad.
LONGITUD_MINIMA_PASAJE: Final[int] = 40
TERMINOS_MINIMOS_PASAJE: Final[int] = 8

# Cuánto pesa la proyección entrenada frente a la coincidencia exacta de términos.
#
# # Por qué no se usa sólo la proyección, medido
#
# Con la proyección como único criterio, la afinidad máxima de una pregunta real fue **0,4637** y la
# de diez términos aleatorios **0,4689**: la proyección no distinguía una pregunta de ruido. El
# motivo
# no es que el entrenamiento fallara, es que la pregunta por un hecho concreto («¿qué valor aparece
# en
# esta frase?») pide **coincidencia exacta de un término raro**, y una proyección a 64 dimensiones
# sobre 5 565 términos tira justo la información que hace único a ese término.
#
# La proyección sí aporta lo que la coincidencia no tiene: generalización entre términos que
# aparecen
# juntos aunque no se repitan. Por eso se combinan, y el peso se deja bajo para que la coincidencia
# mande cuando la hay.
PESO_PROYECCION: Final[float] = 0.25


def normalizar(texto: str) -> str:
    """Pasa a minúsculas sin acentos y deja sólo caracteres alfanuméricos.

    La normalización importa más de lo que parece: el corpus mezcla «depuración», «depuracion» y
    «DEPURACION» en documentos distintos, y sin normalizar serían tres términos sin relación para la
    proyección.

    Args:
        texto: Texto crudo.

    Returns:
        Texto normalizado.
    """
    descompuesto = unicodedata.normalize("NFD", texto.lower())
    sin_acentos = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    return _NO_ALFANUMERICO.sub(" ", sin_acentos).strip()


def tokens(texto: str) -> list[str]:
    """Parte un texto en términos normalizados, quitando vacías y de un solo carácter.

    Args:
        texto: Texto crudo.

    Returns:
        Los términos, en orden.
    """
    return [t for t in normalizar(texto).split() if len(t) > 1 and t not in _VACIAS]


def contar_tokens(texto: str) -> int:
    """Cuenta los términos de un texto con la misma regla que [`tokens`].

    Es la unidad de coste del módulo. **No son tokens del tokenizador del LLM**, que no se puede
    consultar sin cargarlo; son términos normalizados. La diferencia se declara en el informe: para
    comparar dos configuraciones del mismo compresor sirve, para comparar contra el precio real de
    una API no.

    Args:
        texto: Texto crudo.

    Returns:
        Número de términos.
    """
    return len(tokens(texto))


def partir_en_pasajes(texto: str) -> list[str]:
    """Corta un documento en pasajes por párrafo, descartando los que no dicen nada.

    Args:
        texto: Documento completo.

    Returns:
        Los pasajes, en el orden del documento.
    """
    return [
        trozo.strip()
        for trozo in _PARRAFO.split(texto)
        if len(trozo.strip()) >= LONGITUD_MINIMA_PASAJE
        and contar_tokens(trozo) >= TERMINOS_MINIMOS_PASAJE
    ]


@dataclass(frozen=True, slots=True)
class Pasaje:
    """Un trozo de contexto con su origen, para que el informe pueda citarlo."""

    documento: str
    indice: int
    texto: str

    def clave(self) -> str:
        """Identifica el pasaje de forma estable para las métricas de recuperación.

        Returns:
            `documento#indice`.
        """
        return f"{self.documento}#{self.indice}"


@dataclass(frozen=True, slots=True)
class Contexto:
    """El resultado de comprimir: lo que se le pasa a la célula receptora."""

    pasajes: tuple[Pasaje, ...]
    tokens_originales: int
    tokens_comprimidos: int

    @property
    def ratio(self) -> float:
        """Fracción del contexto original que se conserva.

        Returns:
            Entre 0 y 1. Menor es más comprimido.
        """
        if self.tokens_originales == 0:
            return 1.0
        return self.tokens_comprimidos / self.tokens_originales

    def texto(self) -> str:
        """Recompone el contexto comprimido en un solo bloque.

        Returns:
            Los pasajes separados por una línea en blanco, en el orden en que quedaron.
        """
        return "\n\n".join(p.texto for p in self.pasajes)


class ProyeccionLineal(nn.Module):
    """La capa que se entrena: `vocabulario -> dimensiones`, sin sesgo.

    Sin sesgo a propósito. Un sesgo por dimensión permitiría a la red compensar términos
    frecuentes desplazando la proyección entera, y el efecto sería que el ranking deja de depender
    del término y empieza a depender de la posición en el vector. Con `bias=False` la similitud en
    el espacio reducido es una forma cuadrática de la bolsa de palabras, que es lo que la tarea
    necesita.

    Args:
        vocabulario: Tamaño del vocabulario.
        dimensiones: Tamaño del espacio reducido.
    """

    def __init__(self, vocabulario: int, dimensiones: int) -> None:
        super().__init__()
        self.capa = nn.Linear(vocabulario, dimensiones, bias=False)
        nn.init.normal_(self.capa.weight, std=0.02)

    def forward(self, bolsa: torch.Tensor) -> torch.Tensor:
        """Proyecta una bolsa de palabras.

        Args:
            bolsa: Tensor `(lote, vocabulario)` normalizado.

        Returns:
            Tensor `(lote, dimensiones)` normalizado, para que el producto escalar sea coseno.
        """
        return nn.functional.normalize(self.capa(bolsa), dim=-1)

    def parametros(self) -> int:
        """Número de pesos entrenables de la capa.

        Returns:
            `vocabulario x dimensiones`.
        """
        return int(self.capa.weight.numel())


@dataclass
class _Vocabulario:
    """El índice término -> columna y el IDF con el que se construye la bolsa.

    Hay **dos** vocabularios a propósito, y la razón está medida:

    * el de la **proyección** descarta los términos que aparecen en un solo documento, porque no
      pueden discriminar entre pasajes y sí engordan la matriz (que es el eje de coste);
    * el de la **cobertura** los conserva todos, porque un término que aparece en un solo documento
      es exactamente el que identifica un hecho único. Tenerlo fuera hacía que el compresor no
      pudiera encontrar el pasaje que contenía el dato buscado.

    El de cobertura es un diccionario de `idf` y no una matriz: no cuesta memoria proporcional al
    modelo, cuesta un `dict` con el corpus. El de proyección sí es una matriz y por eso se filtra.
    """

    indices: dict[str, int] = field(default_factory=dict)
    idf: list[float] = field(default_factory=list)
    documentos: int = 0
    frecuencia: dict[str, int] = field(default_factory=dict)
    idf_completo: dict[str, float] = field(default_factory=dict)
    idf_maximo: float = 1.0

    def observar(self, documento: str) -> None:
        """Anota los términos de un documento para el IDF.

        Args:
            documento: Texto del documento.
        """
        self.documentos += 1
        for termino in set(tokens(documento)):
            self.frecuencia[termino] = self.frecuencia.get(termino, 0) + 1

    def cerrar(self) -> None:
        """Fija los índices y los dos IDF una vez vistos todos los documentos."""
        self.idf_completo = {
            t: math.log((1 + self.documentos) / (1 + n)) + 1.0 for t, n in self.frecuencia.items()
        }
        # Un término que **no** está en el corpus es el más raro de todos, así que pesa el máximo y
        # no el mínimo. Con el valor por omisión en 1,0 pasaba lo contrario: el número que
        # identifica
        # a un hecho de test recibía el peso más bajo y la paráfrasis no lo quitaba nunca, con lo
        # que
        # el control negativo no controlaba nada (medido: 100 % de recall parafraseado).
        self.idf_maximo = max(self.idf_completo.values(), default=1.0)
        utiles = sorted(t for t, n in self.frecuencia.items() if n >= 2)
        self.indices = {t: i for i, t in enumerate(utiles)}
        self.idf = [self.idf_completo[t] for t in utiles]

    def bolsa(self, texto: str) -> torch.Tensor:
        """Convierte un texto en su vector TF-IDF normalizado.

        Args:
            texto: Texto crudo.

        Returns:
            Tensor `(vocabulario,)`.
        """
        vector = torch.zeros(len(self.indices))
        if not self.indices:
            return vector
        for termino in tokens(texto):
            indice = self.indices.get(termino)
            if indice is not None:
                vector[indice] += self.idf[indice]
        norma = float(vector.norm())
        if norma > 0.0:
            vector /= norma
        return vector

    def cobertura(self, terminos_consulta: set[str], terminos_pasaje: set[str]) -> float:
        """Fracción del peso IDF de la consulta que el pasaje contiene.

        Recibe **conjuntos de términos ya tokenizados** y no textos, porque tokenizar 3 167 pasajes
        en cada compresión costaba 180 ms —más que la generación que el contexto ahorra—. Los
        conjuntos se calculan una vez al ajustar.

        Es la métrica que no depende del tamaño del pasaje: un pasaje largo no gana por ser largo, y
        uno corto no gana por estar disperso. Devuelve 1,0 si el pasaje tiene todos los términos de
        la consulta con su peso, aunque los tenga una sola vez.

        Args:
            terminos_consulta: Términos de la consulta.
            terminos_pasaje: Términos del pasaje.

        Returns:
            Entre 0 y 1.
        """
        if not terminos_consulta:
            return 0.0
        peso_total = sum(self.idf_completo.get(t, self.idf_maximo) for t in terminos_consulta)
        if peso_total <= 0.0:
            return 0.0
        presente = sum(
            self.idf_completo.get(t, self.idf_maximo)
            for t in terminos_consulta
            if t in terminos_pasaje
        )
        return presente / peso_total


class CompresorContexto:
    """Reduce un contexto al presupuesto de una célula receptora.

    Args:
        dimensiones: Tamaño del espacio reducido. Más dimensiones conservan más matiz y cuestan más
            pesos; 64 es el valor por omisión porque con el vocabulario de este repositorio son unos
            25 000 flotantes, que frente a un modelo de 0,5 B en Q4 es el 0,01 %.
    """

    def __init__(self, dimensiones: int = 64) -> None:
        self.dimensiones = dimensiones
        self._vocabulario = _Vocabulario()
        self._proyeccion: ProyeccionLineal | None = None
        self._pasajes: list[Pasaje] = []
        self._bolsas: torch.Tensor | None = None
        self._proyectado: torch.Tensor | None = None
        self._costes: list[int] = []
        self._terminos: list[set[str]] = []
        self.coste_entrenamiento: dict[str, float] = {}

    # ------------------------------------------------------------------ ajuste

    def ajustar(self, documentos: dict[str, str], epocas: int = 40) -> None:
        """Construye el vocabulario, entrena la proyección e indexa los documentos.

        **El entrenamiento es por descenso de gradiente**, con una pérdida contrastiva: cada pasaje
        se acerca a los pasajes de su propio documento y se aleja de los demás. Se usa el documento
        como positivo en lugar de una pregunta escrita a mano porque el corpus no trae preguntas: es
        una aproximación declarada, y por eso el instrumento mide con documentos que no se usaron
        aquí.

        Args:
            documentos: Ruta -> contenido.
            epocas: Pasadas sobre el corpus.

        Raises:
            ValueError: Si no hay pasajes suficientes para entrenar.
        """
        self._pasajes = []
        for ruta in sorted(documentos):
            for indice, trozo in enumerate(partir_en_pasajes(documentos[ruta])):
                self._pasajes.append(Pasaje(documento=ruta, indice=indice, texto=trozo))
        if len(self._pasajes) < 4:
            raise ValueError(
                f"hacen falta al menos 4 pasajes para entrenar y hay {len(self._pasajes)}; "
                "el corpus es demasiado pequeno para que el ranking signifique algo"
            )

        for ruta in sorted(documentos):
            self._vocabulario.observar(documentos[ruta])
        self._vocabulario.cerrar()

        self._bolsas = torch.stack([self._vocabulario.bolsa(p.texto) for p in self._pasajes])
        self._costes = [contar_tokens(p.texto) for p in self._pasajes]
        self._terminos = [set(tokens(p.texto)) for p in self._pasajes]
        self._entrenar(epocas)
        # Se proyecta el corpus UNA vez. Antes se recalculaba en cada llamada a `comprimir`, y con
        # 3 167 pasajes eran 125 ms por compresión, más que la generación que el contexto ahorra.
        assert self._proyeccion is not None
        with torch.no_grad():
            self._proyectado = self._proyeccion(self._bolsas)

    def indexar(self, documentos: dict[str, str]) -> int:
        """Añade documentos al índice **sin reentrenar** el vocabulario ni la proyección.

        # Por qué existe, y por qué el instrumento no medía nada sin él

        La primera versión del instrumento ajustaba con el split `train` y medía recall sobre
        hechos del split `test`. Como los pasajes de `test` no estaban en el índice, **el pasaje
        correcto no podía aparecer nunca**: el recall del 66 % que salía era el número del hecho
        apareciendo en un pasaje de otro documento, no la respuesta encontrada. El techo calculado
        daba 0 % y el recall 66 %, y esa contradicción fue la que delató el defecto.

        Indexar después de entrenar es lo que haceComparable la medida: el compresor **aprende** con
        `train` y **comprime** un corpus que incluye `test`, que es lo que hará en producción.

        Args:
            documentos: Ruta -> contenido. Se descartan los que ya estén indexados.

        Returns:
            Número de pasajes añadidos.
        """
        if self._proyeccion is None:
            raise RuntimeError(
                "no se puede indexar antes de ajustar: el vocabulario y la proyeccion no existen"
            )
        ya_indexados = {p.documento for p in self._pasajes}
        anadidos = 0
        for ruta in sorted(documentos):
            if ruta in ya_indexados:
                continue
            for indice, trozo in enumerate(partir_en_pasajes(documentos[ruta])):
                self._pasajes.append(Pasaje(documento=ruta, indice=indice, texto=trozo))
                self._costes.append(contar_tokens(trozo))
                self._terminos.append(set(tokens(trozo)))
                anadidos += 1
        if anadidos == 0:
            return 0

        self._bolsas = torch.stack([self._vocabulario.bolsa(p.texto) for p in self._pasajes])
        with torch.no_grad():
            self._proyectado = self._proyeccion(self._bolsas)
        return anadidos

    def _entrenar(self, epocas: int) -> None:
        """Entrena la proyección con pérdida contrastiva y registra el coste.

        Args:
            epocas: Pasadas sobre el corpus.
        """
        assert self._bolsas is not None
        dimensiones = self.dimensiones
        self._proyeccion = ProyeccionLineal(len(self._vocabulario.indices), dimensiones)
        optimizador = torch.optim.Adam(self._proyeccion.parameters(), lr=0.02)
        # Las etiquetas del ranking: cada pasaje se asocia a la posición de su documento en la lista
        # ordenada. Dos pasajes del mismo documento comparten etiqueta, que es lo correcto: son el
        # mismo contexto y no deberían empujarse fuera uno a otro.
        rutas = sorted({p.documento for p in self._pasajes})
        indice_documento = {ruta: i for i, ruta in enumerate(rutas)}
        etiquetas = torch.tensor(
            [indice_documento[p.documento] for p in self._pasajes], dtype=torch.long
        )
        # La matriz objetivo es pasaje contra pasaje, no pasaje contra documento: la similitud que
        # se
        # calcula abajo es `n x n`, y compararla con una matriz `n x documentos` sería comparar dos
        # cosas distintas. Dos pasajes del mismo documento son positivos entre sí.
        objetivo = (etiquetas[:, None] == etiquetas[None, :]).float()
        objetivo = objetivo / objetivo.sum(dim=-1, keepdim=True).clamp(min=1.0)

        comienzo = time.perf_counter()
        for _ in range(epocas):
            optimizador.zero_grad()
            proyectado = self._proyeccion(self._bolsas)
            # Similitud coseno contra todos los pasajes: los del mismo documento son el positivo.
            similitud = proyectado @ proyectado.T
            perdida = -(objetivo * torch.log_softmax(similitud, dim=-1)).sum(dim=-1).mean()
            # `backward` no está tipado en los stubs de torch y mypy lo marca como llamada sin
            # tipos. Es el mecanismo de autograd, no una función nuestra: no hay nada que anotar.
            perdida.backward()  # type: ignore[no-untyped-call]
            optimizador.step()
        segundos = time.perf_counter() - comienzo

        self.coste_entrenamiento = {
            "epocas": float(epocas),
            "pasajes": float(len(self._pasajes)),
            "vocabulario": float(len(self._vocabulario.indices)),
            "parametros": float(self._proyeccion.parametros()),
            "segundos": segundos,
        }

    # ------------------------------------------------------------------ uso

    def _exigir_ajustado(self) -> tuple[ProyeccionLineal, torch.Tensor]:
        """Devuelve la proyección y el corpus ya proyectado, o explica que falta ajustar.

        Returns:
            La proyección entrenada y el tensor `(pasajes, dimensiones)` del corpus.

        Raises:
            RuntimeError: Si no se llamó a [`ajustar`].
        """
        if self._proyeccion is None or self._proyectado is None:
            raise RuntimeError(
                "el compresor no esta ajustado: llama a ajustar(documentos) antes de comprimir"
            )
        return self._proyeccion, self._proyectado

    def comprimir(self, pregunta: str, presupuesto: int) -> Contexto:
        """Elige los pasajes que caben en el presupuesto, los más relevantes para la pregunta.

        La relevancia **no** es sólo la proyección: es cobertura de términos con peso IDF más la
        afinidad proyectada. Ver [`PESO_PROYECCION`] para la medición que obligó a combinarlas.

        Args:
            pregunta: Lo que la célula receptora tiene que responder.
            presupuesto: Términos máximos del contexto comprimido.

        Returns:
            El contexto, con el recuento de términos antes y después.

        Raises:
            ValueError: Si el presupuesto no es positivo.
        """
        if presupuesto <= 0:
            raise ValueError(f"el presupuesto tiene que ser positivo y es {presupuesto}")
        proyeccion, proyectado = self._exigir_ajustado()
        terminos_pregunta = set(tokens(pregunta))
        with torch.no_grad():
            consulta = proyeccion(self._vocabulario.bolsa(pregunta))
            afinidad = proyectado @ consulta

        puntuaciones = [
            self._vocabulario.cobertura(terminos_pregunta, self._terminos[i])
            + PESO_PROYECCION * float(afinidad[i])
            for i in range(len(self._pasajes))
        ]
        orden = sorted(range(len(self._pasajes)), key=lambda i: -puntuaciones[i])

        elegidos: list[Pasaje] = []
        gastado = 0
        for indice in orden:
            coste = self._costes[indice]
            if gastado + coste > presupuesto:
                continue
            elegidos.append(self._pasajes[indice])
            gastado += coste
            if gastado >= presupuesto:
                break

        # El orden de salida es el del documento, no el de afinidad: un contexto con los pasajes
        # barajados se lee peor y la célula receptora paga esa confusión en calidad.
        elegidos.sort(key=lambda p: (p.documento, p.indice))
        return Contexto(
            pasajes=tuple(elegidos),
            tokens_originales=sum(self._costes),
            tokens_comprimidos=gastado,
        )

    def comprimir_para_pregunta(self, pregunta: str, presupuesto: int) -> Contexto:
        """Alias explícito de [`comprimir`], para que el llamador no olvide que hay pregunta.

        Args:
            pregunta: Lo que hay que responder.
            presupuesto: Términos máximos.

        Returns:
            El contexto comprimido.
        """
        return self.comprimir(pregunta, presupuesto)
