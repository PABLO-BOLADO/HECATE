"""El descenso de la verificacion: es del sistema o del comparador? (fase 5, T47).

# El resultado primario, que no se toca

Con el contrato nuevo, `verificacion` baja de **8 a 6** sobre las mismas 61 tareas del mismo banco,
con el mismo codigo (`acierta()` de `measure-pool-v89.py`). Eso se publica tal cual.

# Lo que este script anade, y por que hace falta

`acierta()` tiene dos regimenes y **el orden importa**:

    afirmado = valor_final(respuesta)      # la ULTIMA cifra de la respuesta
    esperado = valor_final(referencia)
    if afirmado is not None and esperado is not None:
        return abs(...) < 1e-6             # y NO cae a contencion

La `solucion_esperada` de una tarea compuesta es **texto + numero**, y su ultima cifra es la de la
**ultima pieza**. Asi que en este banco `verificacion` mide «la ultima pieza termino con la cifra
correcta», no «la tarea compuesta se resolvio».

Este script publica la verificacion sobre los DOS volcados con dos comparadores:

  A · `acierta()`         el publicado (cifra primero). Es el resultado primario.
  B · contencion primero  la referencia aparece en el texto, sin mirar cifras.

Si A baja y B no, el descenso es del comparador y se declara. Si B es cero en los dos volcados, el
comparador publicado **nunca mide la composicion** y eso se declara tambien: es peor que un sesgo.

**No genera nada y no cambia el artefacto primario.**

# Uso

    .venv/Scripts/python.exe scripts/diagnostico-comparador-v93.py
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
from typing import Final

RAIZ: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parent.parent
EJ: Final[pathlib.Path] = RAIZ / "examples"
BANCO: Final[str] = "composite-bank-v78-p1.json"
ITEM: Final[str] = "collective-intelligence-v78-p1.json"
SALIDA: Final[pathlib.Path] = EJ / "comparador-longitud-v93.json"

#: Los dos volcados que se comparan: el viejo (tope 96, ronda 89) y el nuevo (tope 512, esta ronda).
VOLCADOS: Final[tuple[tuple[str, str], ...]] = (
    ("tope 96 (ronda 89)", "emergence-raw-v2.json"),
    ("tope 512 (ronda 93)", "compuesto-v93-b1.json"),
)


def carga(nombre: str, ruta: pathlib.Path) -> object:
    """Carga un script como modulo, registrandolo antes de ejecutarlo."""
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    if spec is None or spec.loader is None:  # pragma: no cover - defensivo
        raise SystemExit(f"no se pudo cargar {ruta.name}")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def mide_un_volcado(
    fichero: str,
    banco: dict[str, object],
    del_item: set[str],
    modulos: tuple[object, object, object],
) -> dict[str, object]:
    """Compone las 61 tareas y las puntua con los dos comparadores."""
    viejo, pool, agregacion = modulos
    crudo = json.loads((EJ / fichero).read_text(encoding="utf-8"))
    respuestas: dict[str, list[dict[str, object]]] = {}
    for fila in crudo["filas"]:
        if fila.get("error"):
            continue
        respuestas.setdefault(str(fila["tarea"]), []).append(fila)
    celdas = sorted({str(f["celda"]) for filas in respuestas.values() for f in filas})

    por_tarea: list[dict[str, object]] = []
    for tarea in banco["tareas"]:  # type: ignore[index]
        if str(tarea.get("id")) not in del_item:
            continue
        pasos = [p for p in tarea.get("pasos") or [] if isinstance(p, dict)]
        esperada = str(tarea.get("solucion_esperada") or "")
        filas_celda: list[dict[str, object]] = []
        for celda in celdas:
            texto = viejo._compone_respuesta(pasos, respuestas, celda)  # type: ignore[attr-defined]  # noqa: SLF001
            if texto is None:
                continue
            confianza = viejo._confianza_media(pasos, respuestas, celda)  # type: ignore[attr-defined]  # noqa: SLF001
            filas_celda.append({"celda": celda, "respuesta": texto, "confianza": confianza})
        if not filas_celda:
            continue
        ve = agregacion.verificacion_cruzada(filas_celda)  # type: ignore[attr-defined]
        plano_respuesta = pool._plano(ve.respuesta)  # type: ignore[attr-defined]  # noqa: SLF001
        plano_referencia = pool._plano(esperada)  # type: ignore[attr-defined]  # noqa: SLF001
        contiene = bool(plano_referencia) and (
            plano_referencia in plano_respuesta or plano_respuesta in plano_referencia
        )
        por_tarea.append(
            {
                "tarea": str(tarea.get("id")),
                "celulas": len(filas_celda),
                "A_publicado": pool.acierta(ve.respuesta, esperada),  # type: ignore[attr-defined]
                "B_contencion": contiene,
                "longitud": len(ve.respuesta),
            }
        )

    total = len(por_tarea)
    aciertos_a = sum(1 for f in por_tarea if f["A_publicado"])
    aciertos_b = sum(1 for f in por_tarea if f["B_contencion"])
    divergen = [f for f in por_tarea if f["B_contencion"] and not f["A_publicado"]]
    return {
        "fichero": fichero,
        "tareas": total,
        "A_publicado": aciertos_a,
        "B_contencion": aciertos_b,
        "B_si_A_no": len(divergen),
        "longitud_media": round(sum(int(str(f["longitud"])) for f in por_tarea) / total, 2)
        if total
        else 0.0,
        "por_tarea": por_tarea,
    }


def main() -> int:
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

    resultados: dict[str, object] = {}
    for etiqueta, fichero in VOLCADOS:
        if not (EJ / fichero).is_file():
            raise SystemExit(f"falta examples/{fichero}: sin volcan no hay diagnostico")
        resultados[etiqueta] = mide_un_volcado(fichero, banco, del_item, modulos)

    salida = {
        "generado_por": "scripts/diagnostico-comparador-v93.py",
        "regla": "R111 + R123 · que mide el comparador publicado, y por que el signo cambia",
        "generaciones": 0,
        "banco": BANCO,
        "tareas_del_item": len(del_item),
        "comparadores": {
            "A_publicado": (
                "`acierta()`: si las dos traen cifras, manda la ULTIMA cifra y no cae a contencion"
            ),
            "B_contencion": "la referencia aparece en el texto, sin mirar cifras",
        },
        "volcados": resultados,
        "lectura": (
            "La solucion esperada de una tarea compuesta es texto + numero, y su ultima cifra es "
            "la de la ultima pieza. Con A, `verificacion` cuenta «la ultima pieza termino con la "
            "cifra correcta». Con B, la contencion da 0 en los dos volcados: la referencia nunca "
            "aparece literalmente. El descenso de 8 a 6 se lee con las dos columnas delante."
        ),
    }
    SALIDA.write_text(json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"{'volcado':22s} {'tareas':>7s} {'A':>4s} {'B':>4s} {'B si A no':>10s} {'long':>8s}")
    for etiqueta, fila in resultados.items():
        print(
            f"{etiqueta:22s} {fila['tareas']:>7d} {fila['A_publicado']:>4d} "  # type: ignore[index]
            f"{fila['B_contencion']:>4d} {fila['B_si_A_no']:>10d} "  # type: ignore[index]
            f"{float(str(fila['longitud_media'])):>8.1f}"  # type: ignore[index]
        )
    print(f"escrito: {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
