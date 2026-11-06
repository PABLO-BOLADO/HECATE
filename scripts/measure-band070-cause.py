"""Fase 2 · la banda 0,70 atacada por causa (R66).

Orden declarado en el ADR 0088: **la mas barata primero**. Esta es H1 + H2 en una sola pasada
porque las dos se contestan con el mismo volcado ya medido, sin inferencia nueva:

  * H1 — «el banco no es componible a 0,70»: cuantas tareas del banco se quedan en [0,60, 0,70)
    y cuantas pasan de 0,70. Si la masa esta justo debajo, el banco contiene material componible
    a 0,60 y casi nada a 0,70.
  * H2 — «el pool no alcanza 0,70»: cual es el score maximo de UNA respuesta individual por paso.
    Si el material de partida no llega, componer dos trozos no puede inventar calidad.

No genera ningun artefacto de medicion: lee los que ya existen y escribe un informe de texto.
"""

from __future__ import annotations

import json
import pathlib
import statistics

RAIZ = pathlib.Path(__file__).resolve().parent.parent

BANCO = RAIZ / "examples" / "composite-bank-v77.json"
MEDICION = RAIZ / "examples" / "collective-intelligence-v77.json"
#: Las notas por `tarea -> {celula -> nota}`. **No** se leen del volcado crudo
#: (`emergence-raw-v2.json`), que guarda respuesta, confianza, ms y tokens pero **no la nota**:
#: esa la produce el juez y vive en el artefacto rescorado. Confundirlos da un `KeyError: 'nota'`
#: que parece un defecto del dato y es haber leido el fichero equivocado.
NOTAS = RAIZ / "examples" / "emergence-rescored.json"

UMBRAL_VEREDICTO = 0.60
UMBRAL_RESUELTA = 0.70


def main() -> int:
    """Imprime el analisis de las dos hipotesis baratas."""
    banco = json.loads(BANCO.read_text(encoding="utf-8"))
    medicion = json.loads(MEDICION.read_text(encoding="utf-8"))
    notas: dict[str, dict[str, float]] = json.loads(NOTAS.read_text(encoding="utf-8"))["notas"]

    por_tarea = medicion["por_tarea"]
    tejidos = sorted((v["tejido"] for v in por_tarea.values()), reverse=True)

    print("== H1 · el banco, ¿es componible a 0,70? ==")
    print(f"  tareas del banco            {len(tejidos)}")
    print(f"  tejido >= 0,70              {sum(1 for x in tejidos if x >= UMBRAL_RESUELTA)}")
    media = sum(1 for x in tejidos if UMBRAL_VEREDICTO <= x < UMBRAL_RESUELTA)
    print(f"  tejido en [0,60, 0,70)      {media}")
    print(f"  tejido en [0,50, 0,60)      {sum(1 for x in tejidos if 0.50 <= x < 0.60)}")
    print(f"  tejido < 0,50               {sum(1 for x in tejidos if x < 0.50)}")
    print(f"  mediana del tejido          {statistics.median(tejidos):.4f}")
    print(f"  maximo del tejido           {tejidos[0]:.4f}")
    print("  las diez mejores:")
    for valor in tejidos[:10]:
        print(f"      {valor:.4f}")

    # H2: el techo del material de partida. Cada paso de una tarea compuesta es una tarea del
    # banco de 140; su score por celula es lo que hay disponible para componer.
    mejores_por_paso: list[float] = []
    for tarea in banco["tareas"]:
        for paso in tarea["pasos"]:
            origen = str(paso["tarea_de_origen"])
            if notas.get(origen):
                mejores_por_paso.append(max(notas[origen].values()))

    print()
    print("== H2 · el pool, ¿alcanza 0,70 en el material de partida? ==")
    if mejores_por_paso:
        print(f"  pasos analizados            {len(mejores_por_paso)}")
        print(f"  mejor celula >= 0,70        {sum(1 for x in mejores_por_paso if x >= 0.70)}")
        print(
            f"  mejor celula en [0,60,0,70) {sum(1 for x in mejores_por_paso if 0.60 <= x < 0.70)}"
        )
        print(f"  mejor celula < 0,60         {sum(1 for x in mejores_por_paso if x < 0.60)}")
        print(f"  mediana de la mejor celula  {statistics.median(mejores_por_paso):.4f}")
        print(f"  maximo de la mejor celula   {max(mejores_por_paso):.4f}")

    # H3 se contesta solo si H1 y H2 no explican; aqui se deja medida la holgura de coordinacion:
    # cuanto sube el tejido sobre el mejor material de partida de la MISMA tarea.
    holguras: list[float] = []
    for identificador, valor in por_tarea.items():
        tarea = next((t for t in banco["tareas"] if t["id"] == identificador), None)
        if tarea is None:
            continue
        material = [
            max(notas[str(p["tarea_de_origen"])].values())
            for p in tarea["pasos"]
            if str(p["tarea_de_origen"]) in notas and notas[str(p["tarea_de_origen"])]
        ]
        if len(material) == len(tarea["pasos"]):
            holguras.append(valor["tejido"] - statistics.fmean(material))

    print()
    print("== H3 · la coordinacion, ¿cuanto aporta sobre el material de partida? ==")
    if holguras:
        print(f"  tareas con material completo {len(holguras)}")
        print(f"  holgura mediana              {statistics.median(holguras):+.4f}")
        print(f"  holgura maxima               {max(holguras):+.4f}")
        print(f"  holgura minima               {min(holguras):+.4f}")
        print(f"  tareas donde componer AYUDA  {sum(1 for x in holguras if x > 0)}")
        print(f"  tareas donde componer EMPEORA{sum(1 for x in holguras if x < 0):>3}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
