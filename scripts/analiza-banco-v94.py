"""Analiza el volcado del banco con el contrato v94 y publica el analisis que lee la formula.

# Que cambia frente al v93

1. **Declara el modelo.** El artefacto v93 no lo declaraba y el v92 si, asi que R142 no permitia
   afirmar que las dos mediciones fueran del mismo sistema. Aqui va en el artefacto.
2. **Desglose por categoria, obligatorio.** Sin el no se puede medir
   `cobertura_de_categorias` (P2) ni el formato por categoria (fase 7).
3. **`cobertura_de_categorias` calculado y publicado**, que es el item que el v93 dejo sin medir
   sobre 140 tareas y por el que el recableado a ciegas costaba -1,14 puntos.
4. **El throughput con las cinco corridas**, no solo el agregado (R153).

# Por que hay cinco funciones y no una

`main` paso de 50 sentencias en el primer intento y ruff lo tumbo (PLR0915). El limite no es un
capricho: cuando `main` pasa de cincuenta sentencias, la linea que se olvida es siempre la que
devuelve el numero. Es la misma leccion de la ronda 93, que ya habia sacado `puntua` de `main`.

Uso:
    .venv/Scripts/python.exe scripts/analiza-banco-v94.py
"""

from __future__ import annotations

import json
import pathlib
import statistics
import sys

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"

VOLCADO = EJEMPLOS / "calidad-banco-v94.json"
TAREAS = EJEMPLOS / "judge-tasks.json"
ANALISIS_92 = EJEMPLOS / "calidad-banco-v92-analisis.json"
CONTRATO = EJEMPLOS / "contrato-generacion-v94.json"
DESTINO = EJEMPLOS / "calidad-banco-v94-analisis.json"

UMBRAL_TRUNCADO = 20.0
SUELO_INTERSECCION = 70
META_TOKENS = 40.0


def puntua(
    filas: list[dict], tareas: dict[str, dict], juez: object
) -> tuple[dict[str, object], set[str], list[dict]]:
    """Puntua un brazo y devuelve su resumen, sus truncadas y **una fila por tarea**.

    La tercera salida es la que permite el desglose por categoria: sin ella habria que volver a
    puntuar todo para agrupar, y puntuar dos veces es la forma de que dos cifras del mismo artefacto
    no coincidan.
    """
    notas: list[float] = []
    correcciones: list[float] = []
    razonamientos: list[float] = []
    tokens: list[float] = []
    latencias: list[float] = []
    truncadas: set[str] = set()
    por_tarea: list[dict] = []
    for fila in filas:
        identificador = str(fila["tarea"])
        tarea = tareas[identificador]
        veredicto = juez.puntuar_una(
            tarea=identificador,
            respuesta=str(fila["texto"]),
            referencia=str(tarea["referencia"]),
            keywords=list(tarea["keywords"]),
        )
        notas.append(veredicto.nota)
        correcciones.append(veredicto.correccion)
        razonamientos.append(veredicto.razonamiento)
        tok = float(fila["tokens"]) if isinstance(fila["tokens"], int) else None
        if tok is not None:
            tokens.append(tok)
        latencias.append(float(fila["latencia_ms"]))
        if fila["truncada"]:
            truncadas.add(identificador)
        por_tarea.append(
            {
                "tarea": identificador,
                "categoria": str(tarea.get("categoria") or tarea.get("category")),
                "nota": veredicto.nota,
                "correcta": veredicto.nota >= juez.umbral,
                "tokens": tok,
                "latencia_ms": float(fila["latencia_ms"]),
                "truncada": bool(fila["truncada"]),
            }
        )
    n = len(filas)
    correctas = sum(1 for nota in notas if nota >= juez.umbral)
    porcentaje = 100.0 * len(truncadas) / n if n else 0.0
    resumen = {
        "n": n,
        "nota": round(statistics.fmean(notas), 4) if notas else 0.0,
        "acierto": round(correctas / n, 4) if n else 0.0,
        "correctas": correctas,
        "correccion": round(statistics.fmean(correcciones), 4) if correcciones else 0.0,
        "razonamiento": round(statistics.fmean(razonamientos), 4) if razonamientos else 0.0,
        "tokens_media": round(statistics.fmean(tokens), 2) if tokens else None,
        "latencia_p50_ms": round(statistics.median(latencias), 1) if latencias else None,
        "truncadas": len(truncadas),
        "porcentaje_truncado": round(porcentaje, 2),
        "comparable": porcentaje <= UMBRAL_TRUNCADO,
    }
    return resumen, truncadas, por_tarea


