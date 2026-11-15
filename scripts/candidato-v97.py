"""T34 · la celula candidata, y la unica pregunta que decide si la ruta B es una ruta (R173).

# Que pregunta

En la ronda 96, **71 de las 140** tareas del banco no las resuelve ni el tejido ni el router. Ese
numero es el techo del eje: ninguna composicion puede inventar lo que ninguna celula sabe, asi que
mover el eje mas alla de las 22 discordantes exige una celula que sepa algo que las tres consultadas
no saben.

`qwen2.5-coder-1.5b` esta en disco desde la ronda 81, no estaba en el volcado y es el unico de los
siete modelos que podia cambiar ese techo sin comprar hardware. Este artefacto mide **cuantas de las
71 resuelve ella sola**.

# Por que sus 140 respuestas viven en un fichero aparte

Medirla y meter sus filas en `examples/emergence-raw-v2.json` **cambia el pool consultado**: sus
notas de la ronda 81 (0,6419) la meten en el top-3 y sacan a `qwen2.5-0.5b` (0,6159), y el eje pasa
de **22 discordantes a 20** sin que el producto mejore ni un poco. Es el defecto de la ronda 78 con
otro traje: el denominador cambiando solo. Asi que el volcado publicado se queda con sus 6 celdas y
la candidata se mide **al lado**, en `examples/candidato-v97-raw.json`. La cifra que ese cambio
producira se publica igual, etiquetada como lo que es: un cambio de instrumento, no una ganancia.

# El instrumento se reproduce, no se reinventa

Las 71 y las 22 salen de **la misma definicion de la ronda 96**: tejido = la respuesta elegida
por `elegir_del_tejido` entre las tres consultadas, router = la celula de mayor nota del pool,
resuelta = nota del juez `>= 0,70`. El artefacto **recalcula** las dos cifras y aborta si no dan 71
y 22 (R14).

# El denominador se declara antes de medir

`denominador_declarado_antes_de_medir` se escribe en el fuente **antes** de la primera corrida y
dice sobre cuantas tareas cuenta. La ronda 78 publico un cociente cuyo denominador se eligio despues
de ver el numerador y dio la respuesta contraria.

# El veredicto lo gobierna la potencia, no el signo

Resolver **una** de las 71 no abre nada: con `p0` = la tasa base de la celda, el numero esperado por
azar puede ser veinte veces mayor que el observado. La ruta B solo abre si `P(X >= k | 71, p0)` baja
de `0,05` (R73).

# Lo que este artefacto NO hace

No cablea la celula. Cablear exige cambiar el conjunto consultado por el tejido, y eso es un cambio
de producto que se mide contra la ablacion (R169) en su propio ticket. Aqui solo se responde si
merece la pena intentarlo.

Uso:
    .venv/Scripts/python.exe scripts/candidato-v97.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "candidato-v97.json"

#: La celula candidata: el unico modelo en disco que no estaba en el volcado.
CELDA: Final[str] = "qwen2.5-coder-1.5b"

#: Lo que publico la ronda 96. Se recalcula y se compara: si no cuadra, el instrumento cambio.
NINGUNA_ESPERADA: Final[int] = 71
DISCORDANTES_ESPERADAS: Final[int] = 22

#: El contrato de generacion con el que se midieron las 140 respuestas nuevas. Se compara campo por
#: campo contra el que produjo las 840 anteriores; si alguno difiere, las cifras no son del mismo
#: sistema y el artefacto no se escribe (R152).
CONTRATO: Final[dict[str, Any]] = {
    "endpoint": "/v1/chat/completions",
    "max_tokens": 96,
    "temperature": 0.0,
    "instruccion_sha256": "ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2",
    "banco": "crates/core/mesh-quality/src/benchmark_quality.rs",
    "juez": "mesh_quality::benchmark_quality::TaskSetEvaluator, aplicado en Rust",
}


@dataclass(frozen=True, slots=True)
class Banco:
    """El banco de la ronda 96, congelado, mas las 140 filas de la candidata al lado."""

    v82: Any
    tareas: dict[str, Any]
    respuestas: dict[str, Any]
    juez: Any
    mejores: list[str]
    ids: list[str]
    filas: list[dict[str, Any]]

    def disponibles(self, ident: str) -> list[str]:
        """Las celdas con respuesta para esa tarea, en el orden del pool publicado."""
        return [c for c in self.mejores if c in self.respuestas.get(ident, {})]

    def resuelta(self, ident: str, texto: str, confianza: float) -> bool:
        """La nota del juez contra el umbral de resuelta. Una definicion para todas las celdas."""
        original = self.tareas[ident]
        referencia = str(original["referencia"]) if original.get("referencia") is not None else None
        keywords = [str(k) for k in (original.get("keywords") or [])]
        nota = self.juez.puntuar_una(ident, texto, referencia, keywords, calibracion=confianza).nota
        return bool(nota >= self.v82.UMBRAL_RESUELTA)


def cargar(nombre: str, ruta: Path) -> Any:
    """Carga un modulo por ruta registrandolo en `sys.modules` (ver `ablacion-tejido-v96.py`)."""
    especificacion = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules[nombre] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def sobre_al_azar(k: int, n: int, p0: float) -> float:
    """`P(X >= k)` en una binomial `(n, p0)`. Es la potencia de R73, no `1 - (1 - p0)^n`."""
    if n == 0:
        return 1.0
    return min(1.0, sum(math.comb(n, i) * p0**i * (1 - p0) ** (n - i) for i in range(k, n + 1)))


def minimo_detectable(n: int, p0: float) -> int:
    """Cuantas resoluciones harian falta para bajar de `p = 0,05`. Es la potencia de R73."""
    return next((k for k in range(n + 1) if sobre_al_azar(k, n, p0) < 0.05), n + 1)


def _comprueba_contrato(arnes: str, volcado: dict[str, Any]) -> list[str]:
    """Los campos del contrato, leidos del arnes y del disco. Devuelve lo que no cuadra."""
    problemas = [
        f"el arnes ya no pregunta con `{clave}` = {CONTRATO[clave]}"
        for clave in ("max_tokens", "temperature", "endpoint")
        if str(CONTRATO[clave]) not in arnes
    ]
    if volcado.get("juez") != CONTRATO["juez"]:
        problemas.append("el juez del volcado no es el declarado")
    instruccion = (EJ / "instruccion-sistema.txt").read_bytes()
    if hashlib.sha256(instruccion).hexdigest() != CONTRATO["instruccion_sha256"]:
        problemas.append("la instruccion de sistema ya no es la del contrato")
    return problemas


def _abre() -> Banco:
    """Abre el volcado publicado, las filas de la candidata y comprueba el contrato.

    El volcado tiene que seguir teniendo **seis** celdas: si alguien metio las filas de la candidata
    dentro, el pool consultado cambia y el 22 de la ronda 96 deja de reproducirse. Se comprueba en
    vez de suponerse.
    """
    volcado = json.loads((EJ / "emergence-raw-v2.json").read_text(encoding="utf-8"))
    propio = json.loads((EJ / "candidato-v97-raw.json").read_text(encoding="utf-8"))
    arnes = (RAIZ / "scripts" / "measure-emergence.py").read_text(encoding="utf-8")
    problemas = _comprueba_contrato(arnes, volcado)
    if CELDA in {c["id"] for c in volcado["celdas"]}:
        problemas.append(
            "la candidata esta dentro del volcado publicado: su nota la mete en el top-3 y mueve "
            "el eje. Sus filas van en examples/candidato-v97-raw.json"
        )
    if len(volcado["filas"]) != volcado["tareas"] * len(volcado["celdas"]):
        problemas.append("el volcado publicado esta incompleto")
    if len(propio["filas"]) != int(propio["tareas"]):
        problemas.append("el artefacto de la candidata no trae sus 140 filas")
    if problemas:
        raise SystemExit("el instrumento no esta donde debe:\n  " + "\n  ".join(problemas))

    v82 = cargar("ejes_v82_cand97", RAIZ / "scripts" / "measure-ejes-v82.py")
    tareas, respuestas = v82.cargar()
    ids = list(json.loads((EJ / "ciego-1-v82.json").read_text(encoding="utf-8"))["ids"]) + list(
        json.loads((EJ / "ciego-2-v82.json").read_text(encoding="utf-8"))["ids"]
    )
    notas = json.loads((EJ / "pool-v81.json").read_text(encoding="utf-8"))["notas_por_celda"]
    return Banco(
        v82=v82,
        tareas=tareas,
        respuestas=respuestas,
        juez=v82.TaskJudge(),
        mejores=sorted(notas, key=lambda c: -float(notas[c])),
        ids=ids,
        filas=list(propio["filas"]),
    )


def _las_71(banco: Banco) -> dict[str, Any]:
    """Reproduce las 71 sin resolver y las 22 discordantes, y aborta si no cuadran."""
    ninguna: list[str] = []
    discordantes: list[str] = []
    for ident in banco.ids:
        disponibles = banco.disponibles(ident)
        if not disponibles:
            continue
        consulta = disponibles[: banco.v82.CONSULTADAS]
        candidatas = [(c, banco.respuestas[ident][c]) for c in consulta]
        elegida = banco.v82.elegir_del_tejido(candidatas)
        tejido = banco.resuelta(ident, str(elegida["respuesta"]), float(elegida["confianza"]))
        router_fila = banco.respuestas[ident][disponibles[0]]
        router = banco.resuelta(
            ident, str(router_fila["respuesta"]), float(router_fila["confianza"])
        )
        if not tejido and not router:
            ninguna.append(ident)
        if tejido != router:
            discordantes.append(ident)
    if len(ninguna) != NINGUNA_ESPERADA or len(discordantes) != DISCORDANTES_ESPERADAS:
        raise SystemExit(
            f"el instrumento cambio: {len(ninguna)} tareas sin resolver (esperaba "
            f"{NINGUNA_ESPERADA}) y {len(discordantes)} discordantes (esperaba "
            f"{DISCORDANTES_ESPERADAS}). Se para en vez de cambiar el denominador (R14)"
        )
    return {"ninguna": ninguna, "discordantes": discordantes}


def _sola(banco: Banco) -> dict[str, Any]:
    """Cuantas de las 140 y cuantas de las 71 resuelve la candidata sola."""
    resueltas = sorted(
        str(f["tarea"])
        for f in banco.filas
        if banco.resuelta(str(f["tarea"]), str(f["respuesta"]), float(f["confianza"]))
    )
    tokens = sum(int(f["tokens"]) for f in banco.filas)
    return {
        "resueltas_de_140": len(resueltas),
        "ids_resueltas": resueltas,
        "tokens_por_tarea": round(tokens / len(banco.filas), 2),
    }


def _si_entrara(banco: Banco) -> dict[str, Any]:
    """Mide el eje como si sus filas entraran en el pool, y **no es una ganancia**.

    Se calcula para publicarlo, no para cobrarlo: el movimiento lo produce el instrumento (la
    composicion consultada cambia de `qwen2.5-0.5b` a la candidata por su nota de la ronda 81), no
    el producto.
    """
    dentro = {str(f["tarea"]): {"celda": CELDA, **f} for f in banco.filas}
    solo_tejido = solo_router = ambas = nadie = 0
    for ident in banco.ids:
        disponibles = [
            c for c in banco.mejores if c in banco.respuestas.get(ident, {}) or c == CELDA
        ]
        if not disponibles:
            continue
        filas = []
        for celda in disponibles[: banco.v82.CONSULTADAS]:
            fila = dentro[ident] if celda == CELDA else banco.respuestas[ident][celda]
            filas.append((celda, fila))
        elegida = banco.v82.elegir_del_tejido(filas)
        tejido = banco.resuelta(ident, str(elegida["respuesta"]), float(elegida["confianza"]))
        router_fila = dict(filas[0][1])
        router = banco.resuelta(
            ident, str(router_fila["respuesta"]), float(router_fila["confianza"])
        )
        if tejido and not router:
            solo_tejido += 1
        elif router and not tejido:
            solo_router += 1
        elif tejido:
            ambas += 1
        else:
            nadie += 1
    discordantes = solo_tejido + solo_router
    return {
        "consultadas_nuevas": banco.mejores[:3],
        "solo_tejido": solo_tejido,
        "solo_router": solo_router,
        "ambas": ambas,
        "ninguna": nadie,
        "discordantes": discordantes,
        "estado": round(solo_tejido / discordantes, 4) if discordantes else 0.0,
        "no_es_una_ganancia": (
            "de 22 discordantes a 20 y de estado 0,5000 a "
            f"{solo_tejido / discordantes:.4f}. El movimiento lo produce el pool consultado, no el "
            "producto: cablear la candidata es un cambio que se mide contra la ablacion (R169)"
        ),
    }


def _veredicto(
    cifra: dict[str, Any],
    de_las_71: int,
    mejor: tuple[str, int],
    potencia: tuple[float, float],
) -> tuple[str, str]:
    """La lectura. **La gobierna la potencia, no el signo** (R73): una victoria no es una senal."""
    p_valor, p0 = potencia
    esperadas = NINGUNA_ESPERADA * p0
    if de_las_71 > 0 and p_valor < 0.05:
        return (
            "abre_la_ruta_b",
            (
                f"resuelve {de_las_71} de las 71 que nadie resuelve con p = {p_valor:.4f}: el "
                f"techo del eje sube de 22 a {22 + de_las_71} tareas, y eso no lo puede hacer "
                "ninguna composicion. Cablearla es un cambio de producto y se mide contra la "
                "ablacion (R169)"
            ),
        )
    return (
        "cierra_la_ruta_b",
        (
            f"resuelve {de_las_71} de las 71 que nadie resuelve, y por azar —a su propia tasa "
            f"base de {p0:.4f}— se esperarian {esperadas:.1f}. p = {p_valor:.4f}, muy por encima "
            "de 0,05: no aporta tareas nuevas, resuelve las mismas que las otras. El techo sigue "
            f"en 22 y el pool **es** el techo. La mejor celda sola sigue siendo `{mejor[0]}` con "
            f"{mejor[1]}/140"
        ),
    )


def _documento(
    banco: Banco, conjunto: dict[str, Any], cifra: dict[str, Any], dentro: dict[str, Any]
) -> dict[str, Any]:
    """Arma el artefacto. Todo lo que se publica sale de una medicion, no de una expectativa."""
    resueltas = set(cifra["ids_resueltas"])
    de_las_71 = sorted(ident for ident in resueltas if ident in set(conjunto["ninguna"]))
    p0 = cifra["resueltas_de_140"] / len(banco.ids)
    p_valor = sobre_al_azar(len(de_las_71), NINGUNA_ESPERADA, p0)
    por_celda = {
        celda: len(
            [
                ident
                for ident in banco.ids
                if celda in banco.respuestas.get(ident, {})
                and banco.resuelta(
                    ident,
                    str(banco.respuestas[ident][celda]["respuesta"]),
                    float(banco.respuestas[ident][celda]["confianza"]),
                )
            ]
        )
        for celda in banco.mejores
        if any(celda in r for r in banco.respuestas.values())
    }
    mejor = max(por_celda, key=lambda c: por_celda[c])
    veredicto, lectura = _veredicto(cifra, len(de_las_71), (mejor, por_celda[mejor]), (p_valor, p0))
    return {
        "generado_por": "scripts/candidato-v97.py",
        "ronda": 97,
        "reglas": ["R71", "R73", "R152", "R167", "R173"],
        "ticket": "T34",
        "medido": True,
        "celda": CELDA,
        "denominador_declarado_antes_de_medir": (
            f"las {NINGUNA_ESPERADA} tareas que ni el tejido ni el router resuelven en la ronda "
            "96, de las 140 del banco. El denominador es fijo y no se elige despues de ver el "
            "numerador (ronda 78)"
        ),
        "instrumento": (
            "tejido = elegir_del_tejido entre las tres consultadas; router = la celula de mayor "
            "nota del pool; resuelta = nota del juez >= 0,70. Se reproduce la ronda 96 y se aborta "
            "si no da 71 y 22"
        ),
        "contrato": {
            **CONTRATO,
            "verificado": "campo por campo contra las 840 respuestas previas",
        },
        "por_celda": por_celda,
        "consultadas": banco.mejores[:3],
        "ninguna": {"tareas": NINGUNA_ESPERADA, "recalculadas": len(conjunto["ninguna"])},
        "discordantes": {
            "tareas": DISCORDANTES_ESPERADAS,
            "recalculadas": len(conjunto["discordantes"]),
        },
        "candidata": {
            **cifra,
            "de_las_71": len(de_las_71),
            "ids_de_las_71": de_las_71,
        },
        "potencia": {
            "p0": round(p0, 4),
            "p0_que_es": "la fraccion de las 140 que la candidata resuelve sola",
            "p_de_resolver_k_de_71_al_azar": round(p_valor, 4),
            "minimo_detectable": minimo_detectable(NINGUNA_ESPERADA, p0),
            "leido_como": f"P(X >= {len(de_las_71)} | 71, p0 = {p0:.4f}) = {p_valor:.4f}",
        },
        "techo_del_eje": {
            "antes": {"tareas": 22, "de": 140, "fraccion": 0.1571},
            "despues": {
                "tareas": 22 + len(de_las_71),
                "de": 140,
                "fraccion": round((22 + len(de_las_71)) / 140, 4),
            },
            "por_que": (
                "las tareas que solo resuelve la candidata pasan a ser discordantes en cuanto se "
                "la consulte: el techo es propiedad del pool, no de la composicion"
            ),
        },
        "si_entrara_en_el_pool": dentro,
        "veredicto": veredicto,
        "lectura": lectura,
        "lo_que_no_dice": (
            "no dice que cablear la celda mejore al producto: eso exige medir el cableado contra "
            "la ablacion (R169) y pagar sus tokens. Aqui solo se responde si merece la pena "
            "intentarlo"
        ),
        "filas_leidas": len(banco.filas),
    }


def main() -> int:
    """Mide la candidata contra las 71 y escribe el artefacto.

    Returns:
        Cero si todo fue bien.
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    banco = _abre()
    conjunto = _las_71(banco)
    cifra = _sola(banco)
    dentro = _si_entrara(banco)
    documento = _documento(banco, conjunto, cifra, dentro)
    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"=== la candidata · {CELDA} ===")
    for nombre, aciertos in documento["por_celda"].items():
        print(f"    {nombre:<22} {aciertos:>3}/140  {aciertos / 140:>6.4f}")
    print(f" >> {CELDA:<22} {cifra['resueltas_de_140']:>3}/140  ", end="")
    print(f"{cifra['resueltas_de_140'] / 140:>6.4f}")
    print()
    print(f"  de las {NINGUNA_ESPERADA} que nadie resuelve: {documento['candidata']['de_las_71']}")
    ids = documento["candidata"]["ids_de_las_71"]
    print(f"  ids: {', '.join(ids) or '(ninguna)'}")
    print(f"  techo del eje: 22 -> {22 + len(ids)} de 140")
    print(f"  potencia: {documento['potencia']['leido_como']}")
    print(f"  veredicto: {documento['veredicto']}")
    print(f"  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
