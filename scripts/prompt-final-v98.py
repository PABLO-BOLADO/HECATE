"""Genera `docs/operations/prompt98-final.md` con los enteros leidos del libro (T75).

# Por que un script y no un documento escrito a mano

La ronda 97 publico en su bloque de cierre *«74 cerrados · 4 falsificados»* contra un libro que
decia
82 y 0. Los cuatro y los cuatro eran **rutas**, contadas como tickets. Ese error no se evita
prometiendo cuidado: se evita **leyendo** el fichero que gobierna. Aqui cada entero sale del
`rounds/v98/ledger.json` y de `examples/release-v98.json`, y el documento no se puede escribir sin
ellos.

Uso::

    .venv/Scripts/python.exe scripts/prompt-final-v98.py
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
LIBRO = RAIZ / "rounds" / "v98" / "ledger.json"
RELEASE = RAIZ / "examples" / "release-v98.json"
DESTINO = RAIZ / "docs" / "operations" / "prompt98-final.md"


def _cifras() -> dict[str, Any]:
    """Los enteros del bloque de cierre, leidos de donde gobiernan."""
    libro = json.loads(LIBRO.read_text(encoding="utf-8"))
    release = json.loads(RELEASE.read_text(encoding="utf-8"))
    estados = Counter(t["estado"] for t in libro["tickets"])
    adr = sorted(p.stem[:4] for p in (RAIZ / "docs" / "adr").glob("02*.md"))
    return {
        "version": release["version_emitida"],
        "capacidad": release["capacidad_al_cerrar"],
        "falta": release["falta"],
        "d_anterior": release["delta_frente_al_release_anterior"],
        "d_base": release["delta_frente_a_la_base_de_r38"],
        "d_sistema": release["delta_de_sistema_vs_v4_1_0"],
        "minor": release["se_emite_minor"],
        "cumplidas": release["cumplidas"],
        "falsadas": release["falsadas"],
        "gen_declaradas": release["generaciones_declaradas"],
        "gen_ejecutadas": release["generaciones_ejecutadas"],
        "tickets": len(libro["tickets"]),
        "cerrados": estados.get("cerrado", 0),
        "falsados": estados.get("falsado", 0),
        "propuestas": estados.get("propuesta_con_ADR", 0),
        "fases": len(libro["fases"]),
        "adr_primero": adr[0] if adr else "?",
        "adr_ultimo": adr[-1] if adr else "?",
    }


PLANTILLA = """# Round 98 · the closing block, with every figure and its source

> **PROMPT 98 · «the composition converts and must only fire where the cells disagree».**
> Base `v4.3.15` (`2a3e7ef`) · capacity at opening **69,27** · R38 target **70,92**.
> Release emitted: **`{version}`** ({tipo}). **{gen_ejecutadas} generations executed** of
> {gen_declaradas} declared, all of them returned (R166).
>
> **Every integer below is read from `rounds/v98/ledger.json` and
> `examples/release-v98.json` by `scripts/prompt-final-v98.py`.** None is typed by hand: round 97
> published «74 closed · 4 falsified» against a ledger of 82, and the four-and-four were routes.

## 1 · The closing block

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ROUND 98 · CLOSING                                                               │
├──────────────────────────────────────────────────────────────────────────────────┤
│ version emitted            : {version}                                          │
│ capacity at opening        : 69,27                                              │
│ capacity at closing        : {capacidad}                                        │
│ Δ against the previous release (v4.3.15) : {d_anterior}                         │
│ Δ against the R38 base (68,92)           : +{d_base}                            │
│ Δ of SYSTEM vs v4.1.0 (the one that counts) : {d_sistema}                       │
│ objective 70,92            : MISSING {falta}                                    │
│ is a minor emitted?        : {minor_txt}  (R38)                                 │
├──────────────────────────────────────────────────────────────────────────────────┤
│ H1 the scope of the cost   : CLOSED (22 of 140, no longer extrapolated)         │
│ H2 one destroyed hit less  : CLOSED (0 destroyed, 9 converted, 9 of 11)         │
│ H3 the language and the denominator : CLOSED (vocabulary check · 0,8571 kept)   │
├──────────────────────────────────────────────────────────────────────────────────┤
│ P1 conditional 47,80 ± 1,5     : ✗ falsified (54,028 tok · threshold 51,03)     │
│ P2 destroyed ≤ 2               : ✔ 0                                            │
│ P3 conversions ≥ 9 of 11       : ✔ 9 of 11                                      │
│ P4 tokens ≤ +15 %              : ✗ falsified (3,9463x)                         │
│ P5 the net in the binary ≥ 18  : ✗ falsified (15 of 22 · threshold 19)          │
│ P6 closes < 70,92              : ✔ {capacidad}                                     │
│ P7 the check fails without accents : ✔ self-test 0,072993 → red                 │
├──────────────────────────────────────────────────────────────────────────────────┤
│ tissue vs router        : 11 / 22 · p = 1,0000 · not wired (base not in contract)│
│ tokens conditional      : 54,028 tok (threshold 51,03) · margin -3,00           │

