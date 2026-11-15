# Phase 0 · The base, the gate and the counter — closing record

> **Round 97 · PROMPT 97.** T1–T8. Rules R1, R12, R38, R72, R73, R122, R127, R145, R159, R168, R170.
> **Zero generations.**
>
> Verification: `python scripts/check-fase.py 0`

## 1 · What the phase asked, in one line

Open the round on numbers that were **checked before they were believed**: the baseline, the three
facts, the ledger, the rules that govern, the seven predictions sealed **before** measuring, a gate
that has been seen failing, and the ADR that fixes the arithmetic of the minor.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T1** | cerrado | `docs/operations/prompt97-baseline.md` | baseline, thirteen figures | **69.27** · `delta_sistema` **−2.38** · **149** steps · **212** ADRs · clean tree |
| **T2** | cerrado | `docs/operations/prompt97-baseline.md` | the three facts, with their command | **70.9064 / 71.1791** · `union_corroborada` **8 vs 19** · `ninguna` **71** |
| **T3** | cerrado | `rounds/v97/ledger.json` | the ledger (T3) | **9 phases · 82 tickets · 420 + 40 generations** |
| **T4** | cerrado | `docs/operations/reglas-p97.md` | enumerate the rules and contrast them | **132 spelled out · 118 flags · 121 tuples · 50 govern** |
| **T5** | cerrado | `examples/predicciones-v97.json` | the seven predictions, sealed before measuring | `sello_sha256` **909256ed…** recomputable |
| **T6** | cerrado | `docs/operations/fase-0-closures-v97.md` | `preflight.sh` green, timed, and **knowing how to fail** | **3.5 s** green · red with a 147-character line · restored byte for byte |
| **T7** | cerrado | `scripts/cuenta-reglas.py` | the rule counter moves by one | **118 → 119 → 118** |
| **T8** | cerrado | `docs/adr/0223-the-arithmetic-of-the-minor.md` | ADR 0223 · the arithmetic and the two routes | criterion **18 of 22 = 71.1791** |

## 3 · T1 and T2 · the baseline, and the three facts that order the round

Thirteen figures, each with the command that produces it. **Every one of them that decides something
agrees with the prompt**; the nine that did not are in `docs/operations/desacuerdo-p97.md`, and none
of them changes the question the round asks.

**The three facts came out as the prompt said, all three:**

```text
H1 · 17/22 -> 70.9064 (does NOT cross 70.92: short by 0.0136)
     18/22 -> 71.1791 (crosses)
H2 · union_corroborada  tejido= 8  router=19  ventaja=-11   ·  pool material 58 of 140
H3 · {"n": 140, "discordantes": 22, "solo_tejido": 11, "solo_router": 11,
      "ambas": 47, "ninguna": 71, "estado": 0.5}
```

**H1 is the one that costs something.** The handover promised **71.19 at 17 of 22**; 17 gives
**70.9064**. The round's bar is **18**. The error went in the direction nobody notices: it promised
more about a number that almost arrives.

## 4 · T3 · the ledger, and why the round is 82 tickets and not 86

The prompt's §7 declares `8 + 8 + 12 + 10 + 10 + 10 + 8 + 8 + 6 + 6 = 86` over **ten** phases. **Those
ten phases are not written**: the written ones are **nine** (0–8) and their ranges T1–T82 sum **82**.
The last two addends were merged into a single phase 8.

```bash
$ .venv/Scripts/python.exe scripts/inicia-ledger.py --ronda 97
escrito rounds\v97\ledger.json
fases 9 · tickets 82 · generaciones 420 + 40
```

**The generator is `scripts/inicia-ledger.py`, not `estado-ronda.py --iniciar`.** The prompt's T3 asks
for the latter, which is **read-only** and has been for four rounds (94, 95, 96, 97). The generic
generator that round 96 left in the tree takes the plan as a datum; this round added the round-97
entry and made it stop hardcoding the previous round's closure suffix, which would have produced
`fase-N-closures-v96.md` files for a round that is not 96 — an artifact that exists and is not read
(R159).

**The estimated hours sum 59, not 42.** The §7 declares 42 h (`42 = 82 × 0.51`), while the same
paragraph declares a factor of 0.20. The nine phase headers sum 59. Round 96 compared real hours
against the sum of its headers (78), so this round does the same, and publishes both figures side by
side in `nota_de_horas`.

