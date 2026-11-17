# Round 102 · phase 3 · five rules that bite, and a retired axis that does not come back

**Phase range:** T45–T56 · 12 tickets · estimated 8 h · **0 generations** · base `v4.3.18`
(`a17c120`) · this act · `examples/rojo-reglas-v102.json` · `docs/verify.md`.

**This phase runs before phases 1 and 2 in wall-clock order, and it says why.** T28, T29 and T42 ask
for the red of R201, R200 and R199 to be **demonstrated**, and those rules are written by T45. A check
that does not exist cannot be shown to bite, so the rules come first and the tickets that demonstrate
them follow. The alternative — closing T28, T29 and T42 as `propuesta_con_ADR` blocked on phase 3 —
would leave this round's own checks undemonstrated, which is the defect every negative control in this
repository exists to catch. §2 of phase 1's act publishes the same reordering from its side.

## 1 · The phase in one paragraph

Five rules were written, wired to their own gate step, given a row in `docs/verify.md`, and **each one
was shown to return red** on an artefact that breaks it: **7 of 7 demonstrations, `todas_muerden:
true`**. The gate goes from **176 to 181 steps**, and the four numbers become **181 / 176 / 174 /
169** with the fourth **derived** by `verify.sh:199-204`, never typed. The unique flags go **77 → 82**,
counted from the file. The retired axis stays retired: `entra_en_la_formula` is `false`, its ADR is
cited and not rewritten, and the ceiling it moves is published with its two non-collectable blocks
named by class. **Capacity does not move: 70,44.**

## 2 · The twelve tickets, one per row (R51, R127)

| ticket | estado | artefacto | what it closes |
| --- | --- | --- | --- |
| **T45** | cerrado | `docs/verify.md` | R199 to R203 with their step in the gate: 5 new flags, 176 → 181 |
| **T46** | cerrado | `examples/rojo-reglas-v102.json` | the five reds, one by one: **7 of 7 `EXIT=1`** |
| **T47** | cerrado | `examples/versatilidad-v101.json` | the retired axis with its state in the formula: `false`, weights unchanged |
| **T48** | cerrado | `examples/techos-v102.json` | the ceiling republished: collectable **20,56** |
| **T49** | cerrado | `docs/verify.md` | the five rows and the four numbers in the same commit |
| **T50** | cerrado | `docs/operations/traspaso-p103.md` | round 103, with what the retired axis needs to come back |
| **T51** | cerrado | `examples/techos-v102.json` | `capacidad_solo_tejido` published and **not** collected |
| **T52** | cerrado | `examples/alcance-idioma-v99.json` | the language debt, measured and not touched |
| **T53** | cerrado | `docs/adr/0257-the-versatility-axis-is-retired-by-its-own-control.md` | the ADR cited and not rewritten |
| **T54** | cerrado | `examples/techos-v102.json` | the proof that the zeros are three classes |
| **T55** | cerrado | `scripts/check-rules.py` | rules against flags: the count, not the promise |
| **T56** | cerrado | `docs/adr/0262-five-rules-and-a-retired-axis-that-does-not-come-back.md` | the ADR of this phase |

**12 cerrado · 0 falsado · 0 propuesta_con_ADR.**

## 3 · The five rules, and what each one closes

| rule | the defect, with its figure | what it demands |
| --- | --- | --- |
| **R199** | layer 5 fires on **840 of 840** and sends **no** request to the peer | every firing rule publishes `tasa_de_disparo` **recalculated** from its two integers, and a 100 % needs a contrast |
| **R200** | `UMBRAL_REVISION = 0.7` sits at percentile **94,29** in `smollm2-135m` and **60,00** in `llama-3.2-3b` | every threshold publishes its percentile and a **derived** class; above 90 or below 10 is `mal_calibrado` |
| **R201** | a round can publish `AUC 0,8021` indistinguishable from a number someone chose | every artefact with `auc` publishes interval, positive rate and the threshold **declared before** |
| **R202** | `codebis-101` brings **16 tests** and **8 reproduce defects still open** | the integration act publishes the three figures and **each retained test with its ticket and owner** |
| **R203** | `versatilidad` was retired because its real signal was **−0,3029** | a retired axis comes back only with a **new bank** and a control demonstrated before measuring |

## 4 · The seven reds, demonstrated and not asserted (R198, R110)

`examples/rojo-reglas-v102.json` publishes one row per demonstration, each with the break it applies
and the `EXIT=1` it obtained:

