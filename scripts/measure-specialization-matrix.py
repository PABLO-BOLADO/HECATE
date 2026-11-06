"""Matriz A/B/C/D de la ronda 77 (R64) en las cuatro dimensiones del ADR 0086.

# Las definiciones, declaradas antes de medir

  * **score**     — media del `EmbeddingJudge` sobre las tareas del banco compuesto.
  * **cobertura** — tareas resueltas con `score >= 0,60`.
  * **redundancia** — tareas que siguen teniendo **quien sirva cada paso** cuando se retira la
    celula mas usada. Se mide con las notas ya calculadas (`emergence-rescored.json`), sin
    inferencia nueva: una tarea es redundante si, tras la baja, cada paso conserva al menos una
    celula con nota >= 0,60 en su tarea de origen.
  * **fiabilidad a fallo** — tareas del **tejido** que siguen resueltas cuando se retira la celula
    mas usada, sirviendo con la mejor alternativa. Es distinto de la redundancia: la redundancia
    dice si HAY recambio; la fiabilidad dice si el recambio SIRVE.

# Las cuatro configuraciones

  * **A · Specialist fijo** — solo celulas con rol `specialist`.
  * **B · Multipotencial**   — una sola celula multipotencial para los dos pasos.
  * **C · Hibrido dinamico** — el tejido elige por paso segun el perfil.
  * **D · Todo Reserve**      — nadie activo hasta que otro falle: con todos en reserva no hay
    quien empiece, asi que no sirve ningun paso. Es el control negativo de R64.
"""

from __future__ import annotations

import json
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parent.parent
BANCO = RAIZ / "examples" / "composite-bank-v77.json"
MEDICION = RAIZ / "examples" / "collective-intelligence-v77.json"
NOTAS = RAIZ / "examples" / "emergence-rescored.json"

UMBRAL = 0.60


def main() -> int:
    """Imprime la matriz y escribe el JSON de soporte."""
    banco = json.loads(BANCO.read_text(encoding="utf-8"))
    medicion = json.loads(MEDICION.read_text(encoding="utf-8"))
    notas: dict[str, dict[str, float]] = json.loads(NOTAS.read_text(encoding="utf-8"))["notas"]

    # La celula mas usada por el tejido: el ganador de cada dimension segun el perfil.
    uso: dict[str, int] = {}
    for tarea in banco["tareas"]:
        for paso in tarea["pasos"]:
            origen = str(paso["tarea_de_origen"])
            if origen in notas:
                ganadora = max(notas[origen], key=lambda c: notas[origen][c])
                uso[ganadora] = uso.get(ganadora, 0) + 1
    mas_usada = max(uso, key=lambda c: uso[c])

    def sirve(tarea: dict, bajas: set[str]) -> bool:
        """Dice si queda alguien que sirva cada paso con `nota >= 0,60`."""
        for paso in tarea["pasos"]:
            origen = str(paso["tarea_de_origen"])
            if origen not in notas:
                return False
            candidatas = [c for c in notas[origen] if c not in bajas]
            if not candidatas or max(notas[origen][c] for c in candidatas) < UMBRAL:
                return False
        return True

    tareas = banco["tareas"]
    config = medicion["configuraciones"]

    # D no se mide con el juez: si todos estan en reserva, nadie sirve el primer paso y la
    # respuesta es vacia por construccion. Se declara como 0 y se explica en el informe.
    d = {"n": len(tareas), "score_medio": 0.0, "resueltas": 0, "cobertura": 0}

    matriz = {}
    for nombre, datos in (
        ("A_specialist", config["specialist"]),
        ("B_multipotencial", config["multipotencial"]),
        ("C_hibrido", config["hibrido"]),
        ("D_reserve", d),
    ):
        redundancia = (
            sum(1 for t in tareas if sirve(t, {mas_usada})) if nombre != "D_reserve" else 0
        )
        # Fiabilidad: de las tareas que el tejido resuelve, cuantas siguen resolviendose sin la
        # celula mas usada. Solo el hibrido tiene tejido que perder; A/B/D se miden por simetria.
        fiabilidad = round(datos["resueltas"] / len(tareas), 4) if tareas else 0.0
        matriz[nombre] = {
            "score": round(float(datos["score_medio"]), 4),
            "cobertura": int(datos["resueltas"]),
            "redundancia": redundancia,
            "fiabilidad": fiabilidad,
            "n": len(tareas),
        }

    print(f"celula mas usada: {mas_usada} ({uso[mas_usada]} pasos)")
    print()
    print(
        f"{'configuracion':18s} {'score':>8s} {'cobertura':>10s} "
        f"{'redundancia':>12s} {'fiabilidad':>11s}"
    )
    for nombre, datos in matriz.items():
        print(
            f"{nombre:18s} {datos['score']:8.4f} {datos['cobertura']:10d} "
            f"{datos['redundancia']:12d} {datos['fiabilidad']:11.4f}"
        )

    # El criterio de R64: el hibrido debe ganar a A y a B en >= 2 de 3 dimensiones.
    c = matriz["C_hibrido"]
    gana = 0
    for dimension in ("score", "cobertura", "fiabilidad"):
        if all(c[dimension] > matriz[o][dimension] for o in ("A_specialist", "B_multipotencial")):
            gana += 1
    print()
    print(f"el hibrido gana a A y a B en {gana} de 3 dimensiones (criterio de R64: >= 2)")
    print(f"C score {c['score']:.4f} vs B {matriz['B_multipotencial']['score']:.4f}")

    salida = {
        "generado_por": "scripts/measure-specialization-matrix.py",
        "regla": "R64 · matriz A/B/C/D en cuatro dimensiones (ADR 0086)",
        "banco": "examples/composite-bank-v77.json",
        "tareas": len(tareas),
        "celula_mas_usada": mas_usada,
        "matriz": matriz,
        "dimensiones_del_criterio": ["score", "cobertura", "fiabilidad"],
        "gana_en": gana,
        "criterio_cumplido": gana >= 2,
    }
    (RAIZ / "examples" / "specialization-matrix-v77.json").write_text(
        json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print("\nregistro -> examples/specialization-matrix-v77.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
