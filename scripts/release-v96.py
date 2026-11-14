"""Fase 7 · la decision de release con las siete predicciones y las dos deltas (R38, R103, R108).

# Por que existe

La ronda 96 abre y cierra en **69,27**, asi que la decision no es discutible: R38 pide 70,92 y
faltan 1,65. Lo que si hay que hacer con cuidado es **publicar las siete predicciones una por fila**
con su veredicto medido (R108: un `falsado` se cierra con tabla, nunca con prosa), y **las dos
deltas** (R103), porque una sola halaga.

# Lo que NO hace

No mueve ningun umbral y no elige la version que conviene: la version sale de la cifra.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJEMPLOS: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJEMPLOS / "release-v96.json"
PY = sys.executable

#: R38: base 68,92 y objetivo 70,92 (ADR 0159). No se mueven.
BASE_DE_R38: Final[float] = 68.92
OBJETIVO_DE_R38: Final[float] = 70.92
#: `RUF001` rechaza el signo menos tipografico dentro de un literal: se construye con `chr`.
MENOS: Final[str] = chr(0x2212)

#: Las siete predicciones, selladas en la fase 0 antes de medir (R12, R72, R73).
#: El veredicto de cada una se copia del acta de su fase, no se reinterpreta aqui.
PREDICCIONES: Final[list[dict[str, str]]] = [
    {
        "id": "P1",
        "que": "el margen de puntos de `tareas_compuestas_resueltas` es 0,0492 ± 0,002",
        "criterio": "fuera de banda -> la rampa o la base estan mal",
        "medido": "0,04918",
        "veredicto": "cumplida",
        "donde": "docs/operations/fase-1-closures-v96.md",
    },
    {
        "id": "P2",
        "que": "el mecanismo nuevo hace que el tejido gane >= 17 de los 22 discordantes",
        "criterio": "< 11 -> el mecanismo empeora; se publica y no se cablea (R164)",
        "medido": "11 de 22 (la mejor: `seleccion` y `consenso_textual`)",
        "veredicto": "falsada",
        "donde": "docs/operations/fase-2-closures-v96.md",
    },
    {
        "id": "P3",
        "que": "el mecanismo no sube los tokens mas de +15 %",
        "criterio": "> +30 % -> gana por escribir mas, que es el juez de longitud con otro nombre",
        "medido": f"`fusion_conclusion` +214,5 %; `union_corroborada` {MENOS}20,6 %",
        "veredicto": "falsada",
        "donde": "docs/operations/fase-2-closures-v96.md",
    },
    {
        "id": "P4",
        "que": "la ablacion nombra la causa y el delta de nota es >= 0,10",
        "criterio": "< 0,05 -> el mecanismo no produce la diferencia",
        "medido": (
            f"causa `composicion` nombrada; el delta de ventaja es {MENOS}11 / {MENOS}7 (negativo)"
        ),
        "veredicto": "falsada",
        "donde": "docs/operations/fase-2-closures-v96.md",
    },
    {
        "id": "P5",
        "que": (
            "las dos fuentes re-medidas dan `fuente_retirada: false` y al menos una conserva >= 1,0"
        ),
        "criterio": "las dos pierden margen -> se publica la bajada entera (R11)",
        "medido": "las dos con `fuente_retirada: false`; 1,9672 y 1,8590",
        "veredicto": "cumplida",
        "donde": "docs/operations/fase-3-closures-v96.md",
    },
    {
        "id": "P6",
        "que": "la capacidad cierra < 70,92 y no se emite `v4.4.0`",
        "criterio": ">= 70,92 -> si hay minor y R38 se cumple",
        "medido": "69,27 -> parche",
        "veredicto": "cumplida",
        "donde": "docs/adr/0222-release-decision.md",
    },
    {
        "id": "P7",
        "que": "el censo de documentos en espanol tiene cifra medida y >= 40 lotes posibles",
        "criterio": "sin censo -> no hay traduccion y se declara el hueco",
        "medido": "**896 de 911 documentos, 937 949 palabras, 469,0 h**; **6 lotes, no 40**",
        "veredicto": "cumplida en la cifra, falsada en el numero de lotes",
        "donde": "docs/operations/traduccion-v96.md",
    },
]


def main() -> int:
    # La capacidad se lee del artefacto que la publica junto a las dos condiciones, no de un `.md`:
    # un documento no es una fuente de datos y parsearlo es como se publican cifras que nadie midio.
    capacidad = json.loads((EJEMPLOS / "dos-condiciones-v96.json").read_text(encoding="utf-8"))[
        "capacidad_hoy"
    ]
    delta = json.loads(
        subprocess.run(
            [PY, str(RAIZ / "scripts" / "check-capacity-delta.py"), "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=str(RAIZ),
            check=False,
        ).stdout
    )
    falta = round(OBJETIVO_DE_R38 - float(capacidad), 4)
    minor = float(capacidad) >= OBJETIVO_DE_R38
    datos = {
        "ronda": 96,
        "regla": (
            "R38 (capacidad >= +2,00 o no hay minor), R103 (dos deltas), "
            "R108 (lo falsado con tabla)"
        ),
        "capacidad_al_abrir": 69.27,
        "capacidad_al_cerrar": capacidad,
        "delta_frente_al_release_anterior": 0.0,
        "delta_frente_a_la_base_de_r38": round(float(capacidad) - BASE_DE_R38, 4),
        "delta_de_sistema_vs_v4_1_0": delta.get("delta_sistema"),
        "delta_de_definicion": delta.get("delta_definicion"),
        "capacidad_con_umbrales_base": delta.get("capacidad_con_umbrales_base"),
        "base_de_r38": BASE_DE_R38,
        "objetivo": OBJETIVO_DE_R38,
        "falta": falta,
        "se_emite_minor": minor,
        "version_emitida": "4.4.0" if minor else "4.3.14",
        "predicciones": PREDICCIONES,
        "cumplidas": sum(1 for p in PREDICCIONES if p["veredicto"] == "cumplida"),
        "falsadas": sum(1 for p in PREDICCIONES if p["veredicto"] == "falsada"),
        "parciales": sum(1 for p in PREDICCIONES if "falsada en" in p["veredicto"]),
        "generaciones_declaradas": 460,
        "generaciones_ejecutadas": 0,
    }
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"escrito {SALIDA.name}")
    print(f"  capacidad {capacidad} · falta {falta} · minor={minor} -> v{datos['version_emitida']}")
    print(
        f"  delta release {datos['delta_frente_al_release_anterior']:+} · "
        f"delta base {datos['delta_frente_a_la_base_de_r38']:+} · "
        f"delta sistema {datos['delta_de_sistema_vs_v4_1_0']:+}"
    )
    print(
        f"  predicciones: {datos['cumplidas']} cumplidas · {datos['falsadas']} falsadas · "
        f"{datos['parciales']} parcial"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
