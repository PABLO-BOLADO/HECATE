"""Analiza el volcado del banco: longitudes, donde esta la cifra y la correlacion nota/tokens.

T21 (longitud de la referencia), T22 (longitud por celula y categoria), T23 (donde esta la cifra),
T24 (coste de la verbosidad por categoria) y T25 (Pearson nota/tokens).

# Lo que este script NO hace

No genera nada. Lee `examples/judge-tasks.json` y `examples/emergence-raw-v2.json`, que ya
existen, y publica la aritmetica. El volcado es de la `v3.6.0` y se usa **como estructura**, no
como medida del producto: sus respuestas salieron con un `system` de brevedad que el producto no
manda
(`docs/operations/configuracion-del-producto-v91.md`).

Uso::

    .venv/Scripts/python.exe scripts/analiza-verbosidad-v91.py
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"

#: La ventana de tokens para T23: cuantos tokens desde el principio o desde el final se miran.
VENTANA = 15

#: Aproximacion de tokens por caracter cuando no hay tokenizador real para la referencia.
#: Se declara porque es una aproximacion: `judge-tasks.json` guarda texto, no ids.
CARACTERES_POR_TOKEN = 4.0


def _tareas() -> list[dict[str, object]]:
    """El banco de 140 tareas, con su categoria y su referencia."""
    datos = json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))
    return list(datos["tareas"])


def _filas() -> list[dict[str, object]]:
    """Las 840 respuestas del volcado."""
    datos = json.loads((EJEMPLOS / "emergence-raw-v2.json").read_text(encoding="utf-8"))
    return list(datos["filas"])


def _percentil(valores: list[float], p: float) -> float:
    """Percentil por interpolacion lineal, sin dependencias externas."""
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    if len(ordenados) == 1:
        return ordenados[0]
    pos = (len(ordenados) - 1) * p
    bajo = math.floor(pos)
    alto = math.ceil(pos)
    if bajo == alto:
        return ordenados[bajo]
    return ordenados[bajo] + (ordenados[alto] - ordenados[bajo]) * (pos - bajo)


def t21_longitud_de_la_referencia(tareas: list[dict[str, object]]) -> dict[str, object]:
    """T21: cuanto miden las 140 referencias, en caracteres y en tokens estimados."""
    caracteres = [len(str(t["referencia"])) for t in tareas]
    tokens = [c / CARACTERES_POR_TOKEN for c in caracteres]
    resultado = {
        "tareas": len(caracteres),
        "caracteres": {
            "media": round(statistics.fmean(caracteres), 2),
            "mediana": round(statistics.median(caracteres), 2),
            "p90": round(_percentil(caracteres, 0.9), 2),
            "min": min(caracteres),
            "max": max(caracteres),
        },
        "tokens_estimados": {
            "media": round(statistics.fmean(tokens), 2),
            "mediana": round(statistics.median(tokens), 2),
            "p90": round(_percentil(tokens, 0.9), 2),
        },
        "como_se_estima": (
            f"caracteres / {CARACTERES_POR_TOKEN}: el banco guarda texto, no ids de token. Es una "
            "aproximacion declarada, no una medicion del tokenizador"
        ),
    }
    print("=== T21 · la longitud de la referencia ===")
    print(
        f"  140 referencias · {resultado['caracteres']['media']} caracteres de media "
        f"(mediana {resultado['caracteres']['mediana']}, p90 {resultado['caracteres']['p90']})"
    )
    print(
        f"  en tokens estimados: {resultado['tokens_estimados']['mediana']} de mediana, "
        f"{resultado['tokens_estimados']['p90']} en p90"
    )
    return resultado


def t22_longitud_por_celula(
    tareas: list[dict[str, object]], filas: list[dict[str, object]]
) -> dict[str, object]:
    """T22: tokens por celula y por categoria, con media, p50 y p90."""
    categoria_de = {str(t["id"]): str(t["categoria"]) for t in tareas}
    por_celda: dict[str, list[float]] = defaultdict(list)
    por_categoria: dict[str, list[float]] = defaultdict(list)
    por_par: dict[tuple[str, str], list[float]] = defaultdict(list)
    for fila in filas:
        celda = str(fila["celda"])
        tokens = float(fila["tokens"])
        cat = categoria_de.get(str(fila["tarea"]), "?")
        por_celda[celda].append(tokens)
        por_categoria[cat].append(tokens)
        por_par[celda, cat].append(tokens)

    def _resumen(valores: list[float]) -> dict[str, float]:
        return {
            "n": len(valores),
            "media": round(statistics.fmean(valores), 2),
            "p50": round(statistics.median(valores), 2),
            "p90": round(_percentil(valores, 0.9), 2),
        }

    resultado = {
        "por_celula": {c: _resumen(v) for c, v in sorted(por_celda.items())},
        "por_categoria": {c: _resumen(v) for c, v in sorted(por_categoria.items())},
        "por_celula_y_categoria": {
            f"{c}|{cat}": _resumen(v) for (c, cat), v in sorted(por_par.items())
        },
    }

    print("\n=== T22 · la longitud de las respuestas, por celula ===")
    print(f"  {'celula':24s} {'n':>4} {'media':>7} {'p50':>6} {'p90':>6}")
    for celda, r in resultado["por_celula"].items():
        print(f"  {celda:24s} {r['n']:4d} {r['media']:7.2f} {r['p50']:6.1f} {r['p90']:6.1f}")
    print("\n  por categoria (las seis celulas juntas):")
    print(f"  {'categoria':18s} {'n':>5} {'media':>7} {'p50':>6} {'p90':>6}")
    for cat, r in resultado["por_categoria"].items():
        print(f"  {cat:18s} {r['n']:5d} {r['media']:7.2f} {r['p50']:6.1f} {r['p90']:6.1f}")
    return resultado


def t23_donde_esta_la_cifra(
    tareas: list[dict[str, object]], filas: list[dict[str, object]]
) -> dict[str, object]:
    """T23: en cuantas respuestas la respuesta util cae en los primeros o en los ultimos tokens.

    # Como se decide «donde esta la cifra»

    No se adivina: se busca la **referencia** dentro de la respuesta, palabra por palabra. Si las
    palabras de la referencia aparecen juntas al principio, la cifra esta al principio; si
    aparecen al final, esta al final. Con una referencia de una sola palabra (`4`), la prueba es
    exacta.
    """
    referencia_de = {str(t["id"]): str(t["referencia"]).strip().lower() for t in tareas}
    al_principio = 0
    al_final = 0
    en_medio = 0
    no_aparece = 0
    total = 0
    for fila in filas:
        ref = referencia_de.get(str(fila["tarea"]), "")
        if not ref:
            continue
        palabras = str(fila["respuesta"]).lower().split()
        if not palabras:
            continue
        total += 1
        ventana_ini = palabras[:VENTANA]
        ventana_fin = palabras[-VENTANA:]
        ref_tokens = ref.split()
        en_ini = all(p in " ".join(ventana_ini) for p in ref_tokens)
        en_fin = all(p in " ".join(ventana_fin) for p in ref_tokens)
        if en_ini:
            al_principio += 1
        elif en_fin:
            al_final += 1
        elif all(p in " ".join(palabras) for p in ref_tokens):
            en_medio += 1
        else:
            no_aparece += 1

    resultado = {
        "ventana_de_tokens": VENTANA,
        "respuestas_medidas": total,
        "al_principio": al_principio,
        "al_final": al_final,
        "en_medio": en_medio,
        "no_aparece": no_aparece,
        "fraccion_al_final": round(al_final / total, 4) if total else 0.0,
        "fraccion_al_principio": round(al_principio / total, 4) if total else 0.0,
        "criterio_del_prompt": (
            "si la cifra esta al final en mas del 80 %, la verbosidad no es decoracion: es la "
            "estructura que el juez lee"
        ),
    }
    print(f"\n=== T23 · donde esta la cifra (ventana de {VENTANA} tokens) ===")
    print(f"  respuestas medidas: {total}")
    for clave in ("al_principio", "al_final", "en_medio", "no_aparece"):
        pct = resultado[clave] / total * 100 if total else 0.0
        print(f"  {clave:14s} {resultado[clave]:5d}  ({pct:5.1f} %)")
    print(
        f"  el criterio del prompt (>80 % al final): "
        f"{'SE CUMPLE' if resultado['fraccion_al_final'] > 0.80 else 'NO se cumple'}"
    )
    return resultado


def t24_coste_por_categoria(
    tareas: list[dict[str, object]], filas: list[dict[str, object]]
) -> dict[str, object]:
    """T24: tokens que sobran sobre la longitud de la referencia, por categoria."""
    categoria_de = {str(t["id"]): str(t["categoria"]) for t in tareas}
    ref_tokens_de = {str(t["id"]): len(str(t["referencia"])) / CARACTERES_POR_TOKEN for t in tareas}
    sobrantes: dict[str, list[float]] = defaultdict(list)
    tokens_reales: dict[str, list[float]] = defaultdict(list)
    for fila in filas:
        cat = categoria_de.get(str(fila["tarea"]), "?")
        tokens = float(fila["tokens"])
        ref = ref_tokens_de.get(str(fila["tarea"]), 0.0)
        sobrantes[cat].append(tokens - ref)
        tokens_reales[cat].append(tokens)

    resultado = {
        cat: {
            "n": len(v),
            "tokens_medios": round(statistics.fmean(tokens_reales[cat]), 2),
            "referencia_estimada": round(
                statistics.fmean(
                    ref_tokens_de[t] for t in ref_tokens_de if categoria_de.get(t) == cat
                ),
                2,
            ),
            "sobrante_medio": round(statistics.fmean(v), 2),
            "sobrante_mediano": round(statistics.median(v), 2),
        }
        for cat, v in sorted(sobrantes.items())
    }
    print("\n=== T24 · el coste de la verbosidad, por categoria ===")
    print(f"  {'categoria':18s} {'n':>4} {'tokens':>7} {'ref':>6} {'sobra':>7}")
    for cat, r in resultado.items():
        print(
            f"  {cat:18s} {r['n']:4d} {r['tokens_medios']:7.2f} "
            f"{r['referencia_estimada']:6.2f} {r['sobrante_medio']:7.2f}"
        )
    return resultado


def t25_correlacion_nota_tokens(
    tareas: list[dict[str, object]], filas: list[dict[str, object]]
) -> dict[str, object]:
    """T25: Pearson entre tokens y una nota de acuerdo con la referencia, con su p.

    # La nota que se usa, y por que no es el juez completo

    El juez de tres componentes necesita calibracion de tanda y un modelo de embeddings para el
    coseno; aqui se usa la **cobertura de la referencia** (fraccion de palabras de la referencia que
    aparecen en la respuesta), que es la componente de correccion y no depende de red. Se declara.

    Si la correlacion sale alta y significativa, la nota premia escribir mas. Ese es el defecto que
    R143 ataca, y medirlo aqui es lo que decide si acortar pierde nota de verdad o solo de fachada.
    """
    referencia_de = {str(t["id"]): str(t["referencia"]).strip().lower() for t in tareas}
    tokens: list[float] = []
    cobertura: list[float] = []
    for fila in filas:
        ref = referencia_de.get(str(fila["tarea"]), "")
        if not ref:
            continue
        palabras_ref = set(ref.split())
        palabras_resp = set(str(fila["respuesta"]).lower().split())
        if not palabras_ref:
            continue
        tokens.append(float(fila["tokens"]))
        cobertura.append(len(palabras_ref & palabras_resp) / len(palabras_ref))

    n = len(tokens)
    if n < 3:
        return {"n": n, "pearson": None}
    media_x = statistics.fmean(tokens)
    media_y = statistics.fmean(cobertura)
    cov = sum((x - media_x) * (y - media_y) for x, y in zip(tokens, cobertura, strict=True)) / n
    sx = math.sqrt(sum((x - media_x) ** 2 for x in tokens) / n)
    sy = math.sqrt(sum((y - media_y) ** 2 for y in cobertura) / n)
    r = cov / (sx * sy) if sx > 0 and sy > 0 else 0.0
    # t de Student y p aproximada por la normal (n grande).
    t_est = r * math.sqrt((n - 2) / max(1e-12, 1 - r * r))
    p_valor = 2 * (1 - 0.5 * (1 + math.erf(abs(t_est) / math.sqrt(2))))

    resultado = {
        "n": n,
        "pearson": round(r, 4),
        "t": round(t_est, 2),
        "p_valor": round(p_valor, 6),
        "significativo_al_5": p_valor < 0.05,
        "nota_usada": "cobertura de la referencia (fraccion de palabras presentes)",
        "tokens_medios": round(media_x, 2),
        "cobertura_media": round(media_y, 4),
    }
    print("\n=== T25 · la correlacion nota/tokens ===")
    print(f"  n = {n}")
    print(f"  Pearson(tokens, cobertura) = {r:+.4f}   t = {t_est:.2f}   p = {p_valor:.2e}")
    print(f"  significativo al 5 %: {'si' if resultado['significativo_al_5'] else 'no'}")
    print(
        f"  lectura: {'mas tokens va con mas nota' if r > 0.1 else 'no hay premio a escribir mas'}"
        if resultado["significativo_al_5"]
        else "  lectura: la correlacion no es significativa"
    )
    return resultado


def main() -> int:
    """Ejecuta los cinco analisis y escribe el artefacto."""
    tareas = _tareas()
    filas = _filas()
    print(f"banco: {len(tareas)} tareas · volcado: {len(filas)} respuestas\n")

    artefacto = {
        "generado_por": "scripts/analiza-verbosidad-v91.py",
        "reglas": "R84, R123, R138, R143",
        "fuente": "examples/emergence-raw-v2.json (v3.6.0, con system de brevedad)",
        "aviso": (
            "el volcado NO es el producto: sus respuestas salieron con un mensaje de sistema de "
            "brevedad que el producto no manda. Se usa como estructura y como referencia de donde "
            "esta la cifra, no como medida del producto"
        ),
        "t21_longitud_de_la_referencia": t21_longitud_de_la_referencia(tareas),
        "t22_longitud_por_celula": t22_longitud_por_celula(tareas, filas),
        "t23_donde_esta_la_cifra": t23_donde_esta_la_cifra(tareas, filas),
        "t24_coste_por_categoria": t24_coste_por_categoria(tareas, filas),
        "t25_correlacion_nota_tokens": t25_correlacion_nota_tokens(tareas, filas),
    }

    destino = EJEMPLOS / "verbosidad-analisis-v91.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
