# Round 97 · the baseline, and the seven predictions sealed before measuring

> **T1, T2 and T5 of prompt 97.** Written on **14 November 2026**, over `v4.3.14` (`e243854`), with
> the tree clean and `HEAD == origin/main`.
>
> **R12**: a falsifiable hypothesis, written before coding. **R72**: the blind construction is
> demonstrated, not declared, and the seal is applied **before** measuring. **R73**: the power is
> computed before concluding.
>
> **The seal is recomputable.** One round paid for that lesson: the creativity bank's seal was
> published with `sha256` that nobody could reproduce, so anyone could have written the number by
> hand. The command is in this document and fails loudly.

## 1 · The baseline, thirteen figures

Every row is produced by the command in its third column. If any of them had disagreed with the
prompt, the round would have stopped; the ones that did disagree are in
`docs/operations/desacuerdo-p97.md`.

| what | value | command |
| --- | ---: | --- |
| version | **4.3.14** | `grep '^version' Cargo.toml` |
| previous release | 4.3.13 | `git tag --sort=-v:refname \| head -3` |
| crates of the control plane | **10** | `ls crates/core/` |
| Rust tests | **1420** | `rust_tests` |
| Python tests | **949** | `python_tests` |
| gate steps | **149** | `verify_steps` |
| without Rust / Python / both | **144 / 142 / 137** | derived (`−5`, `−7`, `−5−7`) |
| documents | **923** | `docs_count` |
| ADRs | **212** | `adr_count` |
| last rule | **R171** | `grep -oE 'R1[0-9][0-9]' scripts/check-rules.py \| sort -u -V \| tail -1` |
| last ADR | **0222** → **0223 free** | `ls docs/adr/02*.md` |
| **capacity** | **69.27** | `scripts/compute-capacity.py --json` |
| `delta_sistema` | **−2.38** | `scripts/check-capacity-delta.py --json` |
| backlog | **9 open of 15** | `check-rules.py --solo-backlog` |

```bash
$ .venv/Scripts/python.exe scripts/compute-capacity.py --json
{ "capacidad": 69.27, ... }

$ .venv/Scripts/python.exe scripts/check-capacity-delta.py --json
{"capacidad_vigente": 69.27, "capacidad_con_umbrales_base": 62.36, "linea_base": 64.74,
 "linea_base_de": "v4.1.0 (docs/operations/real-progress.md en 6ca7ba0)",
 "delta_sistema": -2.38, "delta_definicion": 6.91, "minimo": 2.0, "cumple": false}
```

**The system is 2.38 points below its base line.** That is the number that says the product has not
moved, and it is the number this round is trying to move.

## 2 · The three facts, with their command

### H1 · 17 of 22 gives 70.91, not 71.19

```bash
$ .venv/Scripts/python.exe -c "print('17/22 ->', round(69.27+(17/22-0.5)*6,4)); \
    print('18/22 ->', round(69.27+(18/22-0.5)*6,4)); print('falta para 70.92:', round(70.92-69.27,4))"
17/22 -> 70.9064
18/22 -> 71.1791
falta para 70.92: 1.65
```

`traspaso-p96.md` §5 writes *"software projected (the axis at 17 of 22): 71,19"*. **17 of 22 gives
70.9064 and does not cross**: it falls short by **0.0136**. 18 of 22 gives **71.1791**. **The
closing criterion of this round is 18 of 22**, and the error went in the direction nobody notices:
promising a little more about a number that almost arrives.

### H2 · composing destroys hits

```bash
$ .venv/Scripts/python.exe -c "…examples/ablacion-tejido-v96.json…"
seleccion            tejido= 11 router= 11 ventaja= +0 ambas= 47 disc= 22 tokens=2366
consenso_numerico    tejido= 10 router= 10 ventaja= +0 ambas= 48 disc= 20 tokens=2459
consenso_textual     tejido= 11 router= 11 ventaja= +0 ambas= 47 disc= 22 tokens=2381
union_corroborada    tejido=  8 router= 19 ventaja=-11 ambas= 39 disc= 27 tokens=1879
fusion_conclusion    tejido=  7 router= 14 ventaja= -7 ambas= 44 disc= 21 tokens=7442
```