def desglose_por_categoria(filas: list[dict], categorias: list[str]) -> dict[str, dict]:
    """Nota, acierto y tokens por categoria. Es lo que el v93 no tenia (T27)."""
    salida: dict[str, dict] = {}
    for categoria in categorias:
        propias = [f for f in filas if f["categoria"] == categoria]
        if not propias:
            salida[categoria] = {"n": 0, "nota": None, "acierto": None, "tokens_media": None}
            continue
        tokens = [f["tokens"] for f in propias if f["tokens"] is not None]
        salida[categoria] = {
            "n": len(propias),
            "nota": round(statistics.fmean([f["nota"] for f in propias]), 4),
            "acierto": round(sum(1 for f in propias if f["correcta"]) / len(propias), 4),
            "correctas": sum(1 for f in propias if f["correcta"]),
            "tokens_media": round(statistics.fmean(tokens), 2) if tokens else None,
            "latencia_p50_ms": round(statistics.median([f["latencia_ms"] for f in propias]), 1),
        }
    return salida


def cobertura(desglose: dict[str, dict]) -> dict[str, object]:
    """Categorias con al menos una correcta / categorias totales.

    Es la definicion del item y **no** la de «categoria con nota media >= umbral». Se declara aqui
    porque la ronda 92 midio 6 de 7 y hay que poder reproducir el 6 con el mismo criterio.
    """
    con_correcta = sorted(c for c, d in desglose.items() if (d.get("correctas") or 0) > 0)
    total = len(desglose)
    return {
        "valor": round(len(con_correcta) / total, 4) if total else 0.0,
        "categorias_cubiertas": len(con_correcta),
        "categorias_totales": total,
        "definicion": "categorias con al menos una respuesta correcta / categorias totales",
        "cuales": con_correcta,
    }


