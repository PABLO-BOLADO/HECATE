# Baseline of round 98, and the three facts with their command

> **T1 and T2 of prompt 98.** Base `v4.3.15` (`2a3e7ef`) · capacity **69,27** · R38 objective **70,92**.
> **Every figure below is produced by the command beside it.** A figure without a command does not
> enter this document.
>
> The disagreements between the prompt and the tree are in [`desacuerdo-p98.md`](desacuerdo-p98.md),
> written **before** this document and before a single line of code.

## 1 · The thirteen figures

| # | figure | value | command |
| ---: | --- | ---: | --- |
| 1 | version in `Cargo.toml` | **4.3.15** | `grep '^version' Cargo.toml` |
| 2 | last tag | **`v4.3.15`** | `git describe --tags` |
| 3 | control-plane crates | **10** | `ls crates/core/` |
| 4 | Rust tests | **1420** (1414 run + 6 ignored) | `examples/metrics.json` → `rust_tests` |
| 5 | Python tests | **961** | idem → `python_tests` |
| 6 | gate steps | **152** | idem → `verify_steps` |
| 7 | the other three numbers | **147 / 145 / 140** | 152−5 · 152−7 · 152−5−7 |
| 8 | documents | **950** | idem → `docs_count` |
| 9 | ADRs | **218** | idem → `adr_count` |
| 10 | quality bench tasks | **140** | idem → `quality_bench_tasks` |
| 11 | last rule · free ADR | **R174** · **0229** | `grep -oE 'R1[0-9][0-9]' scripts/check-rules.py \| sort -u -V \| tail -1` · `ls docs/adr/02*.md` |
| 12 | capacity | **69,27** | `compute-capacity.py --json` |
| 13 | Δ of system against `v4.1.0` | **−2,38** | `check-capacity-delta.py --json` |

```text
$ .venv/Scripts/python.exe scripts/check-capacity-delta.py --json
{"capacidad_vigente": 69.27, "capacidad_con_umbrales_base": 62.36, "linea_base": 64.74,
 "linea_base_de": "v4.1.0 (docs/operations/real-progress.md en 6ca7ba0)",
 "delta_sistema": -2.38, "delta_definicion": 6.91, "minimo": 2.0, "cumple": false}
```

**`delta_sistema` is −2,38 and it is the delta that counts** (R103): the release delta says whether
*this round* moved anything; the system delta says whether the system is closer to the objective of
R38. **The 6,91 of `delta_definicion` is not a gain** — it is what happens when the same figures are
measured with the thresholds of the `v4.1.0`.

## 2 · H1, confirmed by deriving it

```text
ablación del banco entero : 5 521,6 tok   (39,44 × 140)
  de los cuales, las 22   :     298 tok
  de los cuales, las 118  :   5 223,6 tok  (44,27 cada una)
uniforme    = 39,44 × 4,9262        = 194,29 tok  →  Δtok = −0,9094
condicional = (5 223,6 + 1 468)/140 =  47,797 tok  →  Δtok = −0,1995
diferencia                          =             +0,7099
```

**The mechanism is one sentence**: the factor `4,9262` is **measured on the 22 discordant tasks** and
the round 97 **applied it to the mean of the whole bank**. Only 22 of 140 tasks pay the ×4,93; the
other 118 return the best single answer at its normal cost.

## 3 · H2, confirmed by deriving it

$$\Delta_{\text{eje}} = \left(\frac{g}{22} - 0{,}5\right) \times 6 \qquad \text{neto} = \Delta_{\text{eje}} + \Delta_{\text{tok}}$$

| `g` | Δ eje | neto with 194,30 | capacity | neto with 47,797 | capacity | crosses 70,92? |
| ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| 11 (ablation) | 0,0000 | −0,9094 | 68,36 | −0,1995 | 69,07 | no |
| 17 (today) | +1,6364 | +0,7270 | 69,9970 | **+1,4369** | **70,7069** | **no** |
| **18** | +1,9091 | +0,9997 | 70,2697 | **+1,7096** | **70,9796** | **yes** |
| 19 | +2,1818 | +1,2724 | 70,5424 | +1,9823 | 71,2523 | yes |
| 22 (ceiling) | +3,0000 | +2,0906 | 71,3606 | +2,8005 | 72,0705 | yes |

**17 does not cross with either cost. 18 crosses only with the conditional one.** The margin is
**0,0596 points** — the narrowest a round has had, and it is said at the opening and not at the close.

**The token threshold**: `neto ≥ 1,65 ⇔ tok ≤ 51,03`, and the conditional measures **47,797**, so the
margin is **3,23 tokens**.

## 4 · H3, confirmed in effect and corrected in cause

The census (measured, not estimated):

| what | figure |
| --- | ---: |
| `.md` versioned under `docs/` | **950** |
| with Spanish characters | **911** |
| words | **962 167** |
| hours at 2 000 words per hour | **481,1** |

**It went up** from 900 and 943 226 in round 96, and the prompt's own count of what raised it is
**exactly right**: of the **27** `.md` the round added, **12** carry Spanish.

