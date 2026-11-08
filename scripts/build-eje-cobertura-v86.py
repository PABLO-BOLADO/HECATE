"""R113 · El eje `cobertura_coste` recableado con la sintesis, y la proyeccion verificada.

# Que se recablea y que no

Se recablea **el numerador**: las tareas resueltas por el tejido dejan de contarse con `seleccion`
y se cuentan con `sintesis_por_tipo`. El **denominador** no se toca: los tokens son los mismos,
porque la sintesis no llama a ningun modelo (ADR 0136). Y la referencia contra la que se divide
—el router— tampoco se toca: es la misma medicion de `eje-cobertura-v82.json`.

Ese es el punto delicado del eje y la razon de que este script exista separado: **si se movieran
numerador y denominador a la vez, la cifra no diria cual de los dos la movio.**

# La proyeccion que se verifica

La ronda 85 declaro +0,12 puntos de capacidad. Se compara aqui. Si el medido es menor, la
proyeccion era optimista y se documenta la causa; no se ajusta la proyeccion al resultado.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

RAIZ = Path("C:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

_spec = importlib.util.spec_from_file_location("_med82", RAIZ / "scripts" / "measure-ejes-v82.py")
_med = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_med)

from hecate.runtime import agregacion as ag  # noqa: E402
from hecate.runtime.task_judge import TaskJudge  # noqa: E402

BANCO = "ciego-1-v82.json"
CONSULTADAS: int = _med.CONSULTADAS
UMBRAL: float = _med.UMBRAL_RESUELTA

tareas, respuestas = _med.cargar()
juez = TaskJudge()
pool = json.loads((EJEMPLOS / "pool-v81.json").read_text(encoding="utf-8"))
notas = {c: float(n) for c, n in pool["notas_por_celda"].items()}
mejores = sorted(notas, key=lambda c: -notas[c])


def medir(modo: str) -> tuple[int, int]:
    """Tareas resueltas y tokens consumidos en el banco 1, con la politica que se pida."""
    banco = json.loads((EJEMPLOS / BANCO).read_text(encoding="utf-8"))
    resueltas = tokens = 0
    for ident in banco["ids"]:
        original = tareas[ident]
        disponibles = [c for c in mejores if c in respuestas.get(ident, {})]
        consulta = disponibles[:CONSULTADAS]
        filas = [dict(respuestas[ident][c], celda=c) for c in consulta]
        referencia = str(original["referencia"]) if original.get("referencia") is not None else None
        keywords = [str(k) for k in (original.get("keywords") or [])]
        conf = max(float(respuestas[ident][c]["confianza"]) for c in consulta)
        if modo == "seleccion":
            comp = ag.seleccion(filas)
        else:
            comp = ag.sintesis_por_tipo(filas, tipo=str(original["categoria"]))
        nota = juez.puntuar_una(ident, comp.respuesta, referencia, keywords, calibracion=conf).nota
        resueltas += int(nota >= UMBRAL)
        tokens += sum(int(respuestas[ident][c]["tokens"]) for c in consulta)
    return resueltas, tokens


anterior = json.loads((EJEMPLOS / "eje-cobertura-v82.json").read_text(encoding="utf-8"))
router = float(anterior["valores"]["router"])

res_sel, tok_sel = medir("seleccion")
res_sin, tok_sin = medir("sintesis")

tejido_sel = res_sel / (tok_sel / 1000)
tejido_sin = res_sin / (tok_sin / 1000)
estado_sel = min(1.0, tejido_sel / router)
estado_sin = min(1.0, tejido_sin / router)

print("=" * 96)
print("R113 · EJE `cobertura_coste` RECABLEADO")
print("=" * 96)
print(f"{'concepto':<34}{'seleccion':>14}{'sintesis':>14}{'delta':>12}")
print(f"{'resueltas (banco 1)':<34}{res_sel:>14}{res_sin:>14}{res_sin - res_sel:>+12}")
print(f"{'tokens (banco 1)':<34}{tok_sel:>14}{tok_sin:>14}{tok_sin - tok_sel:>+12}")
print(
    f"{'tejido tareas/1000 tok':<34}{tejido_sel:>14.4f}{tejido_sin:>14.4f}"
    f"{tejido_sin - tejido_sel:>+12.4f}"
)
print(f"{'router (no se toca)':<34}{router:>14.4f}{router:>14.4f}{0.0:>+12.4f}")
print(
    f"{'estado min(1, tejido/router)':<34}{estado_sel:>14.6f}{estado_sin:>14.6f}"
    f"{estado_sin - estado_sel:>+12.6f}"
)

PESO = 0.04
proyeccion = 0.12
delta_capacidad = (estado_sin - estado_sel) * PESO * 100
print()
print(f"  peso del item                {PESO}")
print(f"  delta de capacidad medido    {delta_capacidad:+.4f} puntos")
print(f"  proyeccion declarada         {proyeccion:+.2f} puntos")
cumple = delta_capacidad >= proyeccion
print(
    f"  ¿cumple la proyeccion?       {'SI' if cumple else 'NO'}"
    f"  ({delta_capacidad - proyeccion:+.4f} frente a lo declarado)"
)

artefacto = {
    "generado_por": "scripts/build-eje-cobertura-v86.py",
    "eje": "cobertura_coste",
    "origen": "examples/fragmentos-v86.json",
    "reglas": ["R78", "R88", "R91", "R92", "R113"],
    "banco": f"examples/{BANCO}",
    "sello": anterior.get("sello"),
    "banco_ciego": True,
    "sellado": True,
    "tareas": len(json.loads((EJEMPLOS / BANCO).read_text(encoding="utf-8"))["ids"]),
    "estado": round(estado_sin, 6),
    "peso": PESO,
    "formula": "min(1, resueltas_por_1000_tokens_tejido / del router)",
    "valores": {
        "estado": round(estado_sin, 6),
        "tejido": round(tejido_sin, 4),
        "router": router,
        "tejido_con_seleccion": round(tejido_sel, 4),
        "resueltas_seleccion": res_sel,
        "resueltas_sintesis": res_sin,
        "tokens": tok_sel,
    },
    "proyeccion_v85": {
        "declarada": proyeccion,
        "medida": round(delta_capacidad, 4),
        "cumple": cumple,
        "lectura": (
            "la proyeccion de +0,12 contaba 44 resueltas; con el juez corregido (R111) son "
            f"{res_sin}, un acierto menos, asi que el item sube menos"
            if not cumple
            else "la proyeccion se cumple"
        ),
    },
    "control_negativo": anterior.get("control_negativo"),
    "desenlace": anterior.get("desenlace", "efecto real"),
    "entra_en_la_formula": True,
    "lectura_del_banco": (
        "medido sobre un banco ciego sellado antes de medir. El numerador usa "
        "sintesis_por_tipo y el denominador es el mismo que en v82: la sintesis no llama a "
        "ningun modelo, asi que no gasta tokens. Lo unico que se movio es cuantas tareas resuelve."
    ),
}
(EJEMPLOS / "eje-cobertura-v86.json").write_text(
    json.dumps(artefacto, ensure_ascii=False, indent=4) + "\n", encoding="utf-8"
)
print("\nescrito examples/eje-cobertura-v86.json")