The pool has the right answer in **58 of 140** tasks (47 `ambas` + 11 `solo_tejido`).
**`union_corroborada` resolves 8 where the material it starts from resolves 58.** A composition that
resolves 8 out of 58 is not composing: it is discarding hits it already had.

### H3 · the pool is the real ceiling

```bash
$ .venv/Scripts/python.exe -c "…examples/diagnostico-empate-v96.json…"
{"n": 140, "discordantes": 22, "solo_tejido": 11, "solo_router": 11, "ambas": 47,
 "ninguna": 71, "estado": 0.5}
```

**71 of 140 tasks no cell resolves** (50.7 %). In `creatividad`, 19 of 20. The axis can only move on
**22** tasks, and its absolute ceiling is **3.0000 points**.

## 3 · The seven predictions, sealed before measuring

`examples/predicciones-v97.json` holds them, with
`sello_sha256 = 909256ed259905fd3b904caae2ed6bbdb66eb049a5dd8b3fcd11a203d051d0ab`.

**Canonical serialisation of the seal** (declared so that it can be recomputed, which is the whole
point):

```
json.dumps(predicciones, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
```

**How it is recomputed, and it fails if the file was edited after sealing:**

```bash
$ .venv/Scripts/python.exe scripts/predicciones-v97.py --verifica
  . sello de las siete predicciones intacto: 909256ed…
```

**What the seal covers and what it does not.** It covers the `predicciones` list exactly as written
before measuring. It does **not** cover `medido`, `veredicto` or `donde`: those are filled in after
measuring, and if they entered the seal, measuring would break the seal and the only way out would be
to re-seal after seeing the result — which is precisely what R72 forbids.

| # | prediction | falsation criterion |
| --- | --- | --- |
| **P1** | the axis gives **+1.636** with 17 of 22 and **+1.909** with 18 (0 generations) | out of band → the axis formula or `discordantes` is wrong and H1 is retracted |
| **P2** | a non-destructive composition **preserves ≥ 55 of the 58** pool hits | `< 45` → the mechanism is still destroying and it is published |
| **P3** | that composition **converts ≥ 7** of the router's 11 | `< 3` → preserving is not enough and route A closes **`falsado` with a table** |
| **P4** | its tokens rise **≤ +15 %** | `> +30 %` → it wins by writing more, which is round 95 again |
| **P5** | the pool has **`modelos_distintos` ≥ 2** | `== 1` → the pool is homogeneous, interstice cannot be claimed, **route B requires a model** |
| **P6** | capacity closes **< 70.92** and **`v4.4.0` is not emitted** | `≥ 70.92` → there is a minor and R38 is met |
| **P7** | one translation lote with an **identical multiset of numbers** | if it differs → the lote is reverted and published |

**P2 and P3 are the two questions that decide the product, and they are different:**
*does it stop destroying?* and *does it start converting?* The first is cheap. **The second is the
only one that pays points.** A round that meets P2 and not P3 has to say so.

## 4 · The power, computed before concluding (R73)

**R73 says `P(X ≥ 5)`, not `1 − (1 − p₀)ᴺ`.** So the first thing to do with P3 — *convert ≥ 7 of the
11* — is ask how often a coin converts 7 of 11:

```bash
$ .venv/Scripts/python.exe -c "from math import comb; print(round(sum(comb(11,k) for k in range(7,12))/2**11,4))"
0.2744
```

**27.44 %.** A coin converts 7 of 11 **one time in four**. So `≥ 7` is **not** a significant result and
this round must not report it as one: it is a **criterion of route A**, the bar the mechanism has to
clear to be worth wiring, and it is stated here — before measuring — so that a conversion of 7 is
published as *"it converted 7, which is the bar, and a coin would have done it 27 % of the time"* and
not as a gain.

The axis moves in steps of `6 / 22 = 0.2727` points, so 7 conversions is `+1.909` and crosses 70.92.
**The number crosses; the evidence does not.** Those two facts travel separately in this round, and
keeping them apart is the whole of R73.

What *would* be evidence is a mechanism that converts **10 or 11 of 11** — `P(X ≥ 10) = 0.59 %` — or
the same conversion reproduced on a sealed bank that is not a superset of the one it was tuned on
(R72, R116). Neither is promised here; both are named so that nobody mistakes the bar for proof.

---

*Round 97 · baseline and seal · 14 November 2026 · `v4.3.14` (`e243854`).*