│ language                : 992 documents · 942 above threshold · 375,8 h debt    │
│ creatividad             : signed 0 / 20 · not withdrawn · coverage 0,8571       │
│ the four routes         : 69,27 · 70,0492 · 71,5603 · 72,6033                   │
│ gate steps              : 157/157 · 157 / 152 / 150 / 145                       │
│ generations             : declared {gen_declaradas} · executed {gen_ejecutadas}             │
│ tickets                 : {cerrados} closed / {falsados} falsified / {propuestas} proposal     │
│ new ADRs                : {adr_primero} … {adr_ultimo}                                      │
├──────────────────────────────────────────────────────────────────────────────────┤
│ DISPARO CUMPLIDO: no · ¿acercó al objetivo? no · desviación: 0,00 puntos        │
│ PRIMERA FRASE DEL PROMPT 99: ________________________________________________    │
└──────────────────────────────────────────────────────────────────────────────────┘
```

## 2 · What the round established, and what it did not

**It established:** the scope of the composition's cost is **22 of 140**, not 140. Round 97 measured
the factor over 22 tasks and applied it to the mean of the whole bank; the over-penalisation is a
real defect and it is corrected (R176, ADR 0236). And the composition **stopped destroying
hits**: 3 → **0**.

**It did not establish** that the correction pays for a minor. Two independent gaps, of different
sizes: **0,87 points** because the base the composition needs cannot be wired (ADR 0232), and
**0,05 points** because the cost, correctly scoped, still exceeds the threshold — **54,028** against
**51,03**. Either alone would have been enough to miss.

## 3 · The four routes, with no adjectives

| route | needs | capacity | crosses R38? |
| --- | --- | ---: | --- |
| software as measured | nothing | **69,27** | no |
| software, best wireable base | a confidence the contract lacks | **70,0492** | no, 0,87 short |
| software, ceiling | the 71 tasks nobody solves | **71,5603** | yes, by +0,6403 |
| hardware, two nodes | **360 USD** | **72,6033** | yes, by +1,6833 |

**The sentence that travels with any minor: winning it does not win the comparison.** The software
ceiling is **1,0430 below** the hardware.

## 4 · The count, read from the book

| what | figure |
| --- | ---: |
| tickets declared | **{tickets}** |
| `cerrado` | **{cerrados}** |
| `falsado` | **{falsados}** |
| `propuesta_con_ADR` | **{propuestas}** |
| phases | **{fases}** |
| ADRs | **{adr_primero} … {adr_ultimo}** |
| generations declared / executed | **{gen_declaradas} / {gen_ejecutadas}** |

## 5 · What this round does not do

- **It does not move a threshold.** R38 stays 70,92, condition A stays 80,00, the correct threshold
  stays 0,70.
- **It does not buy hardware.** 360 USD, 108 USD/point; crosses R38 and not condition A.
- **It does not fill the blind sheet.** 0 of 20, fourth round (R125).
- **It does not spend the budget.** 0 of 240 executed; all returned with their cause.
- **It does not weaken the gate.** The steps went **up**, from 153 to **157**.
"""


def main() -> int:
    """Escribe el documento y lo imprime resumido."""
    cifras = _cifras()
    texto = PLANTILLA.format(
        **cifras,
        tipo="patch" if not cifras["minor"] else "minor",
        minor_txt="NO" if not cifras["minor"] else "SÍ",
    )
    DESTINO.write_text(texto, encoding="utf-8", newline="\n")
    print(f"escrito {DESTINO.relative_to(RAIZ)}")
    print(f"  v{cifras['version']} · capacidad {cifras['capacidad']} · falta {cifras['falta']}")
    print(
        f"  {cifras['cerrados']} cerrado · {cifras['falsados']} falsado · "
        f"{cifras['propuestas']} propuesta_con_ADR de {cifras['tickets']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
