# The proposal to the 102-BIS, with its four fields (T43, T44, R150, R174)

**Two changes, both inside `crates/`, and therefore both proposed and not applied.** Round 102's own
§11.8 and §11.9 reserve `crates/`, `proto/` and `tests/` to the parallel round, so this document is the
hand-over and nothing else.

## The two proposals

### P-1 · Move the review after the score

```
criterio          : la tasa de disparo baja de 1,000 a 0,756 y el desperdicio de 0,5345 a 0,0798
fecha             : ronda 102-BIS
que_pasa_si_falla : la tasa sigue en 1,000 y R200 sigue publicando `mal_calibrado` para
                    `smollm2-135m`; la curva ya esta publicada y se puede leer sin re-medir nada
coste             : un ticket en `crates/core/hecate-node/src/ingress.rs`
dueño             : 102-BIS
```

**Why**: `revisar_capa5` runs **before** `puntuar_con_juez`, so the confidence it compares is
`CONFIANZA_DESCONOCIDA = 0,5` against `UMBRAL_REVISION = 0,7` — a constant against a threshold, true
for every answer. That is why the measured rate is **exactly** 1,000 and not "very high".

**Measured effect**: **−67 reviews**, from 840 to 773 in the brief's column and to **635** with the live
judge. Static files involved: `ingress.rs` (the call order) and nothing else.

### P-2 · Make the threshold a percentile of the note

```
criterio          : la tasa con la confianza de log-probabilidad es 0,4655 y el punto de giro de la
                    curva queda publicado con su percentil
fecha             : ronda 102-BIS
que_pasa_si_falla : un absoluto de 0,7 sigue disparando en el 100 % de la celda mas pequena; la curva
                    esta publicada y el cambio se puede dimensionar sin volver a medir
coste             : un ticket en `crates/core/hecate-node/src/cableado.rs`
dueño             : 102-BIS
```

**Why**: the same absolute number is applied to six distributions that are not the same. Measured
percentiles of `0,7`: **94,29** in `smollm2-135m`, **60,00** in `llama-3.2-3b`, **75,60** over the set.
An absolute can only be right for one of them.

**Measured effect**: **−449 reviews**, from 840 to **391**, which is the whole waste of 53,45 %.

## The verdict, on the threshold and not on the layer (R75, R169)

**`efecto_real`.** The mechanism, named: **the threshold was compared against a constant that is not a
note.** It is neither `fragil` nor `artefacto`:

- Not `fragil`, because the difference is **449 of 840 reviews**, far above the resolution of a count
  whose minimum detectable difference is **one response**.
- Not `artefacto`, because the signal survives the control: the ordering by log-probability separates
  resolved from unresolved answers with **AUC 0,8021 [0,7683, 0,8361]**, and the length
  **anti-predicts** at 0,3822, so what is being read is not text size in disguise.

**The layer's problem is not its order.** Moving the call after the score fixes **8 %** (0,0798) and
using the confidence fixes **53 %** (0,5345). A round that fixed the order and stopped would have
published a small true number as if it were the answer, which is the defect the round-94 closure
already paid for.

## What the 102-BIS must not do

- **Do not merge `codebis-101` to see what happens.** Eight of its sixteen tests fail by design and
  `verify.sh:605` runs `cargo test --workspace --locked`, so step 11 goes red. Each one has a ticket
  (`BIS-01` to `BIS-08`) and a fix that belongs in the same round as the test.
- **Do not change `UMBRAL_REVISION` without publishing the percentile.** R200 asks for it, and the
  per-cell table exists so that the change can be dimensioned before it is made.
- **Do not use the retired judge's 0,920.** It is `all-MiniLM-L6-v2`, retired under R84/R96, and it is
  harsher than the live one by **138 reviews**.

## Where the measurements are

| what | artefact |
| --- | --- |
| the five figures and the two curves | `examples/umbral-v102.json` |
| the cost on the wire and the one not measured | `examples/umbral-v102.json` → `coste` |
| the per-cell percentile table | `examples/umbral-v102.json` → `percentil_del_umbral.por_celda` |
| the confidence's signal | `examples/logprob-v101.json` (AUC 0,8021) |
| the act that publishes this | `docs/operations/fase-2-closures-v102.md` |
