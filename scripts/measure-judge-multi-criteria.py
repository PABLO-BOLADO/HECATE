"""Mide el juez multicriterio y demuestra que su criterio de aceptacion esta mal planteado.

# Lo que se mide

1. Los pesos aprendidos contra el unico objetivo disponible (el juez graduado, como pide el
   ticket cuando no hay anotacion humana).
2. El ``R²`` de longitud con esos pesos.
3. **El barrido del peso del castigo por longitud**, que es la demostracion: al subirlo, el ``R²``
   sube. Es decir, el juez que el ticket propone como «menos sesgado» es el que mas ``R²`` tiene.
4. La metrica que **si** mide lo que se quiere medir: si la version rellena de una respuesta
   correcta puntua menos que la limpia.

Uso:
    python scripts/measure-judge-multi-criteria.py
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from hecate.runtime.embedding_judge import EmbeddingJudge
from hecate.runtime.graded_judge import GradedJudge, graduar_banco
from hecate.runtime.multi_criteria_judge import MultiCriteriaJudge, Pesos

RAIZ = Path(__file__).resolve().parent.parent
TAREAS = RAIZ / "examples" / "judge-tasks.json"
PROBE = RAIZ / "examples" / "judge-probe.json"

# El ticket pide aprender sobre 100 tareas y validar en 40. Se respeta el corte por indice de
# tarea, no por muestra: partir las muestras dejaria variantes de la misma tarea a los dos lados
# y el holdout no seria fuera de muestra.
TAREAS_AJUSTE = 100


def pearson(x: list[float], y: list[float]) -> float:
    """Correlacion de Pearson."""
    mx = statistics.fmean(x)
    my = statistics.fmean(y)
    sx = sum((a - mx) ** 2 for a in x) ** 0.5
    sy = sum((b - my) ** 2 for b in y) ** 0.5
    if sx == 0 or sy == 0:
        return 0.0
    return sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True)) / (sx * sy)


def main() -> int:
    """Ejecuta la medicion."""
    tareas = json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]
    muestras = json.loads(PROBE.read_text(encoding="utf-8"))["muestras"]
    por_id = {str(t["id"]): t for t in tareas}

    embedding = EmbeddingJudge()
    pares = [(str(m["respuesta"]), str(por_id[str(m["id"])]["referencia"])) for m in muestras]
    senal_embedding = embedding.score_lote(pares)

    graduado = GradedJudge(graduar_banco(tareas))
    senal_graduada = [
        graduado.score(str(m["prompt"]), str(m["respuesta"]), str(m["id"])) for m in muestras
    ]

    longitudes = [float(m["longitud"]) for m in muestras]  # type: ignore[arg-type]

    # Corte por tarea, no por muestra.
    ids_ordenados = sorted({str(m["id"]) for m in muestras})
    ids_ajuste = set(ids_ordenados[:TAREAS_AJUSTE])
    indice_ajuste = [i for i, m in enumerate(muestras) if str(m["id"]) in ids_ajuste]
    indice_holdout = [i for i, m in enumerate(muestras) if str(m["id"]) not in ids_ajuste]
    print(f"ids_ajuste={len(ids_ajuste)} ids_holdout={len(ids_ordenados) - TAREAS_AJUSTE}")
    print(f"muestras_ajuste={len(indice_ajuste)} muestras_holdout={len(indice_holdout)}")

    juez = MultiCriteriaJudge()
    ajuste = juez.ajustar(
        [senal_embedding[i] for i in indice_ajuste],
        [senal_graduada[i] for i in indice_ajuste],
        [longitudes[i] for i in indice_ajuste],
        [senal_graduada[i] for i in indice_ajuste],
        "graded (proxy: no hay anotacion humana)",
    )
    print(f"pesos_embedding={ajuste.pesos.embedding:.4f}")
    print(f"pesos_graduado={ajuste.pesos.graduado:.4f}")
    print(f"pesos_castigo_longitud={ajuste.pesos.castigo_longitud:.4f}")
    print(f"ajuste_r2={ajuste.r2_del_ajuste:.4f}")

    notas = juez.puntuar(senal_embedding, senal_graduada, longitudes)
    r = pearson([longitudes[i] for i in indice_holdout], [notas[i] for i in indice_holdout])
    print(f"holdout_r2_longitud_con_pesos_aprendidos={r * r:.4f}")

    # ---- La demostracion: el castigo por longitud SUBE el R2.
    print("barrido_castigo_longitud,pesos,r2_longitud,media_rellena,media_limpia")
    for peso in (0.0, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0):
        candidato = MultiCriteriaJudge(Pesos(1.0, 1.0, peso))
        valores = candidato.puntuar(senal_embedding, senal_graduada, longitudes)
        rr = pearson(longitudes, valores)
        por_tarea: dict[str, dict[str, float]] = {}
        for muestra, valor in zip(muestras, valores, strict=True):
            por_tarea.setdefault(str(muestra["id"]), {})[str(muestra["variante"])] = valor
        limpia = statistics.fmean(v["referencia"] for v in por_tarea.values())
        rellena = statistics.fmean(v["rellena"] for v in por_tarea.values())
        print(f"  {peso:.2f},1.0,1.0,{rr * rr:.4f},{rellena:.4f},{limpia:.4f}")

    # ---- La metrica correcta: cuantas tareas castigan el relleno.
    final = MultiCriteriaJudge(Pesos(1.0, 1.0, 1.0))
    valores = final.puntuar(senal_embedding, senal_graduada, longitudes)
    por_tarea = {}
    for muestra, valor in zip(muestras, valores, strict=True):
        por_tarea.setdefault(str(muestra["id"]), {})[str(muestra["variante"])] = valor
    castiga = sum(1 for v in por_tarea.values() if v.get("rellena", 0.0) < v.get("referencia", 1.0))
    gana_loro = sum(1 for v in por_tarea.values() if v.get("loro", 0.0) > v.get("referencia", 0.0))
    print(f"tareas={len(por_tarea)}")
    print(f"castiga_el_relleno={castiga}")
    print(f"loro_gana={gana_loro}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