def midel_throughput(filas: list[dict]) -> dict[str, object]:
    """El throughput con el protocolo de la latencia: cinco corridas y el agregado (R153).

    Se publican **las cinco**, no solo el agregado. Elegir el denominador despues de ver el
    numerador es el defecto de la ronda 80, y con cinco cifras delante no se puede.
    """
    if not filas:
        return {"corridas": [], "agregado_tokens_por_s": None, "n_muestras": 0}
    tamano = max(1, len(filas) // 5)
    corridas: list[float] = []
    for i in range(0, len(filas), tamano):
        trozo = filas[i : i + tamano]
        tokens = sum(f["tokens"] for f in trozo if f["tokens"] is not None)
        segundos = sum(f["latencia_ms"] for f in trozo) / 1000.0
        if segundos > 0:
            corridas.append(round(tokens / segundos, 4))
    tokens_totales = sum(f["tokens"] for f in filas if f["tokens"] is not None)
    segundos_totales = sum(f["latencia_ms"] for f in filas) / 1000.0
    agregado = round(tokens_totales / segundos_totales, 4) if segundos_totales > 0 else None
    return {
        "protocolo": "5 corridas sobre las muestras del brazo, agregado por suma(tokens)/sum(s)",
        "corridas": corridas[:5],
        "agregado_tokens_por_s": agregado,
        "meta_tokens_por_s": META_TOKENS,
        "estado_contra_la_meta": round(min(1.0, (agregado or 0.0) / META_TOKENS), 6),
        "n_muestras": len(filas),
        "_denominador_declarado_antes_de_medir": "sum(latencia_ms)/1000 de las mismas muestras",
    }


def main() -> int:
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    if not VOLCADO.is_file():
        print(f"falta {VOLCADO.relative_to(RAIZ)}: lanza measure-banco-v93.py con el contrato v94")
        return 1

    volcado = json.loads(VOLCADO.read_text(encoding="utf-8"))
    definiciones = json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]
    tareas = {str(t["id"]): t for t in definiciones}
    categorias = sorted({str(t.get("categoria") or t.get("category")) for t in definiciones})
    contrato = json.loads(CONTRATO.read_text(encoding="utf-8"))
    generaciones = volcado["generaciones"]

    juez = TaskJudge()
    brazos = sorted({str(g["configuracion"]) for g in generaciones})
    resumen: dict[str, dict[str, object]] = {}
    tareas_por_brazo: dict[str, list[dict]] = {}
    truncadas_por_brazo: dict[str, set[str]] = {}
    for brazo in brazos:
        propias = [g for g in generaciones if g["configuracion"] == brazo]
        resumen[brazo], truncadas_por_brazo[brazo], tareas_por_brazo[brazo] = puntua(
            propias, tareas, juez
        )

    ids_por_brazo = {
        b: {str(g["tarea"]) for g in generaciones if g["configuracion"] == b} for b in brazos
    }
    comunes = set.intersection(*ids_por_brazo.values()) if ids_por_brazo else set()
    sin_truncar = comunes - set().union(*truncadas_por_brazo.values())
    interseccion = sorted(sin_truncar)
    comparable = all(bool(r["comparable"]) for r in resumen.values())

    datos: dict[str, object] = {
        "generado_por": "scripts/analiza-banco-v94.py",
        "ronda": 94,
        "modelo": contrato.get("_modelo", {}).get("nombre"),
        "_modelo_declarado": True,
        "contrato": {
            "sha256_conjunto": contrato["sha256_conjunto"],
            "max_tokens": contrato["max_tokens"],
            "plantilla": contrato["plantilla"],
            "instruccion": contrato["instruccion"],
            "sha256_instruccion": contrato["sha256_instruccion"],
        },
        "tope": int(volcado["contrato"]["max_tokens"]),
        "banco": {
            "fichero": "examples/judge-tasks.json",
            "tareas": len(definiciones),
            "categorias": categorias,
        },
        "brazos": resumen,
        "por_categoria": desglose_por_categoria(
            tareas_por_brazo.get("con_instruccion", []), categorias
        ),
        "interseccion": {
            "tareas": interseccion,
            "n": len(interseccion),
            "todos_los_brazos_comparables": comparable,
            "suelo_declarado": SUELO_INTERSECCION,
            "se_publica_el_trade": len(brazos) >= 2
            and (comparable or len(interseccion) >= SUELO_INTERSECCION),
            "por_que": (
                "todos los brazos comparables o interseccion suficiente"
                if comparable or len(interseccion) >= SUELO_INTERSECCION
                else f"interseccion de {len(interseccion)} tareas, por debajo del suelo de "
                f"{SUELO_INTERSECCION} (R73: no hay potencia)"
            ),
        },
        "throughput": midel_throughput(tareas_por_brazo.get("con_instruccion", [])),
    }
    datos["cobertura_de_categorias"] = cobertura(datos["por_categoria"])

    con = resumen.get("con_instruccion", {})
    v92 = json.loads(ANALISIS_92.read_text(encoding="utf-8"))
    cob = datos["cobertura_de_categorias"]
    datos["predicciones"] = {
        "P1": {
            "enunciado": "la nota de las 140 tareas canonicas con el contrato v93 es >= 0,62",
            "criterio_de_falsacion": "< 0,55 -> el 0,6758 de n=35 era un artefacto del subconjunto",
            "medido": con.get("nota"),
            "n": con.get("n"),
            "referencia_n35": 0.6758,
            "veredicto": (
                "cumplida"
                if isinstance(con.get("nota"), float) and con["nota"] >= 0.62
                else "falsada"
            ),
        },
        "P2": {
            "enunciado": "cobertura_de_categorias sobre 140 tareas sigue en >= 6 de 7",
            "criterio_de_falsacion": (
                "< 6 de 7 -> el contrato cuesta una categoria y el recableado baja la cifra"
            ),
            "antes_v92": float(v92["brazos"]["con_instruccion"]["cobertura"]),
            "medido": cob["valor"],
            "categorias_cubiertas": cob["categorias_cubiertas"],
            "categorias_totales": cob["categorias_totales"],
            "cuales_cubren": cob["cuales"],
            "veredicto": "cumplida" if cob["categorias_cubiertas"] >= 6 else "falsada",
        },
    }

    DESTINO.write_text(
        json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for brazo, r in resumen.items():
        print(
            f"  {brazo:18s} n={r['n']:3d} nota={r['nota']} acierto={r['acierto']} "
            f"tok={r['tokens_media']} p50={r['latencia_p50_ms']} trunc={r['porcentaje_truncado']}%"
        )
    print(f"  cobertura: {cob['categorias_cubiertas']} de {cob['categorias_totales']}")
    print(f"    valor {cob['valor']}")
    thr = datos["throughput"]
    print(f"  throughput agregado: {thr['agregado_tokens_por_s']} tok/s")
    print(f"  estado contra la meta de {META_TOKENS}: {thr['estado_contra_la_meta']}")
    print(f"  P1 {datos['predicciones']['P1']['veredicto']} ({con.get('nota')})")
    print(f"  P2 {datos['predicciones']['P2']['veredicto']} ({cob['categorias_cubiertas']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
