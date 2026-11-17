---
id: 0258
title: A hung judge sidecar was holding a Tokio thread, and the deadline is what releases it
status: accepted
date: 2026-11-18
round: 101
rules: [R1, R159, R160, R163, R191, R194, R198]
supersedes: null
superseded_by: null
---

# 0258 · A hung judge sidecar was holding a Tokio thread, and the deadline is what releases it

## The mechanism, in the title (R169)

**A blocking read with no deadline, under a `std::sync::Mutex`, on the async request path.** A judge
sidecar that accepts the connection and does not answer keeps the mutex, so the thread that called
the judge never returns — and `/health` does not answer either, because it runs on the same runtime.
The fix is a deadline on the read, the I/O moved off the async worker, and the score computed once
instead of three times.

## The three defects, in the order they had to be closed

The order is not a preference. Defects 2 and 3 live **inside** the lock that defect 1 holds, so
fixing the triple scoring first would have left the hang in place and hidden the improvement behind
it.

| # | defect | before | after |
| ---: | --- | --- | --- |
| 1 | blocking I/O, no deadline, under a mutex | `read_exact` on the pipe; `spawn_blocking` **0** times in `ingress.rs` | a reader thread plus `recv_timeout(30 s)`; `spawn_blocking` **3** times |
| 2 | the same answer scored up to **3** times per request | `anotar_calidad`, `tapar` and `medir_calidad` each called the judge | the score is computed once, carried to both consumers, and reused when it already travels |
| 3 | the reviewer is the first key alphabetically | `.keys().find( | c | c != self.model)`, and the map holds **peer** ids, so nothing was excluded | chosen by declared skill and, on a tie, by historical quality |
| 4 | the local quality id is looked up in a map of peer ids | `calidades().get(&self.model)`, which never matches | declared dead, and the `CONFIANZA_DESCONOCIDA` fallback kept |

## The deadline, and why it is a thread and not a socket option

`std` does not expose read timeouts on Windows pipes. The shape that works everywhere:

```text
sidecar stdout ──▶ reader thread ──▶ channel ──▶ recv_timeout(plazo)
                       │                              │
                       └── reads frames forever       └── on timeout: drop the link,
                                                          which kills the child and
                                                          unblocks the reader
```

The reader thread knows nothing about deadlines: it reads frames and deposits them. The deadline
belongs to whoever waits, because that is the only party that can decide what to do when it expires.
Dropping the link kills the child, which closes the pipe, which wakes the reader with an
`UnexpectedEof` — so nothing leaks.

**The value is 30 s, and it is three hundred times the median.** A healthy sidecar takes 8–60 ms per
pair on this machine. A shorter deadline would cut a slow model load; a longer one would let the
client give up first, which produces an error instead of a fallback.

## The red, and the two ways it almost was not a red

R198 requires the test be **seen to fail**. The first two attempts did not:

1. **The muted sidecar exited with code 0.** It read the request byte by byte and discarded what it
   did not recognise; the request frame starts with `OP_PUNTUAR = 2` and then a length whose first
   bytes are **zeros**, so the second byte read was `0`, the script took it as `OP_CERRAR` and quit.
   The client got an end-of-pipe instead of a hang, fell back to Jaccard in 60 ms, and the test
   passed through a door it was not aiming at. A test that passes through another door is worse
   than a red test, because a red one gets looked at. The script now stops reading after the health
   check and stays alive and mute.
2. **The first injected defect did not compile.** Replacing `recv_timeout(self.plazo)` with
   `recv()` produced a type error, which the script read as a red in one second. A compile error
   proves nothing about the hang. The injected defect is now a one-hour deadline — for a test,
   no deadline at all.

With both fixed, the red is the real thing:

```text
plazo util quitado (queda uno de una hora): el test tiene 120 s para volver
**rojo**: el test NO volvio en 120.1 s sin plazo util
```

And the test also asserts **the lower bound** — the call must take *at least* the deadline. Without
that assertion the original 0,57 s green would have passed, and it was passing for the wrong reason.

## The scoring, from three calls to one

`--evaluate-quality` scored in `anotar_calidad`; the tap scored again in `tapar`, with the comment
*«the judge is cheap (a scan of the text)»* — and the default judge **is the embedding one**, which
is a round trip to a sidecar, not a scan. `medir_calidad` scored a third time, unconditionally, on
every forwarded response.

The three calls now are one: the score is computed once off the runtime, passed to `medir_calidad`
and to `tapar`, and `anotar_calidad` **reuses** it when it already travels in the JSON. The test that
proves it counts calls, because the score is identical either way and only the count distinguishes
the defect.

## The reviewer, by skill and not by alphabet

With three cells the old code sent **100 %** of the reviews to one, for two independent reasons that
compounded: `.keys().find(...)` is the first key of a `BTreeMap`, which is alphabetical, and the
comparison was against `self.model` while the map is filled with **peer** ids, so the exclusion did
nothing. A reviewer that is always the same is not a review — it is a second vote from the same
cell, or a bottleneck.

The choice is now: prefer the cell whose **declared skill** matches the local node's, and among
those, the highest historical quality. Alphabetical order decides nothing.

## The local quality id, declared dead

`calidades().get(&self.model)` reads a map keyed by peer id. Over the three registered peers the
census is **3 keys, 0 matches**. The read is dead, the fallback to `CONFIANZA_DESCONOCIDA` is what
has been working, and the artefact says so. It is not deleted: if a peer ever registers under the
model's own id, the test fails and says the fallback is now redundant.

## What this ADR does not say

* It does not claim the judge is fast. It claims the judge is **measured**: median **0,0096 ms**,
  p95 **0,0224 ms**, minimum detectable delta **0,0145 ms** on this machine, over the 20 tasks of
  the maths bank. The embedding path is not measured here and the artefact says so.
* It does not touch the embedding sidecar's own cost. It bounds it: whatever it does, it can no
  longer hold the lock for more than 30 s.
* It does not change the routing policy. The reviewer choice is a choice of **who asks**, not of who
  answers.
