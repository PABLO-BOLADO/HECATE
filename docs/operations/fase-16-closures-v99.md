# Phase 16 · R184 to R188, each red before green — closing record

> **Round 99 · the silicon half.** T135–T142. Rules R184–R188.
> **Zero generations**: these are checks over artefacts that already exist.
>
> Verification: `python scripts/check-fase.py 16` · `python scripts/rojo-reglas-v99-silicio.py`

## 1 · What the phase asked, in one line

Five rules that close five defects the previous round found and did not govern, **each one made to
fail on purpose before being trusted**.

## 2 · The defect this phase found in itself

Two of the five checks were **green with no artefact to read**:

```text
$ python scripts/check-rules.py --solo-corridas-de-la-puerta
  . regla 186: hueco declarado -> la puerta no publica sus corridas
    falta: examples/corridas-puerta-v99.json
```

That is `_rama_ausente`, and it is a **legitimate design** — a gap declared with the literal command
that fills it is better than a silent pass. But T137 and T138 were marked `cerrado` claiming
*"R186 written and in the gate"*, and **the artefact that the check reads did not exist**. The rule was
in the gate and it was not governing anything.

**A control that exists and does not govern is not a control** — the round-87 post-mortem, again.
Both artefacts were written with measured data in this phase:

| artefact | what it now contains | where the numbers come from |
| --- | --- | --- |
| `examples/corridas-puerta-v99.json` | 4 runs declared, `corridas_de_la_puerta`, the good one named | the pre-push logs of `8498536` and `971d249`, read to the last numbered line |
| `examples/trama-v99.json` | frame **278 B**, header **19 B**, payload **259 B**, saving **3 B** | a real `ForwardRequest` built with the project's own `hecate_pb2` stubs |

## 3 · R188, the spine of the round

R188 already existed **in Rust** — `backend_selector.rs` calls `npu_source.is_trustworthy()` — but
there was **no check**. It is now written with four clauses and it governs:

1. the artefact declares the rule, where it lives and the line that enforces it;
2. **nobody may publish `enruta_un_campo_declarado: true`** — checked at the block and at the root,
   because the first version of this check only looked at the block and the injected defect went
   through;
3. the cited line **must** be `is_trustworthy()`, and it must exist in `backend_selector.rs`;
4. the NPU is `Declared` **and** `medido: false`: a declared field cannot present itself as measured.

## 4 · Red before green, with the file restored byte for byte

```text
$ python scripts/rojo-reglas-v99-silicio.py
  R184   backend-declarado            MUERDE
  R185   veredicto-con-instrumento    MUERDE
  R186   corridas-de-la-puerta        MUERDE
  R187   bytes-de-la-trama            MUERDE
  R188   declarado-no-enruta          MUERDE
```

Each one goes **verde → rojo → verde**, and between the red and the second green the file is
restored and its `sha256` compared against the saved one. **The sha check is the part that makes this
not theatre**: a test that breaks a file and does not prove it put it back is a test that can corrupt
the tree and still report success.

**R188's first attempt did not bite** — the injected defect was a field the check did not read. The
fix was to **implement the clause the docstring already promised**, not to weaken the test. That
direction is the only one allowed.

## 5 · What `verify.md` and the gate did not need

`docs/verify.md` already had its rows for the four rules that existed, and the gate was already at
**165 steps**. R188 adds a **flag**, not a step: `verify.sh` invokes `check-rules.py` once and that
script runs every rule. The four gate numbers are therefore still **165 / 160 / 158 / 153**, and
`count-tests.sh` still derives the fourth instead of having it written by hand.

## 6 · What this phase does not claim

- **It does not claim `_rama_ausente` is wrong.** It is the right shape for a gap with a command. What
  was wrong was declaring a ticket `cerrado` on top of it.
- **It does not claim the five rules cover every defect of the round.** They cover the five the round
  named. R189 does not exist and is not invented here.
- **It does not claim capacity moved.** Capacity is **70,44** at the opening and at the closing.

## 7 · The eight tickets

| ticket | estado | artefacto | what it settled, with its figure |
| --- | --- | --- | --- |
| **T135** | cerrado | scripts/check-rules.py | R184 in the gate: a speed artefact without `backend` is red |
| **T136** | cerrado | scripts/check-rules.py | R185 in the gate: a verdict naming "the binary" with `generaciones: 0` is red |
| **T137** | cerrado | examples/corridas-puerta-v99.json | R186 now **reads an artefact that exists**: **4 runs**, the good one `fase-15-push-971d249`, **165 steps each** |
| **T138** | cerrado | examples/trama-v99.json | R187 measured against the whole frame: **3 of 278 bytes = 1,0791 %**, not 15,79 % of the header |
| **T139** | cerrado | scripts/check-rules.py | R188 with its four clauses, the `is_trustworthy()` guard verified in the source |
| **T140** | cerrado | examples/rojo-reglas-v99-silicio.json | **5 of 5 bite**, each one restored with its `sha256` compared |
| **T141** | cerrado | scripts/verify.sh | the gate stays at **165** steps: R188 is a flag, not a step (see §5) |
| **T142** | cerrado | docs/verify.md | the four numbers travel together and the fourth is derived |

**T141 closes with a different figure than the prompt predicted (165, not 166) and says why.** The
prompt counted R188 as a new step; it is a new flag inside an existing step. The gate is not padded to
match a prediction.