## 5 · T4 · the rules: 171 is a ceiling, not a census

The prompt says *"se enumeran las 171 vigentes"*. **171 is the ceiling of the numbering** (`R0` to
`R171`), and **41 of the 173 numbers between them have no line in the §4**. What the tree has:

| what | figure | command |
| --- | ---: | --- |
| rules spelled out in §4, one line each (with the 3 new) | **132** | `cuenta-reglas-p97.py` |
| `--solo-*` flags **registered and dispatched** | **118** | `scripts/cuenta-reglas.py` |
| `^COMPROBACIONES_*` tuples | **121** | `grep -cE "^COMPROBACIONES"` |
| **gate invocations, and green** | **50 of 50** | `todas-las-reglas-p96.py` |

**Only the last row measures governance.** The 121 tuples and the 118 flags are different quantities
because three tuples are grouped; publishing either as *the* count is the round-87 defect — a field
that is published and not read — in its counting form.

**Nineteen of the 132 are not named inside `check-rules.py`.** Four of those govern nowhere at all:
**R42, R99, R100 and R102**. R99 is an honest tombstone (the axis was withdrawn by its own control,
R121). **R42, R100 and R102 are debt**, and this round closes R100 *by making it checkable* — R173
counts `modelos_distintos` — while R42 and R102 are carried into phase 8 with a date.

## 6 · T5 · the seven predictions, sealed before measuring

`examples/predicciones-v97.json`, `sello_sha256 = 909256ed259905fd3b904caae2ed6bbdb66eb049a5dd8b3fcd11a203d051d0ab`,
over the canonical serialisation the file itself declares:

```text
json.dumps(predicciones, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
```

```bash
$ .venv/Scripts/python.exe scripts/predicciones-v97.py --verifica
  . sello de las siete predicciones intacto: 909256ed…
```

**The seal covers the predictions as written before measuring and does not cover `medido`,
`veredicto` or `donde`.** If those entered the seal, measuring would break the seal and the only way
out would be to re-seal after seeing the result — which is what R72 forbids.

**And R73 caught something in the baseline itself.** P3's bar is *convert 7 of the 11*; a coin does
that **27.44 %** of the time:

```bash
$ .venv/Scripts/python.exe -c "from math import comb; print(round(sum(comb(11,k) for k in range(7,12))/2**11,4))"
0.2744
```

**The number crosses; the evidence does not.** It is written in the baseline before measuring,
because after measuring it would look like an excuse.

## 7 · T6 · the gate is green, fast, and knows how to fail

```text
=== PREFLIGHT (R127) ===
  ✔ ruff check                    153 ms
  ✔ ruff format --check           158 ms
  ✔ cargo fmt --check             769 ms
  ✔ check-rules.py                432 ms
  ✔ check_metrics.py              199 ms
  ✔ audit-tickets.py             1384 ms

preflight en verde en 3465 ms (< 90 s es el criterio de P1)
```

**A check that has not been seen failing is not a check (R1).** So it was broken on purpose: a
147-character line appended to a versioned script.

```text
$ python c:/tmp/preflight-sabe-fallar-v97.py
tamano original de cuenta-reglas.py: 7625 B
con la linea de 147 caracteres: rc=1 rojo=True
restaurado byte a byte: True
tras restaurar: rc=0
```

**Red, then green, then byte-for-byte restored.** The same pattern was used for T7:

```text
$ python c:/tmp/contador-reglas-v97.py
contador de partida: 118
con la regla de prueba: 119 (esperado 119)
tras restaurar: 118 (esperado 118)
```

**118 → 119 → 118.** A rule that is declared and a rule that governs are not the same thing, and the
counter knows the difference. When R172, R173 and R174 land (T13, T28, T37) the counter must reach
**121** and the gate invocations **53**, with the four numbers travelling together:
**152 / 147 / 145 / 140**.

## 8 · T8 · ADR 0223, in five sections

`docs/adr/0223-the-arithmetic-of-the-minor.md`: what the handover promised, what the arithmetic says,
what closes and when, what happens if route A fails (R174), and the two conditions with who decides.

**The criterion of the round is written there, before the measurement: 18 of 22, not 17.**

---

*Round 97 · phase 0 · 8 tickets · 0 generations · preflight green in 3.5 s.*
