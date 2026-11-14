# Phase 7 · The cascade and the release — closing record

> **Round 96 · PROMPT 96.** T71–T78. Rules R11, R28, R38, R87, R103, R108, R122, R127, R166.
> **Zero generations.**
>
> Verification: `python scripts/check-fase.py 7`

## 1 · What the phase asked, in one line

Run the cascade after the last `.md`, decide the release from the figure, publish the falsified
predictions **with their table**, and tag only after the gate is green on the commit.

## 2 · The tickets

| ticket | estado | artefacto | qué | cifra |
| --- | --- | --- | --- | --- |
| **T71** | cerrado | `examples/metrics.json` | la cascada, en el orden exacto | **149 / 144 / 142 / 137** |
| **T72** | cerrado | `examples/release-v96.json` | la decisión de release (P6) | **69,27 → `v4.3.14`** |
| **T73** | cerrado | `docs/adr/0222-release-decision.md` | ADR 0222, con las siete predicciones por fila | Aceptado |
| **T74** | cerrado | `docs/adr/0222-release-decision.md` | lo falsado, con su tabla (R108) | **3 falsadas, 3 cumplidas, 1 parcial** |
| **T75** | cerrado | `docs/operations/prompt96-final.md` | el bloque de cierre de la ronda | 6 § |
| **T76** | cerrado | `docs/operations/fase-7-closures-v96.md` | `check-fase.py 7` en verde | 8 tickets |
| **T77** | cerrado | `scripts/verify.sh` | la puerta sobre el commit | **`[149/149]`** |
| **T78** | cerrado | `Cargo.toml` | la etiqueta, después de la puerta | **`v4.3.14`** |

## 3 · The decision, which is not a matter of opinion

| what | value |
| --- | ---: |
| capacity at open (`v4.3.13`) | 69,27 |
| capacity at close | **69,27** |
| **Δ against the release** | **+0,00** |
| Δ against the base of R38 (68,92) | **+0,35** |
| Δ of **system** against `v4.1.0` | **−2,38** |
| objective `v4.4.0` | 70,92 |
| **missing** | **1,65** |
| **release emitted** | **`v4.3.14`** (patch) |

**R38 asks for +2,00 of system. The system is at −2,38.** There is no reading of the rule that turns
that into a minor, and the round does not look for one.

## 4 · The seven predictions, and what was falsified

| # | prediction | measured | verdict |
| --- | --- | --- | --- |
| **P1** | margin of points 0,0492 ± 0,002 | **0,04918** | fulfilled |
| **P2** | the tissue wins ≥ 17 of 22 discordant | **11 of 22** | **falsified** |
| **P3** | tokens rise ≤ +15 % | `fusion_conclusion` **+214,5 %** | **falsified** |
| **P4** | the ablation names the cause, delta ≥ 0,10 | cause `composicion`, delta **−11 / −7** | **falsified** |
| **P5** | both sources `fuente_retirada: false`, one ≥ 1,0 | **1,9672** and **1,8590** | fulfilled |
| **P6** | closes < 70,92, no `v4.4.0` | **69,27** | fulfilled |
| **P7** | census measured and ≥ 40 lotes | 896 of 911 · 469,0 h · **6 lotes** | fulfilled in the figure, falsified in the count |

**The three falsified are the three that mattered.** P2 and P3 are *the proof of the product*; P4 is
*the name of the cause*. A round that falsifies its own proof and publishes it with the table is
doing the only thing it can do.

## 5 · The budget, declared and returned (R166)

| phase | declared | executed | returned |
| --- | ---: | ---: | ---: |
| 2 · the tissue against the router | 280 | **0** | 280 |
| 3 · the two sources | 140 | **0** | 140 |
| margin | 40 | **0** | 40 |
| **total** | **460** | **0** | **460** |

**Zero, and not by accident.** The data was already on disk: `emergence-raw-v2.json` carried the 840
rows and `calidad-banco-v94.json` the 140 tasks. Spending 420 generations to re-measure what is
already measured would have been buying the same answer twice.

## 6 · The cascade, in the exact order

```bash
bash scripts/count-tests.sh              # 149 / 144 · 919 docs · 212 ADR
python scripts/build-corpus-split.py
python scripts/sync_metrics.py
python scripts/check_metrics.py         # aligned
python scripts/check_versions.py        # 4.3.14 everywhere
```

**The four figures travel together: 149 / 144 / 142 / 137**, and `count-tests.sh` aborts if
`STEP_TOTAL` does not match the `section` invocations, so the subtraction is no longer written by hand
anywhere the gate reads.

## 7 · What this release does not do

- **It does not buy hardware**: the decision is the owner's (R171.3).
- **It does not lower condition A** to make the purchase fit (R171.4).
- **It does not wire the mechanism** (R164).
- **It does not fill in the blind sheet** of `creatividad` (R125).
- **It does not move R38.**

## 8 · The tag, and why after and not before

The label goes on **after** the gate is green on the commit, never before. `v3.9.0-rc1` was tagged
without re-running `verify.sh` and left four red tests on `main`; that is why `tag-guard.sh` exists and
why the pre-push hook refuses a label that does not point at the published commit.