```
ok   R199 sin `tasa_de_disparo`             quitar tasa_de_disparo: EXIT=1
ok   R199 con la tasa mal calculada         declarar 0,123 donde el cociente da 1,0: EXIT=1
ok   R200 con la clase que no cuadra        percentil 95 con clase `calibrado`: EXIT=1
ok   R200 escondiendo la celda mala         borrar `mal_calibradas`: EXIT=1
ok   R201 con un AUC desnudo                anadir un `auc` sin sus tres campos: EXIT=1
ok   R202 sin el campo `tests_retenidos`    EXIT=1
ok   R203 con el eje retirado y cobrado     poner `entra_en_la_formula: true`: EXIT=1
```

**Two of these demonstrations were wrong before the rule was.** The first version changed the
**value** of `tests_retenidos` and left the name published, and the rule correctly passed; the second
removed **one** of the three mentions of the field name in the act and the rule correctly passed
again. Both times the rule was right and the test was blind. That is written down because a
demonstration that reports `FALLA` on a correct rule is the same class of defect it is meant to
prevent, one level up.

## 5 · The gate, from 176 to 181, with the fourth number derived

| number | before | **now** | how it is obtained |
| --- | ---: | ---: | --- |
| `STEP_TOTAL` | 176 | **181** | five `section "` calls added, and `count-tests.sh` aborts if the total disagrees |
| with `SKIP_RUST=1` | 171 | **176** | `181 − 5` |
| with `SKIP_PYTHON=1` | 169 | **174** | `181 − 7` |
| with both | 164 | **169** | `181 − 5 − 7`, **derived** by `verify.sh:199-204` |

**The counter that publishes the census admits indented `section`.** Five of the gate's steps live
inside an `if`, and a counter that demanded the word in column zero reported **176** where the gate
says **181** — the invented figure R110 pursues. `examples/rojo-reglas-v102.json` now counts with
leading whitespace allowed **and** cross-checks against `examples/metrics.json`, aborting if the two
disagree.

**Unique flags: 77 → 82.** Counted from `verify.sh`, not declared: a duplicated flag leaves a rule
unexecuted, and a rule without a flag never runs at all.

## 6 · The retired axis, and why it does not come back

`examples/versatilidad-v101.json` declares `entra_en_la_formula: false`, and **the sum of the weights
does not change**: redistributing the 0,02 would raise the capacity by measuring nothing, which is
the defect R121 exists to catch. The ADR 0257 is **cited and not rewritten** (R123): a dated document
that gets edited stops being evidence.

**What round 103 would need to bring it back** (R203, four fields):

```
criterio            : un banco nuevo cuyo barajado no pueda producir senal por construccion, y un
                      control demostrado ANTES de medir
fecha               : ronda 103
que_pasa_si_falla   : el eje sigue retirado y los 2,00 siguen fuera del techo cobrable; no se
                      reabre con el mismo banco, porque eso es re-medir una falsacion (R14)
coste               : un banco nuevo, no una re-medicion: el instrumento existe y el eje no
```

## 7 · The ceiling, and the three classes of zero

| block | value | class of its zero |
| --- | ---: | --- |
| `cobertura_coste` | **4,00** | **by construction** — its numerator exists in no category |
| `coherencia` | **3,00** | **retired by its control** (ADR 0149) |
| `versatilidad` | **2,00** | **retired by its control** (ADR 0257) |
| `capacidad_solo_tejido` | **3,00** | **measured and zero** — its owner is the 102-BIS |

$$\text{cobrable} = 29{,}56 - 4{,}00 - 3{,}00 - 2{,}00 = \mathbf{20{,}56}$$

**A zero by construction, a zero retired and a measured zero are three different things** (R190), and
`capacidad_solo_tejido` is the third: it has a margin of 3,00, the confidence that would collect it has
**AUC 0,8021**, and it is **not collected this round** because the wire is `crates/` and belongs to the
102-BIS.

## 8 · The language debt, measured and not touched

`examples/alcance-idioma-v99.json`: **1066 of 1066** tracked documents opened, **940 above the
threshold, 0 new in Spanish**. The two denominators are published and **not forced to agree** (R176):
the census counts every tracked `.md`, `docs_count` counts only under `docs/`, and the divergence of
12 is the difference, not an error.

**This round translates nothing.** The 374 hours and six lots belong to round 103.

## 9 · What this phase does not claim

- It does **not** move the capacity. **70,44**, before and after.
- It does **not** rewire the retired axis. Its weight is not redistributed.
- It does **not** rewrite ADR 0257. It cites it.
- It does **not** change `UMBRAL_REVISION`. The rule demands the percentile; the constant is
  `cableado.rs`, which is the 102-BIS's.
- It does **not** translate anything.
- It does **not** claim a rule is *right* because it bites. Biting means the check executes and
  returns red; whether the rule is the correct one is its ADR's question.
