"""La tabla del eje de capacidad, ejecutada de 11 a 22 victorias (T9 del prompt 97).

# Por que existe

El §0.2 del prompt 97 escribe la tabla a mano y el §5.2 la vuelve a escribir con otras cifras. La
ronda 96 pago dos veces el mismo defecto: **una tabla escrita a mano en un documento no la
recalcula nadie**, y cuando el denominador cambia se queda publicada la version vieja. Esta taba se
genera, se publica en `examples/eje-capacidad-v97.json` con su formula, y el documento la cita.

# Lo que NO hace

No mide. El estado del eje (11 de 22) es el que midio la ronda 96 y esta en
`examples/diagnostico-empate-v96.json`. Esto solo ejecuta la formula del eje sobre ese estado para
todos los pasos posibles, que es lo que R133 pide («la condicion se deriva ejecutando la formula»).
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "examples" / "eje-capacidad-v97.json"
DIAGNOSTICO = RAIZ / "examples" / "diagnostico-empate-v96.json"

#: El peso del eje en la formula de capacidad (R121 lo deja dentro: `entra_en_la_formula: true`).
PESO: float = 0.06

#: R38: la base es 68.92 y el objetivo 70.92 (ADR 0159). Se copia y no se lee del artefacto que se
#: comprueba, para que el objetivo no viaje con la medicion (R171.4).
OBJETIVO_DEL_RELEASE: float = 70.92


def _estado_de_hoy() -> tuple[int, int, float]:
    """El nivel medido y los discordantes, leidos del artefacto que los midio.

    Si el artefacto no esta, el script **se niega**: inventar el nivel seria publicar una tabla de
    pasos sobre un suelo que nadie midio.
    """
    if not DIAGNOSTICO.is_file():
        raise SystemExit(f"falta {DIAGNOSTICO.relative_to(RAIZ)}: no hay nivel que tabular")
    datos = json.loads(DIAGNOSTICO.read_text(encoding="utf-8"))
    eje = datos.get("el_eje") or {}
    nivel = int(eje.get("solo_tejido") or 0)
    discordantes = int(eje.get("discordantes") or 0)
    capacidad = float(
        (
            json.loads((RAIZ / "examples" / "dos-condiciones-v96.json").read_text(encoding="utf-8"))
        ).get("capacidad_hoy")
        or 0.0
    )
    if not nivel or not discordantes or not capacidad:
        raise SystemExit("el artefacto del eje no trae nivel, discordantes o capacidad")
    return nivel, discordantes, capacidad


def main() -> int:
    nivel, discordantes, capacidad = _estado_de_hoy()
    filas: list[dict[str, object]] = []
    for g in range(nivel, discordantes + 1):
        estado = g / discordantes
        delta = (estado - 0.5) * PESO * 100
        capacidad_nueva = round(capacidad + delta, 4)
        filas.append(
            {
                "victorias": g,
                "estado": round(estado, 4),
                "delta_puntos": round(delta, 4),
                "capacidad": capacidad_nueva,
                "cruza_el_objetivo": capacidad_nueva >= OBJETIVO_DEL_RELEASE,
                "es_el_nivel_de_hoy": g == nivel,
            }
        )
    alcanza = next((f["victorias"] for f in filas if f["cruza_el_objetivo"]), None)
    documento = {
        "generado_por": "scripts/eje-v97.py",
        "ronda": 97,
        "reglas": ["R78", "R103", "R126", "R133", "R167"],
        "generaciones": 0,
        "formula": "delta_puntos = (victorias / discordantes - 0.5) * 0.06 * 100",
        "fuente_del_nivel": "examples/diagnostico-empate-v96.json · el_eje.solo_tejido",
        "fuente_de_la_capacidad": "examples/dos-condiciones-v96.json · capacidad_hoy",
        "nivel_de_hoy": nivel,
        "discordantes": discordantes,
        "capacidad_de_hoy": capacidad,
        "objetivo_del_release": OBJETIVO_DEL_RELEASE,
        "victorias_que_cruzan": alcanza,
        "pasos_que_faltan": (alcanza - nivel) if alcanza is not None else None,
        "tabla": filas,
    }
    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    print("| victorias | estado | delta | capacidad | cruza |")
    print("| ---: | ---: | ---: | ---: | :---: |")
    for fila in filas:
        marca = " **si**" if fila["cruza_el_objetivo"] else "no"
        print(
            f"| {fila['victorias']} | {fila['estado']:.4f} | {fila['delta_puntos']:+.4f} | "
            f"{fila['capacidad']:.4f} |{marca} |"
        )
    print(f"\ncruzan a partir de {alcanza}: faltan {alcanza - nivel} victorias sobre {nivel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
