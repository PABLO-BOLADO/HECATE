"""El tercer comparador: mide la RESPUESTA COMPUESTA, no la ultima cifra (T67, T68 y T69).

# El defecto que este script pone a prueba

El item `tareas_compuestas_resueltas` se cobra con `acierta()`, que en cuanto las dos partes traen
una cifra **manda la ultima** y no cae a contencion. La `solucion_esperada` de una tarea compuesta
es
«texto + numero», asi que su ultima cifra es la de la **ultima pieza**: el comparador publicado mide
«la ultima pieza termino con la cifra correcta», no «la tarea compuesta se resolvio».

El diagnostico de la ronda 93 anadio `B_contencion` (la referencia entera aparece en el texto) y dio
**0 en los dos volcados**: nunca aparece literalmente, asi que tampoco sirve.

# El tercero, que es el que faltaba

    C_compuesto = todas las piezas presentes  Y  el resultado final correcto

- **todas las piezas presentes**: la referencia de **cada** paso aparece en la respuesta.
- **el resultado final correcto**: la ultima cifra de la respuesta es la de la ultima pieza.

Un comparador que solo mira la ultima cifra **acierta por casualidad** (la ultima pieza puede salir
bien sin que las anteriores esten); uno que solo mira contencion **no acierta nunca** porque el
tejido
reescribe. C exige las dos cosas, que es lo que la tarea pide.

# Lo que decide (T68)

- Si **C > A**, el item estaba **infravalorado** y se recalcula al alza.
- Si **C < A**, estaba **sobrevalorado** y se publica la bajada (R11).
- Si **A y C discrepan pero B es 0**, el item **no tiene un instrumento** y eso va a ADR (T69,
  R123).

Cero generaciones: los volcados ya estan.

Uso:
    .venv/Scripts/python.exe scripts/comparador-compuesto-v94.py
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
from typing import Any, Final

RAIZ: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parent.parent
EJ: Final[pathlib.Path] = RAIZ / "examples"
BANCO: Final[str] = "composite-bank-v78-p1.json"
ITEM: Final[str] = "collective-intelligence-v78-p1.json"
SALIDA: Final[pathlib.Path] = EJ / "comparador-compuesto-v94.json"
VOLCADOS: Final[tuple[tuple[str, str], ...]] = (
    ("tope 96 (ronda 89)", "emergence-raw-v2.json"),
    ("tope 512 (ronda 93)", "compuesto-v93-b1.json"),
)


def carga(nombre: str, ruta: pathlib.Path) -> Any:
    """Carga un script como modulo, registrandolo antes de ejecutarlo."""
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    if spec is None or spec.loader is None:
        raise SystemExit(f"no se pudo cargar {ruta.name}")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def piezas_presentes(respuesta: str, pasos: list[dict[str, Any]], pool: Any) -> tuple[int, int]:
    """Cuantas piezas de la tarea aparecen en la respuesta, de cuantas."""
    plano = pool._plano(respuesta)  # noqa: SLF001
    presentes = 0
    for paso in pasos:
        referencia = pool._plano(str(paso.get("referencia") or ""))  # noqa: SLF001
        if referencia and referencia in plano:
            presentes += 1
    return presentes, len(pasos)


def mide(fichero: str, banco: dict[str, Any], del_item: set[str], modulos: tuple[Any, ...]) -> dict:
    """Compone las tareas del item y las puntua con los TRES comparadores."""
    viejo, pool, agregacion = modulos
    crudo = json.loads((EJ / fichero).read_text(encoding="utf-8"))
    respuestas: dict[str, list[dict[str, Any]]] = {}
    for fila in crudo["filas"]:
        if fila.get("error"):
            continue
        respuestas.setdefault(str(fila["tarea"]), []).append(fila)
    celdas = sorted({str(f["celda"]) for filas in respuestas.values() for f in filas})

    por_tarea: list[dict[str, Any]] = []
    for tarea in banco["tareas"]:
        if str(tarea.get("id")) not in del_item:
            continue
        pasos = [p for p in tarea.get("pasos") or [] if isinstance(p, dict)]
        esperada = str(tarea.get("solucion_esperada") or "")
        filas_celda: list[dict[str, Any]] = []
        for celda in celdas:
            texto = viejo._compone_respuesta(pasos, respuestas, celda)  # noqa: SLF001
            if texto is None:
                continue
            confianza = viejo._confianza_media(pasos, respuestas, celda)  # noqa: SLF001
            filas_celda.append({"celda": celda, "respuesta": texto, "confianza": confianza})
        if not filas_celda:
            continue
        ve = agregacion.verificacion_cruzada(filas_celda)
        respuesta = ve.respuesta
        a_publicado = bool(pool.acierta(respuesta, esperada))
        plano_r = pool._plano(esperada)  # noqa: SLF001
        plano_a = pool._plano(respuesta)  # noqa: SLF001
        b_contencion = bool(plano_r) and (plano_r in plano_a or plano_a in plano_r)
        presentes, total_piezas = piezas_presentes(respuesta, pasos, pool)
        final_ok = a_publicado  # `acierta()` es, literalmente, «la ultima cifra coincide»
        c_compuesto = bool(total_piezas) and presentes == total_piezas and final_ok
        por_tarea.append(
            {
                "tarea": str(tarea.get("id")),
                "celulas": len(filas_celda),
                "A_publicado": a_publicado,
                "B_contencion": b_contencion,
                "C_compuesto": c_compuesto,
                "piezas_presentes": presentes,
                "piezas_totales": total_piezas,
                "final_correcto": final_ok,
                "longitud": len(respuesta),
            }
        )

    total = len(por_tarea)
    suma = {
        "A_publicado": sum(1 for f in por_tarea if f["A_publicado"]),
        "B_contencion": sum(1 for f in por_tarea if f["B_contencion"]),
        "C_compuesto": sum(1 for f in por_tarea if f["C_compuesto"]),
    }
    sin_piezas = sum(1 for f in por_tarea if f["piezas_presentes"] == 0)
    return {
        "fichero": fichero,
        "tareas": total,
        **suma,
        "C_si_A_no": sum(1 for f in por_tarea if f["C_compuesto"] and not f["A_publicado"]),
        "A_si_C_no": sum(1 for f in por_tarea if f["A_publicado"] and not f["C_compuesto"]),
        "tareas_sin_ninguna_pieza": sin_piezas,
        "longitud_media": round(sum(int(f["longitud"]) for f in por_tarea) / total, 2)
        if total
        else 0.0,
        "por_tarea": por_tarea,
    }


def main() -> int:
    """Mide los tres comparadores sobre los dos volcados y publica el artefacto."""
    modulos = (
        carga("_compuesto89", RAIZ / "scripts" / "measure-banco-compuesto-v89.py"),
        carga("_pool89", RAIZ / "scripts" / "measure-pool-v89.py"),
        carga("_agregacion", RAIZ / "python" / "hecate" / "runtime" / "agregacion.py"),
    )
    banco = json.loads((EJ / BANCO).read_text(encoding="utf-8"))
    publicado = json.loads((EJ / ITEM).read_text(encoding="utf-8"))
    del_item = set(publicado.get("por_tarea") or {})
    if not del_item:
        raise SystemExit(f"{ITEM} no trae `por_tarea`: no se puede acotar el conjunto (R123)")

    resultados: dict[str, Any] = {}
    for etiqueta, fichero in VOLCADOS:
        if not (EJ / fichero).is_file():
            raise SystemExit(f"falta examples/{fichero}: sin volcan no hay comparador")
        resultados[etiqueta] = mide(fichero, banco, del_item, modulos)

    discrepan = any(
        len({r["A_publicado"], r["B_contencion"], r["C_compuesto"]}) > 1
        for r in resultados.values()
    )
    artefacto = {
        "generado_por": "scripts/comparador-compuesto-v94.py",
        "regla": "R123 + R162 · un item con tres instrumentos que no coinciden no tiene uno",
        "generaciones": 0,
        "banco": BANCO,
        "tareas_del_item": len(del_item),
        "comparadores": {
            "A_publicado": "`acierta()`: si las dos traen cifras, manda la ULTIMA cifra",
            "B_contencion": "la referencia entera aparece en el texto",
            "C_compuesto": "todas las piezas presentes Y el resultado final correcto",
        },
        "volcados": resultados,
        "los_tres_discrepan": discrepan,
        "lectura": (
            "El item publicado se cobra con A, que es literalmente «la ultima cifra coincide». "
            "C exige ademas que TODAS las piezas esten presentes, que es lo que la tarea pide. "
            "B es 0 porque el tejido reescribe y la referencia nunca aparece literal."
        ),
    }
    SALIDA.write_text(
        json.dumps(artefacto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    print(
        f"{'volcado':22s} {'n':>4s} {'A':>4s} {'B':>4s} {'C':>4s} "
        f"{'C si A no':>10s} {'sin piezas':>11s}"
    )
    for etiqueta, fila in resultados.items():
        print(
            f"{etiqueta:22s} {fila['tareas']:>4d} {fila['A_publicado']:>4d} "
            f"{fila['B_contencion']:>4d} {fila['C_compuesto']:>4d} {fila['C_si_A_no']:>10d} "
            f"{fila['tareas_sin_ninguna_pieza']:>11d}"
        )
    print()
    print(f"  los tres discrepan: {discrepan}")
    print(f"  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
