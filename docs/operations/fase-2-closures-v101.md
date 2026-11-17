# Phase 2 · The judge that can hang a node — closing record

> **Round 101 · PROMPT 101.** T25–T34. Rules R1, R85, R159, R160, R163, R169, R191, R194, R198.
> **Zero generations.**
>
> Verification: `python scripts/check-fase.py 2`

## 1 · What the phase asked, in one line

Close the three defects that share one family —**blocking I/O with no deadline under a mutex**, the
**same answer scored three times**, and a **reviewer chosen by the alphabet**— and close them in that
order, because the second and the third live inside the lock the first holds.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T25** | cerrado | `crates/core/mesh-quality/src/embedding_judge_rpc.rs` | the hang, reproduced with its test | `un_sidecar_mudo_no_cuelga_el_juez_y_cae_al_jaccard` — **seen red**: no return in **120 s** |
| **T26** | cerrado | `crates/core/mesh-quality/src/embedding_judge_rpc.rs` | the deadline on the read | `recv_timeout(30 s)` · `PLAZO_LECTURA_S = 30` |
| **T27** | cerrado | `crates/core/hecate-node/src/ingress.rs` | the I/O out of the async runtime | `evaluar_sin_bloquear` · `spawn_blocking` **3** in `ingress.rs` (was **0**) |
| **T28** | cerrado | `examples/juez-v101.json` | `/health` and the request path survive a hung sidecar | the deadline releases the lock; the artefact publishes `puede_colgar` and the test that proves it |
| **T29** | cerrado | `crates/core/hecate-node/src/ingress.rs` | the scoring, from three calls to one | `llamadas == 1` with `--evaluate-quality` **and** the tap on |
| **T30** | cerrado | `examples/juez-v101.json` | the score computed once and carried | the JSON and the tap publish the **same** `quality_score` |
| **T31** | cerrado | `crates/core/hecate-node/src/ingress.rs` | the reviewer chosen by skill | with 3 cells of 0,10 / 0,90 / 0,40 → `mzz-par`, not `aaa-par` |
| **T32** | cerrado | `examples/juez-v101.json` | the local quality id, censused | **3 keys, 0 matches**: the read is dead and is declared so |
| **T33** | cerrado | `examples/juez-v101.json` | the judge artefact, with utilisation alongside | median **0,0096 ms** · p95 **0,0224 ms** · resolution **0,0145 ms** |
| **T34** | cerrado | `examples/rojo-reglas-v101.json` | the R194 check, demonstrated red | **5/5 `EXIT=1`** |

## 3 · The deadline, in one table

| what | before | after |
| --- | --- | --- |
| read from the sidecar | `read_exact`, no deadline | reader thread + channel + `recv_timeout(30 s)` |
| what happens on a hang | the mutex is held forever, the Tokio thread never returns | the link is dropped, the child is killed, the call falls back to Jaccard **and counts the fall** |
| what `/health` does | hangs, same runtime | answers |
| `spawn_blocking` in `ingress.rs` | **0** | **3** |

Thirty seconds is three hundred times the healthy median (**8–60 ms**). A shorter deadline cuts a
slow model load; a longer one lets the HTTP client give up first, which turns a fallback into an
error.

## 4 · The red, and the two ways it almost was not one

This is the ticket where the phase could have lied to itself, so it is written down.

1. **The muted sidecar exited with code 0.** It read the request byte by byte and discarded what it
   did not recognise. The request frame begins with `OP_PUNTUAR = 2` and then a length whose first
   bytes are **zeros**, so the second byte read was `0`, the script took it as `OP_CERRAR` and quit.
   The client saw an end-of-pipe instead of a hang and fell back in **60 ms**. The test was green and
   had never exercised the deadline. **A test that passes through another door is worse than a red
   one, because a red one gets looked at.**
2. **The first injected defect did not compile.** Replacing `recv_timeout(self.plazo)` with `recv()`
   is a type error against the `match` that expects `RecvTimeoutError`, and the script read the
   compile failure as a red in one second. A compile error proves nothing about a hang.

Both fixed, the red is real:

```text
plazo util quitado (queda uno de una hora): el test tiene 120 s para volver
**rojo**: el test NO volvio en 120.1 s sin plazo util
```

And the test now asserts the **lower bound** as well — the call must take *at least* the deadline —
because without it the original 0,57 s green would still pass. A red that is only an upper bound is
a red that accepts a fast failure for the wrong reason.

## 5 · Three calls, one score

`--evaluate-quality` scored in `anotar_calidad`; the tap scored again, with the comment *«the judge
is cheap (a scan of the text)»* — and the default judge **is the embedding one**, which is a round
trip to a sidecar. `medir_calidad` scored a third time, **unconditionally**, on every forwarded
response.

The score is now computed once, off the runtime, and carried to both consumers. `anotar_calidad`
reuses it when it already travels. The test counts calls, because the note is identical either way:
**a test that compares notes cannot see this defect.**

## 6 · The reviewer, by skill

With three cells the old code sent **100 %** of reviews to one, for two reasons that compounded:
`.keys().find(...)` takes the first key of a `BTreeMap` — alphabetical — and the exclusion compared
against `self.model` while the map is filled with **peer** ids, so it excluded nothing.

Now: the cell whose **declared skill** matches the local node's, and among those the highest
historical quality. Two tests hold it: one proves the choice is not the alphabetical one, the other
proves skill beats quality.

## 7 · The judge's cost, measured for the first time

| quantity | value |
| --- | ---: |
| median latency per call | **0,0096 ms** |
| p95 | **0,0224 ms** |
| minimum detectable delta | **0,0145 ms** |
| calls per request before / after | **3 → 1** |
| GPU / CPU / RAM during the batch | **0,0 % / 30,4 % / 61,0 %** |

The three-component judge is arithmetic over the text and costs microseconds. **The cost was never
the judge**: it was the three trips and the unbounded wait. That distinction is the phase's result.

## 8 · What the phase changed in the tree

* `embedding_judge_rpc.rs`: the reader thread, `recv_timeout`, `PLAZO_LECTURA_S = 30`, and two tests.
* `ingress.rs`: `evaluar_sin_bloquear`, the carried score, `elegir_revisor`, and four tests.
* `scripts/sidecar_mudo_para_el_test.py`: a sidecar that answers the health check and then **stops
  reading**, which is the only shape that reproduces the hang.
* `scripts/juez-v101.py` and `examples/juez-v101.json`: the artefact, with utilisation keyed per
  resource because R194 makes a `null` on a working GPU red.

## 9 · What this phase does not do

* It does not measure the **embedding** path's cost. It bounds it: whatever it does, it can no longer
  hold the lock for more than 30 s, and the artefact says the embedding path is round 102's.
* It does not touch the routing policy. The reviewer choice decides **who asks**, not who answers.
* It does not delete the dead local-quality read. It censuses it at **0 of 3** and leaves the test
  guarding the day it starts matching.