**But the cause the prompt gives for the blind check is not the one the tree shows.** R170's check
already runs **two signals** — accents **and** 24 two-word Spanish turns (`FRASES_DE_ESPANOL`) — since
round 97. What it lacks is **scope**: it opens only the documents the artifact **declares
translated**, which is **2**. The other **948** are never read. **Published as D4** in
[`desacuerdo-p98.md`](desacuerdo-p98.md) §2, and it makes R177 **bigger** than the prompt asked: turns
without scope leave the same 948 blind.

## 5 · The pool, and the one task that reconciles 70 with 71

| what | figure |
| --- | ---: |
| cells in the dump | **7** |
| distinct models, consulted | **3** |
| distinct families, consulted | **2** |
| tasks **some** consulted cell resolves | **70** |
| tasks **neither the tissue nor the router** resolves | **71** |
| tasks resolved by tissue **or** router | **69** |
| discordant (tissue vs router) | **22** — 11 + 11 |
| ceiling of the axis | **22/140 = 15,7 %** |

**70 + 71 = 141 over 140 tasks**, and the task that reconciles them is **`r05`**: a cell that neither
the tissue nor the router chooses resolves it, so it counts as a pool hit and not as a tissue-or-router
hit. **69 + 71 = 140** is the partition. Two concepts were sharing a number (R161), and the phrase
*"71 tasks no cell resolves"* is **false by one**.

## 6 · The seven predictions

Sealed **before measuring** in `examples/predicciones-v98.json` with
`sello = 9a125eae1ba17b5ab81db316c3e4abad2d86c7c10b1a9407030d29f0e1f6155d`, recomputable with the
canonical serialisation the file declares:

```bash
.venv/Scripts/python.exe scripts/predicciones-v98.py --verifica
  . sello de las siete predicciones intacto: 9a125eae…155d
```

**And the seal covers what it says it covers, demonstrated by executing it:**

| variant | `sha256` | verdict |
| --- | --- | --- |
| as sealed | `9a125eae…155d` | **matches** the published one |
| with P1's verdict filled **inside** the sealed file | `a3800693…8e7c` | **breaks it** |

The verdict therefore travels in `examples/predicciones-v98-resultado.json`, which **cites** the seal.

| # | prediction | falsation criterion | generations |
| --- | --- | --- | ---: |
| **P1** | the conditional cost is **47,80 ± 1,5** tok and `Δtok = −0,1995 ± 0,02` | out of band → the fraction that pays is not 22/140 and H1 is withdrawn | 0 |
| **P2** | destroyed hits fall from **3 to ≤ 2** (`preserva_los_aciertos ≥ 0,8182`) | still 3 → no 18 of 22 and route A′ closes `falsado` with its table | 0 |
| **P3** | conversions hold at **≥ 9 of 11** while destroying fewer | `< 8` → preservation is bought with conversion, and the trade is published | 0 |
| **P4** | the conditional costs **≤ +15 %** over the ablation (≤ 343 tok on the 22) | `> +100 %` → it wins by writing more and is not wired (R164) | 0 |
| **P5** | **in the binary**, the whole-bank net is **> 0** and **≥ 18 of 22** | `≤ 0` or `< 18` → reverted and published (R151, R164) | 60 |
| **P6** | capacity closes **< 70,92** and **no `v4.4.0`** is emitted | `≥ 70,92` → there is a minor and R38 is met | 0 |
| **P7** | the language check **fails** with a Spanish document with no accents at all | passes → R177 is not implemented and it is said | 0 |

**P2 and P5 are the product's proof.** P2 is measured on data already on disk; **P5 in the binary**,
and without P5 nothing is wired. **P3 and P4 are the controls**: if preservation is bought by
destroying conversion, or if the round wins by writing more, the round publishes it.

## 7 · The budget, declared and split before measuring (R124, R157)

| phase | what | generations | priority |
| --- | --- | ---: | --- |
| 6 · T58 | the judge's calibration, measured | **140** | 2 (closes the 0,8 bound) |
| 3 · T32 | the conditional activation in the binary | **60** | **1 (the product's proof)** |
| 1–2 | the cost and the preservation | **0** (data on disk, R138) | 1 |
| — | margin for repetitions and network failures | **40** | — |
| **declared total** | | **240** | ceiling 500 |

**Order of sacrifice, declared before measuring (R157.3):** if the budget does not stretch, **phase 6**
is cut and closes `propuesta_con_ADR` with its literal command. **Phase 3 is not cut**: without the
binary there is no adoption (R151) and without adoption the figure does not move.

## 8 · What this baseline does not do

- **It does not start from the prompt's numbers when the tree has others.** The eight disagreements
  are published, and the tree wins in all eight.
- **It does not lower R38, condition A, nor any route's criterion.**
- **It does not seal anything after measuring.** The seal is `9a125eae…` and it will be the same at
  the close; if it is not, the round measured after sealing.

---

*Baseline · round 98 · T1 and T2 · base `v4.3.15` (`2a3e7ef`) · capacity 69,27 · seal `9a125eae…`.*
