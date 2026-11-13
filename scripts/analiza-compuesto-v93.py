"""Compone y puntua el banco re-medido con el contrato nuevo (fase 5, T45-T47).

# Por que hay dos cifras de «el tejido resuelve» y no una

El artefacto del item (`collective-intelligence-v78-p1.json`) publica `tejido_resuelve = 7` con
`p_binomial = 0,007812`. Esa cifra sale de la **nota del juez** de la ronda 78. La ronda 89 midio el
mismo banco con `acierta()` sobre respuestas compuestas y obtuvo `verificacion = 8`. Son **dos
estadisticos distintos** y por eso el artefacto de la ronda 89 los publica separados
(`tejido_resuelve_publicado` y `verificacion`).

Este script mantiene la separacion y **no compara 7 contra el numero nuevo**: compararia un
estadistico con otro y el resultado seria el clasico «numero que sube al cambiar de banco». La
comparacion que si vale —mismo estadistico, mismo codigo, solo cambia el contrato— es
`verificacion` de la ronda 89 (contrato viejo, tope 96) contra `verificacion` de esta ronda
(contrato nuevo, tope 512). Las dos se publican al lado de la del juez, marcadas.

# Uso

    .venv/Scripts/python.exe scripts/analiza-compuesto-v93.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import sys
from typing import Final

RAIZ: Final[pathlib.Path] = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS: Final[pathlib.Path] = RAIZ / "examples"
VOLCADO: Final[str] = "compuesto-v93-b1.json"
BANCO: Final[str] = "composite-bank-v78-p1.json"
ITEM: Final[str] = "collective-intelligence-v78-p1.json"
ANTERIOR: Final[str] = "banco-compuesto-v89.json"
SALIDA: Final[pathlib.Path] = EJEMPLOS / "banco-compuesto-v93.json"

#: El suelo de la interseccion. Si el volcan pierde tareas, comparar el total de un banco con el
#: total de otro es la leccion que la ronda 88 dejo escrita: un banco que pierde tareas no se
#: compara con uno que no las pierde.
SUELO_INTERSECCION: Final[int] = 40


def carga(nombre: str, ruta: pathlib.Path) -> object:
    """Carga un script del repositorio como modulo, registrandolo antes de ejecutarlo."""
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    if spec is None or spec.loader is None:  # pragma: no cover - defensivo
        raise SystemExit(f"no se pudo cargar {ruta.name}")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def p_de_signos(a_favor: int, en_contra: int) -> tuple[float, float]:
    """El `p` de una prueba de signos sobre pares discordantes, una y dos colas.

    Es el mismo metodo con el que el banco publico su `p`: de las tareas en que solo una de las dos
    politicas acierta, cuantas caen del lado del tejido, con H0: p = 0,5. Se calcula por el extremo,
    porque es lo que el banco publico: `0,5 ** discordantes`.
    """
    if a_favor + en_contra == 0:
        return 1.0, 1.0
    una = 0.5 ** (a_favor + en_contra)
    return una, min(1.0, 2 * una)


def sello_de_las_filas(filas: list[dict[str, object]]) -> str:
    """La huella del volcan, recalculable desde el fichero publicado (R72)."""
    material = json.dumps(
        sorted([str(f["celda"]), str(f["tarea"]), str(f["respuesta"])] for f in filas),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def compone_una_tarea(
    tarea: dict[str, object],
    celdas: list[str],
    respuestas: dict[str, list[dict[str, object]]],
    modulos: tuple[object, object],
) -> dict[str, object] | None:
    """Compone la respuesta de cada celula a la tarea y puntua las tres politicas.

    Returns:
        La fila de la tarea, o `None` si ninguna celula pudo componerla.
    """
    viejo, agregacion = modulos
    pasos = [p for p in tarea.get("pasos") or [] if isinstance(p, dict)]
    esperada = str(tarea.get("solucion_esperada") or "")
    filas_celda: list[dict[str, object]] = []
    for celda in celdas:
        # Los dos ayudantes son privados del medidor de la ronda 89 **a proposito**: reescribirlos
        # aqui daria dos definiciones de «componer» y de «confianza media», y la medida dejaria de
        # ser la misma que la publicada (R123).
        texto = viejo._compone_respuesta(pasos, respuestas, celda)  # type: ignore[attr-defined]  # noqa: SLF001
        if texto is None:
            continue
        confianza = viejo._confianza_media(pasos, respuestas, celda)  # type: ignore[attr-defined]  # noqa: SLF001
        filas_celda.append({"celda": celda, "respuesta": texto, "confianza": confianza})
    if not filas_celda:
        return None
    se = agregacion.seleccion(filas_celda)  # type: ignore[attr-defined]
    nu = agregacion.consenso_numerico(filas_celda)  # type: ignore[attr-defined]
    ve = agregacion.verificacion_cruzada(filas_celda)  # type: ignore[attr-defined]
    acierta = viejo.acierta  # type: ignore[attr-defined]
    return {
        "tarea": str(tarea.get("id")),
        "requiere": list(tarea.get("requires") or []),
        "celulas_con_respuesta": len(filas_celda),
        "resuelta_seleccion": acierta(se.respuesta, esperada),
        "resuelta_consenso": acierta(nu.respuesta, esperada),
        "resuelta_verificacion": acierta(ve.respuesta, esperada),
        "compone": ve.compone,
        "celulas_usadas": ve.supervivientes if ve.compone else 1,
    }


def recuentos(por_tarea: list[dict[str, object]]) -> dict[str, int]:
    """Los seis recuentos del banco, en un sitio."""
    sel = sum(1 for f in por_tarea if f["resuelta_seleccion"])
    con = sum(1 for f in por_tarea if f["resuelta_consenso"])
    ver = sum(1 for f in por_tarea if f["resuelta_verificacion"])
    return {
        "seleccion": sel,
        "consenso": con,
        "verificacion": ver,
        "dos_o_mas": sum(
            1
            for f in por_tarea
            if f["resuelta_verificacion"] and int(str(f["celulas_usadas"])) >= 2
        ),
        "a_favor": sum(
            1 for f in por_tarea if f["resuelta_verificacion"] and not f["resuelta_seleccion"]
        ),
        "en_contra": sum(
            1 for f in por_tarea if f["resuelta_seleccion"] and not f["resuelta_verificacion"]
        ),
        "componen": sum(1 for f in por_tarea if f["compone"]),
    }


def main() -> int:
    if not (EJEMPLOS / VOLCADO).is_file():
        raise SystemExit(
            f"falta {VOLCADO}: sin volcan no hay medida. Ejecuta scripts/measure-compuesto-v93.py."
        )

    modulos = (
        carga("_compuesto89", RAIZ / "scripts" / "measure-banco-compuesto-v89.py"),
        carga("_agregacion", RAIZ / "python" / "hecate" / "runtime" / "agregacion.py"),
    )
    crudo = json.loads((EJEMPLOS / VOLCADO).read_text(encoding="utf-8"))
    contrato = json.loads((EJEMPLOS / "contrato-generacion-v93.json").read_text(encoding="utf-8"))
    compuesto = json.loads((EJEMPLOS / BANCO).read_text(encoding="utf-8"))
    publicado = json.loads((EJEMPLOS / ITEM).read_text(encoding="utf-8"))
    anterior = json.loads((EJEMPLOS / ANTERIOR).read_text(encoding="utf-8"))

    filas = crudo["filas"]
    sha = sello_de_las_filas(filas)

    # Un fallo **no es una respuesta**. La celda que no contesto no compone esa tarea, y la tarea
    # sale de la interseccion en vez de contarse como fallo suyo: misma regla que la ronda 89.
    con_error = [f for f in filas if f.get("error")]
    utiles = [f for f in filas if not f.get("error")]
    truncadas = [f for f in utiles if f.get("truncada")]
    celdas = sorted({str(f["celda"]) for f in utiles})
    respuestas: dict[str, list[dict[str, object]]] = {}
    for fila in utiles:
        respuestas.setdefault(str(fila["tarea"]), []).append(fila)

    piezas = {
        str(p.get("tarea_de_origen")) for t in compuesto["tareas"] for p in t.get("pasos") or []
    }
    faltan = sorted(piezas - set(respuestas))
    if faltan:
        raise SystemExit(
            f"{len(faltan)} piezas sin ninguna respuesta ({faltan[:5]}). Sin cobertura completa la "
            "medicion contaria ausencias como fallos."
        )
    del_item = set(publicado.get("por_tarea") or {})
    if not del_item:
        raise SystemExit(f"{ITEM} no trae `por_tarea`: no se puede acotar el conjunto (R123)")

    por_tarea: list[dict[str, object]] = []
    for tarea in compuesto["tareas"]:
        if str(tarea.get("id")) not in del_item:
            continue
        fila = compone_una_tarea(tarea, celdas, respuestas, modulos)
        if fila is not None:
            por_tarea.append(fila)

    total = len(por_tarea)
    if total < SUELO_INTERSECCION:
        raise SystemExit(
            f"la interseccion tiene {total} tareas y el suelo declarado es {SUELO_INTERSECCION}: "
            "con menos, la comparacion no distingue el efecto del ruido"
        )

    cuenta = recuentos(por_tarea)
    p_una, p_dos = p_de_signos(cuenta["a_favor"], cuenta["en_contra"])
    base_vieja = anterior["bancos"][BANCO]
    viejos = (
        int(str(base_vieja["seleccion"])),
        int(str(base_vieja["consenso"])),
        int(str(base_vieja["verificacion"])),
    )
    truncado = round(100.0 * len(truncadas) / len(utiles), 2) if utiles else 0.0

    resultado: dict[str, object] = {
        "generado_por": "scripts/analiza-compuesto-v93.py",
        "regla": "R95 + R106 + R72 + R123 · un banco re-medido con el contrato nuevo",
        "contrato": contrato,
        "volcado": {
            "fichero": VOLCADO,
            "sha256_recalculable": sha,
            "filas": len(filas),
            "filas_utiles": len(utiles),
            "filas_con_error": len(con_error),
            "piezas": len(piezas),
            "celdas": celdas,
            "generaciones": len(filas),
            "truncadas": len(truncadas),
            "porcentaje_truncado": truncado,
        },
        "banco": {
            "nombre": BANCO,
            "tareas_medidas": total,
            "tareas_del_banco": len(compuesto["tareas"]),
            "seleccion": cuenta["seleccion"],
            "consenso": cuenta["consenso"],
            "verificacion": cuenta["verificacion"],
            "resueltas_con_2_o_mas_celulas": cuenta["dos_o_mas"],
            "componen": cuenta["componen"],
            "test_de_signos_verificacion": {
                "a_favor": cuenta["a_favor"],
                "en_contra": cuenta["en_contra"],
                "discordantes": cuenta["a_favor"] + cuenta["en_contra"],
                "p_una_cola": round(p_una, 6),
                "p_dos_colas": round(p_dos, 6),
                "confirma": p_dos < 0.05,
            },
            "por_tarea": por_tarea,
        },
        "comparacion": {
            "estadistico": (
                "`acierta()` sobre las respuestas compuestas: la misma funcion, el mismo banco, la "
                "misma interseccion. Solo cambia el contrato de generacion"
            ),
            "contrato_viejo": {
                "tope": 96,
                "volcado": "emergence-raw-v2.json",
                "seleccion": viejos[0],
                "consenso": viejos[1],
                "verificacion": viejos[2],
            },
            "contrato_nuevo": {
                "tope": int(str(contrato["max_tokens"])),
                "volcado": VOLCADO,
                "seleccion": cuenta["seleccion"],
                "consenso": cuenta["consenso"],
                "verificacion": cuenta["verificacion"],
            },
            "delta_verificacion": cuenta["verificacion"] - viejos[2],
            "delta_seleccion": cuenta["seleccion"] - viejos[0],
            "no_comparable": {
                "tejido_resuelve_publicado": int(str(publicado.get("tejido_resuelve") or 0)),
                "p_binomial_publicado": float(str(publicado.get("p_binomial") or 0.0)),
                "por_que": (
                    "salen de la nota del juez de la ronda 78, no de `acierta()`. Compararlos con "
                    "`verificacion` seria comparar dos estadisticos, y el numero subiria sin que "
                    "nada mejorase: es la leccion de la ronda 78"
                ),
            },
        },
    }

    SALIDA.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"volcado: {VOLCADO} · {len(filas)} filas, {len(celdas)} celdas, sha {sha[:16]}")
    print(
        f"  truncadas: {len(truncadas)} de {len(utiles)} ({truncado} %) · error: {len(con_error)}"
    )
    print(f"banco: {total} tareas del item")
    print(
        f"  seleccion={cuenta['seleccion']}  consenso={cuenta['consenso']}  "
        f"verificacion={cuenta['verificacion']}  (2+ celulas: {cuenta['dos_o_mas']})"
    )
    print(f"  signos: {cuenta['a_favor']} a favor, {cuenta['en_contra']} en contra, p={p_dos:.4f}")
    print("comparacion, mismo estadistico:")
    print(f"  tope  96: sel={viejos[0]} con={viejos[1]} ver={viejos[2]}")
    print(
        f"  tope 512: sel={cuenta['seleccion']} con={cuenta['consenso']} "
        f"ver={cuenta['verificacion']}   delta {cuenta['verificacion'] - viejos[2]:+d}"
    )
    print(f"escrito: {SALIDA.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
