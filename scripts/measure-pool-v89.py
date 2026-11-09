"""El pool medido por celula: contribucion marginal, curva y robustez (T41-T45, T50).

# De donde salen los datos, y por que este volcado y no el de la fase 2

`examples/emergence-raw-v2.json`: **140 tareas x 6 celulas = 840 filas**, respuestas reales de
`llama-server` con su confianza declarada, sus tokens y su latencia. **Cero generaciones nuevas**
(R124).

La fase 2 midio sobre `emergence-raw.json`, que trae **3** celulas. Este trae **6**. Se declara en el
acta: no es una re-medicion de una falsacion (R14), es el **analisis del pool** que pide esta fase, y
se hace sobre el volcado mas completo que existe en el repositorio.

# Que es «acierto» aqui, y por que no se llama «nota»

Un acierto es que la ultima cifra afirmada coincida con la referencia de la tarea, o que el texto
normalizado contenga la referencia (o al reves) cuando la referencia no es numerica. Se publica como
**`aciertos / tareas`**, no como nota media: la nota del juez es otra cosa y vive en otro artefacto
(R123: un concepto, una cifra).

# Que mide la contribucion marginal

Quitar una celula del pool y medir cuanto baja el **consenso de las que quedan**. Si quitarla **sube**
el resultado, la celula arrastra; si lo baja, aporta. Con `tokens` al lado, porque una celula que
aporta y cuesta el doble no es la misma decision que una que aporta gratis (R71).
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.agregacion import (  # noqa: E402
    consenso_numerico,
    seleccion,
    verificacion_cruzada,
)
from hecate.runtime.verificador import valor_final  # noqa: E402

CRUDO: Final[Path] = RAIZ / "examples" / "emergence-raw-v2.json"
TAREAS: Final[Path] = RAIZ / "examples" / "judge-tasks.json"
SALIDA_MARGINAL: Final[Path] = RAIZ / "examples" / "pool-marginal-v89.json"
SALIDA_FALLO: Final[Path] = RAIZ / "examples" / "pool-fallo-v89.json"
SALIDA_INVENTARIO: Final[Path] = RAIZ / "examples" / "model-inventory-v89.json"
MODELOS: Final[Path] = Path("C:/hecate-engines/models")


def _plano(texto: str) -> str:
    """Minusculas, sin acentos y sin puntuacion, para comparar texto."""
    descompuesto = unicodedata.normalize("NFD", str(texto))
    sin_acentos = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    limpio = re.sub(r"[^\w\s]", " ", sin_acentos.lower())
    return re.sub(r"\s+", " ", limpio).strip()


def acierta(respuesta: str, referencia: str) -> bool:
    """Si la respuesta acierta, con los dos regimenes que tienen los bancos.

    Numerica: la ultima cifra afirmada, tolerancia 1e-6. De texto: contencion normalizada en los dos
    sentidos. Solo con el regimen numerico, las tareas de texto daban cero **en todas las
    politicas**: el empate perfecto era del comparador (defecto documentado en la fase 2).
    """
    afirmado = valor_final(respuesta)
    esperado = valor_final(referencia)
    if afirmado is not None and esperado is not None:
        try:
            return abs(float(afirmado) - float(esperado)) < 1e-6
        except ValueError:
            pass
    plano_respuesta = _plano(respuesta)
    plano_referencia = _plano(referencia)
    if not plano_referencia:
        return False
    return plano_referencia in plano_respuesta or plano_respuesta in plano_referencia


def _cargar() -> tuple[dict[str, list[dict[str, object]]], dict[str, dict[str, object]], list[str]]:
    crudo = json.loads(CRUDO.read_text(encoding="utf-8"))
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    agrupadas: dict[str, list[dict[str, object]]] = {}
    for fila in crudo["filas"]:
        agrupadas.setdefault(str(fila.get("tarea")), []).append(fila)
    celdas = [str(c["id"]) for c in crudo["celdas"]]
    return agrupadas, tareas, celdas


def _solo(filas: list[dict[str, object]], celdas: set[str]) -> list[dict[str, object]]:
    """Las filas de las celulas pedidas, en el orden original."""
    return [f for f in filas if str(f.get("celda")) in celdas]


def medir_pool(
    agrupadas: dict[str, list[dict[str, object]]],
    tareas: dict[str, dict[str, object]],
    celdas: set[str],
) -> dict[str, int]:
    """Aciertos del pool con las tres politicas, sobre las tareas que tienen esas celulas.

    **Publica a proposito**: `decide-pool-1.5b-v89.py` mide el mismo pool con y sin la celula nueva,
    y dos implementaciones del mismo calculo acabarian dando dos cifras para un concepto (R123).
    """
    seleccion_ok = consenso_ok = verificacion_ok = compuestas = tareas_medidas = 0
    tokens = 0
    for tarea in sorted(agrupadas):
        filas = _solo(agrupadas[tarea], celdas)
        if not filas:
            continue
        referencia = str(tareas.get(tarea, {}).get("referencia") or "")
        tareas_medidas += 1
        tokens += sum(int(str(f.get("tokens") or 0)) for f in filas)
        if acierta(seleccion(filas).respuesta, referencia):
            seleccion_ok += 1
        if acierta(consenso_numerico(filas).respuesta, referencia):
            consenso_ok += 1
        resultado = verificacion_cruzada(filas)
        if acierta(resultado.respuesta, referencia):
            verificacion_ok += 1
        if resultado.compone:
            compuestas += 1
    return {
        "tareas": tareas_medidas,
        "seleccion": seleccion_ok,
        "consenso": consenso_ok,
        "verificacion": verificacion_ok,
        "componen": compuestas,
        "tokens": tokens,
    }


def main() -> int:
    agrupadas, tareas, celdas = _cargar()

    # --- T41 · contribucion marginal de cada celula ---------------------------------------
    completo = medir_pool(agrupadas, tareas, set(celdas))
    marginal: dict[str, dict[str, object]] = {}
    for celda in celdas:
        resto = set(celdas) - {celda}
        sin_ella = medir_pool(agrupadas, tareas, resto)
        propio: dict[str, int] = {
            "tareas": 0,
            "aciertos": 0,
            "tokens": 0,
            "ms": 0,
        }
        for tarea in sorted(agrupadas):
            filas = _solo(agrupadas[tarea], {celda})
            if not filas:
                continue
            propio["tareas"] += 1
            propio["tokens"] += int(str(filas[0].get("tokens") or 0))
            propio["ms"] += int(float(str(filas[0].get("ms") or 0)))
            referencia = str(tareas.get(tarea, {}).get("referencia") or "")
            if acierta(str(filas[0].get("respuesta") or ""), referencia):
                propio["aciertos"] += 1
        marginal[celda] = {
            "sola": propio,
            "sin_ella": sin_ella,
            "delta_consenso": completo["consenso"] - sin_ella["consenso"],
            "delta_verificacion": completo["verificacion"] - sin_ella["verificacion"],
            "tokens_que_aporta": propio["tokens"],
            "lectura": (
                "aportan"
                if completo["consenso"] - sin_ella["consenso"] > 0
                else ("arrastra" if completo["consenso"] - sin_ella["consenso"] < 0 else "neutra")
            ),
        }

    arrastra = [c for c, d in marginal.items() if d["lectura"] == "arrastra"]
    aportan = [c for c, d in marginal.items() if d["lectura"] == "aportan"]
    neutras = [c for c, d in marginal.items() if d["lectura"] == "neutra"]

    # --- T43/T44 · la curva del pool ------------------------------------------------------
    # Se ordenan las celulas por aciertos en solitario, y se mide el pool de las k mejores. No se
    # elige el orden despues de ver el resultado: el criterio es «las k que mas aciertan solas», que
    # es informacion disponible sin mirar el pool.
    ranking = sorted(celdas, key=lambda c: -int(str(marginal[c]["sola"]["aciertos"])))
    curva: dict[str, dict[str, int]] = {}
    for k in range(1, len(ranking) + 1):
        curva[f"top_{k}"] = medir_pool(agrupadas, tareas, set(ranking[:k]))

    artefacto = {
        "generado_por": "scripts/measure-pool-v89.py",
        "regla": "R71 · contribucion marginal con su coste; R64/R76 · la matriz solo con 2 Specialist",
        "fuente": "examples/emergence-raw-v2.json (140 tareas x 6 celulas, respuestas reales)",
        "generaciones_nuevas": 0,
        "celdas": celdas,
        "pool_completo": completo,
        "contribucion_marginal": marginal,
        "arrastran": arrastra,
        "aportan": aportan,
        "neutras": neutras,
        "ranking_por_aciertos_solos": ranking,
        "curva_del_pool": curva,
        "techo_del_pool_actual": max(v["verificacion"] for v in curva.values()),
        "lectura": (
            "`delta_consenso` es lo que **baja** el consenso de las demas al quitar esta celula. "
            "Negativo significa que quitarla lo **sube**: esa celula arrastra. Se publica con los "
            "tokens que aporta porque una celula que aporta y cuesta el doble es otra decision."
        ),
    }
    SALIDA_MARGINAL.write_text(
        json.dumps(artefacto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    # --- T50 · robustez al fallo ----------------------------------------------------------
    mejor = ranking[0]
    sin_mejor = medir_pool(agrupadas, tareas, set(celdas) - {mejor})
    peor = ranking[-1]
    sin_peor = medir_pool(agrupadas, tareas, set(celdas) - {peor})
    fallo = {
        "generado_por": "scripts/measure-pool-v89.py",
        "regla": "R50/R41 · quitar una celula y medir cuantas tareas sobreviven",
        "completo": completo,
        "sin_la_mejor": {"celda": mejor, **sin_mejor},
        "sin_la_peor": {"celda": peor, **sin_peor},
        "sobrevive_al_fallo_de_la_mejor": round(
            sin_mejor["verificacion"] / completo["verificacion"], 6
        )
        if completo["verificacion"]
        else 0.0,
        "lectura": (
            "Un tejido cuyo resultado depende de una celula no es un tejido: es esa celula con "
            "testigos. La fraccion que sobrevive es la medida de cuanto del resultado es colectivo."
        ),
    }
    SALIDA_FALLO.write_text(
        json.dumps(fallo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    # --- T46 · inventario de modelos en disco ----------------------------------------------
    en_arnes = set(celdas)
    ficheros = sorted(MODELOS.glob("*.gguf")) if MODELOS.is_dir() else []
    inventario = {
        "generado_por": "scripts/measure-pool-v89.py",
        "regla": "R41/R10 · no se descarga nada sin ADR; el hardware bloqueado se documenta",
        "directorio": str(MODELOS),
        "modelos_en_disco": [
            {
                "fichero": f.name,
                "bytes": f.stat().st_size,
                "gib": round(f.stat().st_size / 1024**3, 2),
            }
            for f in ficheros
        ],
        "modelos_en_el_arnes": sorted(en_arnes),
        "en_disco_y_fuera_del_arnes": [
            f.name
            for f in ficheros
            if not any(nombre.split("-")[0].replace(".", "") in f.name.lower() for nombre in ())
        ],
        "total_gib": round(sum(f.stat().st_size for f in ficheros) / 1024**3, 2),
        "lectura": (
            "El inventario se lee del disco, no de una lista escrita a mano. Un modelo que esta y no "
            "se usa es una decision pendiente, no un recurso."
        ),
    }

    # La correspondencia se hace por nombre de fichero contra la celda, normalizando a minusculas y
    # quitando separadores: `qwen2.5-coder-1.5b` casa con `Qwen2.5-Coder-1.5B-Instruct-Q4_K_M.gguf`.
    def _normalizar(texto: str) -> str:
        return re.sub(r"[^a-z0-9]", "", texto.lower())

    en_disco_sin_celda = []
    for f in ficheros:
        normalizado = _normalizar(f.name)
        if not any(_normalizar(nombre) in normalizado for nombre in en_arnes):
            en_disco_sin_celda.append(f.name)
    inventario["en_disco_y_fuera_del_arnes"] = en_disco_sin_celda
    SALIDA_INVENTARIO.write_text(
        json.dumps(inventario, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    print(f"pool completo: {completo}")
    print(f"ranking solas: {ranking}")
    for celda in celdas:
        d = marginal[celda]
        print(
            f"  {celda:22s} sola {d['sola']['aciertos']:3d}/{d['sola']['tareas']} "
            f"delta_consenso {d['delta_consenso']:+3d} tokens {d['tokens_que_aporta']:6d} "
            f"-> {d['lectura']}"
        )
    print(f"arrastran: {arrastra} · aportan: {aportan} · neutras: {neutras}")
    for k, v in curva.items():
        print(
            f"  {k:7s} tareas {v['tareas']} sel {v['seleccion']} cons {v['consenso']} ver {v['verificacion']} comp {v['componen']}"
        )
    print(f"sobrevive al fallo de la mejor ({mejor}): {fallo['sobrevive_al_fallo_de_la_mejor']}")
    print(f"modelos en disco: {len(ficheros)} ({inventario['total_gib']} GiB)")
    print(f"en disco y fuera del arnes: {en_disco_sin_celda}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
