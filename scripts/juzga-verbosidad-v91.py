"""Aplica el juez vigente de tres componentes al volcado y mide si la nota premia la longitud.

T25, medido de verdad: no con la cobertura de la referencia sola, sino con el `TaskJudge` completo
que es el que decide. La diferencia importa:

- la **corrección** (40 %) mide si la referencia aparece;
- el **razonamiento** (40 %) premia pasos declarados y resultado al final;
- la **calibración** (20 %) es de tanda y aqui no hay confianzas, asi que su peso se reparte.

Si la nota sube con los tokens **mientras la correccion no sube**, el premio a la longitud es del
componente de razonamiento, y eso es un defecto del juez, no una virtud de la respuesta.

Uso::

    .venv/Scripts/python.exe scripts/juzga-verbosidad-v91.py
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
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402


def _pearson(xs: list[float], ys: list[float]) -> tuple[float, float, float]:
    """Pearson, t y p (aproximacion normal, n grande). Devuelve `(r, t, p)`."""
    n = len(xs)
    if n < 3:
        return 0.0, 0.0, 1.0
    mx = statistics.fmean(xs)
    my = statistics.fmean(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs) / n)
    sy = math.sqrt(sum((y - my) ** 2 for y in ys) / n)
    r = cov / (sx * sy) if sx > 0 and sy > 0 else 0.0
    t_est = r * math.sqrt((n - 2) / max(1e-12, 1 - r * r))
    p = 2 * (1 - 0.5 * (1 + math.erf(abs(t_est) / math.sqrt(2))))
    return r, t_est, p


def main() -> int:
    """Puntua las 840 respuestas con el juez vigente y publica las correlaciones."""
    tareas = {
        str(t["id"]): t
        for t in json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    }
    filas = json.loads((EJEMPLOS / "emergence-raw-v2.json").read_text(encoding="utf-8"))["filas"]
    juez = TaskJudge()

    tokens: list[float] = []
    noto: list[float] = []
    correccion: list[float] = []
    razonamiento: list[float] = []
    por_celda: dict[str, list[tuple[float, float]]] = defaultdict(list)

    for fila in filas:
        ref = tareas.get(str(fila["tarea"]))
        if ref is None:
            continue
        v = juez.puntuar_una(
            tarea=str(fila["tarea"]),
            respuesta=str(fila["respuesta"]),
            referencia=str(ref["referencia"]),
            keywords=list(ref.get("keywords") or []),
        )
        tokens.append(float(fila["tokens"]))
        noto.append(v.nota)
        correccion.append(v.correccion)
        razonamiento.append(v.razonamiento)
        por_celda[str(fila["celda"])].append((float(fila["tokens"]), v.nota))

    r_nota, t_nota, p_nota = _pearson(tokens, noto)
    r_corr, t_corr, p_corr = _pearson(tokens, correccion)
    r_raz, t_raz, p_raz = _pearson(tokens, razonamiento)

    print("=== la nota del juez vigente contra los tokens ===")
    print(f"  n = {len(tokens)} respuestas")
    print(
        f"  nota media {statistics.fmean(noto):.4f} · tokens medios {statistics.fmean(tokens):.2f}"
    )
    print()
    print(f"  {'magnitud':16s} {'Pearson':>9} {'t':>7} {'p':>10}  significativo")
    for nombre, (r, t_est, p) in (
        ("nota", (r_nota, t_nota, p_nota)),
        ("correccion", (r_corr, t_corr, p_corr)),
        ("razonamiento", (r_raz, t_raz, p_raz)),
    ):
        sig = "si" if p < 0.05 else "no"
        print(f"  {nombre:16s} {r:+9.4f} {t_est:7.2f} {p:10.2e}  {sig}")

    print()
    print("=== nota media por celula, y su longitud ===")
    print(f"  {'celula':24s} {'n':>4} {'tokens':>7} {'nota':>7}")
    por_celda_resumen: dict[str, dict[str, float]] = {}
    for celda, pares in sorted(por_celda.items()):
        tk = [p[0] for p in pares]
        nt = [p[1] for p in pares]
        por_celda_resumen[celda] = {
            "n": len(pares),
            "tokens_medios": round(statistics.fmean(tk), 2),
            "nota_media": round(statistics.fmean(nt), 4),
        }
        print(
            f"  {celda:24s} {len(pares):4d} {statistics.fmean(tk):7.2f} {statistics.fmean(nt):7.4f}"
        )

    veredicto = (
        "la nota SI premia la longitud"
        if p_nota < 0.05 and r_nota > 0
        else "la nota NO premia la longitud de forma significativa"
    )
    separado = (
        "y el premio viene del componente de RAZONAMIENTO, no de la correccion: la correccion no "
        "sube con los tokens"
        if p_raz < 0.05 and r_raz > 0 and (p_corr >= 0.05 or r_corr <= 0)
        else ""
    )
    print()
    print("=== el veredicto ===")
    print(f"  {veredicto}")
    if separado:
        print(f"  {separado}")

    artefacto = {
        "generado_por": "scripts/juzga-verbosidad-v91.py",
        "reglas": "R84, R111, R138, R143",
        "juez": "TaskJudge de tres componentes (el vigente, R138)",
        "n": len(tokens),
        "nota_media": round(statistics.fmean(noto), 4),
        "tokens_medios": round(statistics.fmean(tokens), 2),
        "correlaciones": {
            "nota_vs_tokens": {
                "pearson": round(r_nota, 4),
                "t": round(t_nota, 2),
                "p": round(p_nota, 6),
                "significativo": p_nota < 0.05,
            },
            "correccion_vs_tokens": {
                "pearson": round(r_corr, 4),
                "t": round(t_corr, 2),
                "p": round(p_corr, 6),
                "significativo": p_corr < 0.05,
            },
            "razonamiento_vs_tokens": {
                "pearson": round(r_raz, 4),
                "t": round(t_raz, 2),
                "p": round(p_raz, 6),
                "significativo": p_raz < 0.05,
            },
        },
        "por_celula": por_celda_resumen,
        "veredicto": veredicto,
        "separacion_de_causas": separado,
        "aviso": (
            "el volcado NO es el producto (lleva un system de brevedad que el producto no manda). "
            "Lo que se mide aqui es la ESTRUCTURA del juez, no la del sistema"
        ),
    }
    destino = EJEMPLOS / "juez-verbosidad-v91.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
