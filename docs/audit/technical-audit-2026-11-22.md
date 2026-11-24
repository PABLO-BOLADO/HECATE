# Technical audit of 2026-11-22: alignment, efficiency, frontier technology, Goose

> Asked for by the holder on the night of 2026-11-21, before the second physical node: is the
> program still aimed at [the vision](../vision.md), where does it waste time, what recent
> technology can it take, and which parts can be written in Goose. This document is the audit.
> What was changed because of it, and what was measured afterwards, is in the
> [changelog](../../CHANGELOG.md) and in the
> [report of the tissue](../benchmarks/tissue-through-the-binary.md); this document does not
> repeat figures it did not produce.

**How it was done.** Two readings of the code a request reaches, each with the file and the
line of every statement (one on the path of a request, one against the sixteen points of the
vision), the help of the engine that is installed, the documentation and the compiler of Goose
v2026.4, and the survey of recent work made on 2026-11-21. Nothing in sections 1 to 4 was
measured for this audit: they say what the code does. Section 5 says what was done about it.

---

## 1. Is the program still aimed at the vision?

The path of the tissue is close to the vision in its structure: it recruits by role, niche and
family, holds what a question does not need, and composes only on a disagreement. **The drift is
around that path, not in it.**

| # | point of the vision | verdict | what the code does |
| --- | --- | --- | --- |
| 1 | every hardware its own local AI, fitted to it | partial | `up` picks the largest model that fits half of the free memory; one cell a command unless a cells file is written |
| 2 | the most out of the hardware, with headroom | **drifted** | `up` started every node with `--no-guard`, gave the engine every layer and no count of threads; the guardian only ever paused the tensor worker, never the door |
| 3 | the tissue is the whole, not a model split across machines | partial | every node also had to run the worker of a model split in layers (`--layers` was mandatory); nine of twenty subcommands serve that older design |
| 4 | hybrid node; the tissue does not interrupt the local AI | partial | a cell gives way when its own door was used in the last twenty seconds; cells that share one accelerator did not know of each other |
| 5 | asked as one AI from any node | **drifted** | true for a node started with `up`; a node started with `serve` had the tissue off, and `"model": "hecate"` went to the single-expert router |
| 6 | more hardware, more intelligence, resilience, stability | partial | resilience is coded and tested; more intelligence has not been shown; nothing has run on two machines |
| 7 | no cloud, any network | partial | WiFi, Bluetooth and mobile links carry a question (over a local socket); LoRa existed only on the tensor plane |
| 8 | every cell declares a role | aligned | |
| 9 | a heterogeneous pool, a remote API counts | partial | dense, MoE (as one model), vision, segmentation, concept, remote and NPU have run; action never has |
| 10 | adding a cell cannot make the tissue worse | **not done** | no default mechanism and no test that adds a bad cell; a cell nobody has checked counted as a full independent voice |
| 11 | not a router, nor the best of all | partial | most answers are the answer of one cell, returned whole; something no cell first wrote appears only when a disagreement is reconciled or synthesized |
| 12 | only the experts each question needs | aligned | one cell a family, a proven specialist alone; every cell only when the request carries its answer (the tissue is being examined) |
| 13 | federated adapters | partial | cells of one model exchange adapters by themselves; cells of different models cannot |
| 14 | superior by sum and by interstice | partial | the sum is the recruitment by kind and modality; the interstice is the reconciliation, a fallback |
| 15 | frontier technology | partial | packing between nodes, a draft model for speculative decoding when one is beside the cell's; a tissue answer is not streamed |
| 16 | software first, then hardware | aligned | |

### The drifts, most serious first

- **D1 · Headroom (points 2 and 4).** `up` switched the guardian of the host off, and the
  guardian, even on, acted on a plane the tissue does not use. A cell took every thread and every
  layer. The guardian cannot simply be switched on: it reads the load of the whole host, the
  cell's own engine included, so a cell that works would be told its host is busy and give way
  to itself. Headroom is given another way (section 5).
- **D2 · The tissue was off unless `up` started the node (points 5 and 11).** The vision's own
  section 4 says `"model": "hecate"` asks the tissue.
- **D3 · The split-model plane was mandatory (point 3).** A cell could not be started without
  declaring layers of a pipeline it does not run.
- **D4 · Nothing stood behind point 10.** A new cell of a new family could turn one right voice
  into an unsettled disagreement, or form a wrong majority of two families.
- **D5 · LoRa (point 7)** was a size of datagram of the tensor plane and not a link a question
  can cross.
- **D6 · English.** About half of the help, the logs and the errors of the HTTP layer were in
  Spanish, against the rule of the repository; the changelog of 4.5.0 said the API answered its
  errors in English, and the layer that reads a request did not.
- **D7 · Remnants of the router and of the judge**: `--review`, `--evaluate-quality`,
  `--skill-aggregate`, the telomerase scheduler, `jev`, `swarm_route`. They are off by default.
  Removing them is the holder's decision and is not taken here.
- **D8 · Most of what the tissue answers is one cell's answer (points 11 and 14).** This is not
  a defect to patch: it is the open question of the project, and section 3 lists what recent
  work offers for it. It is what the test of the tissue measures.

### Where the documents said more than the code

- `docs/vision.md` §4: `hecate` asked the tissue only on nodes started with `up` (D2).
- ADR 0274: milestone 6 says `up` leaves headroom and does not say it switched the guardian off;
  milestone 5 says in one cell that nodes exchange adapters and that they do not (they do);
  milestone 1 is "done" beside a local answer 3,9 times slower under the tissue, over the limit
  of three the report set itself; milestone 8 says tokens are streamed, which holds for one
  cell and not for a tissue answer.
- A comment in `tissue.rs` kept the claim that the tissue was ten tasks better than its best
  cell, which later runs did not reproduce; a comment in `up.rs` justified the default mode with
  the one favourable figure.

---

## 2. Where the time goes

The node's own work is not the cost: it adds some 12 ms to a short answer of its engine. **The
time is in generations that are paid and not needed, and in waiting.**

| # | finding | where | what it costs |
| --- | --- | --- | --- |
| 1 | The tissue never told a cell it had stopped waiting for it. It dropped the request; the cell went on generating to the end | `ingress/tissue_path.rs` (`ask_cells_until`), `ingress.rs` (`atender`) | the accelerator busy with answers nobody reads: what makes a node's own answer slow while the tissue works |
| 2 | A cell that answers in a second still left the others ten (the floor of the patience); the rounds after the first had no patience and no early end | `TISSUE_PATIENCE`, `ask_cells` | seconds a question whenever one cell is slow |
| 3 | On a disagreement nothing settled, every cell left was asked at once — the cells held back because they are of a family already heard — and then every proposer wrote again, up to 512 tokens, and all were waited for | `tissue.rs` (`recruit`), reconcile | with thirteen cells, some thirteen proposals and thirteen second answers for one question |
| 4 | Every answer of another cell waited for the quality judge before it counted, one at a time under one lock, though the tissue does not use that score | `ingress/forwarding.rs` (`forward_once`) | tenths of a second a question on the bank |
| 5 | Cells of one machine shared the accelerator without knowing of each other; engines on the processor each took every core | `up.rs`, `turn_for_the_tissue` | the local answer; the pace of every cell on a shared processor |
| 6 | The engine was started with six flags | `up.rs` (`engine_arguments_with_slots`) | see section 3 |
| 7 | The same request was copied, written as JSON and deflated once a cell, loopback included | `forwarding.rs`, `par.rs` | little for text, real for pictures |
| 8 | An answer waited for the tissue's memory to be written to disk | `tissue_path.rs` (`remember`) | milliseconds, on requests that are checked |
| 9 | The bus kept one hypothesis a request for ever and searched all of them under a lock | `cellbus.rs`, `cableado.rs` | grows with the life of a node |
| 10 | Token probabilities were asked for on every generation | `backend/llama_cpp.rs` | larger replies, work in the engine |
| 11 | Learning from the others fetched the whole `/health` of every peer, one after another | `tissue_path.rs` | background, up to three seconds a dead peer |
| 12 | `up` started cells one after another with half-second polls | `up.rs` | start-up only |

Found in order: proposals are asked at once; no lock is held across a wait; a settled
disagreement spends no extra generation; cells of one family are not asked twice in the first
round; the door and the peers keep their connections; the judge and the sidecars are long-lived
processes.

---

## 3. Recent technology the program can take

### In the engine, today, with the build that is installed

The engine `up` starts (llama.cpp server, build of November 2026) has these, and `up` used none:

| what | flag | what it gives | point |
| --- | --- | --- | --- |
| threads a cell may use | `--threads`, `--threads-batch` | cells on one processor stop competing for every core; the person at the machine keeps some | 2, 4 |
| no busy waiting | `--poll 0` | an idle engine does not spin a core; with nine engines on one machine that is nine cores | 2 |
| speculative decoding without a second model | `--spec-type ngram-…` | tokens the answer repeats from its prompt are proposed from a table and checked in one pass | 15 |
| a quantised attention cache | `-ctk q8_0 -ctv q8_0` | about half the memory of the context: a larger model, or more answers at once, in the same memory | 1, 2 |
| reuse of a cached prompt that shifted | `--cache-reuse` | a conversation does not read its history again | 15 |
| sleep when idle | `--sleep-idle-seconds` | an engine nobody asks gives its memory back | 2 |

**Measured before changing anything, and nothing changed.** Two engines on the processor of
this machine (sixteen cores of three kinds), asked at once for 96 tokens, three rounds each:

| flags | tokens a second of each engine, by round |
| --- | --- |
| none (what `up` passes today) | 24,5 / 19,7 · 25,1 / 21,1 · 24,8 / 19,7 |
| `--threads 7` | 26,0 / 27,2 · 15,9 / 14,7 · 17,5 / 16,6 |
| `--threads 4` | 18,1 / 28,2 · 17,5 / 22,5 · 18,7 / 22,0 |
| `--threads 7 --poll 0` | 9,9 / 8,8 · 22,6 / 22,0 · 23,7 / 25,4 |
| `--threads 7 --prio -1` | 10,1 / 8,7 · 16,2 / 14,9 · 20,1 / 19,6 |
| one engine alone, no flags | 14,0 · 21,5 · 36,1 |

The rounds of one configuration differ more than the configurations do: on a processor with
cores of different speeds the system moves the threads about, and one engine alone went from
14 to 36 tokens a second with nothing changed. **No flag shows a gain that can be told from
that noise, so `up` passes what it passed.** The quantised cache, the table-based speculation
and the sleep when idle were not tried: each changes what a cell answers or when it is ready,
and each needs a run of its own with answers checked.

### In the tissue (from the survey of 2026-11-21; each needs its own measurement)

1. **Measure complementarity first**: on each kind of question, how many some cell gets right
   against how many the best cell gets right. It is the ceiling of any rule that chooses.
2. **Synthesis with its control** (Mixture-of-Agents, arXiv 2406.04692; Self-MoA, 2502.00674):
   only a composed answer can pass that ceiling, and the control is the best cell composing its
   own samples at the same cost.
3. **Reconciliation is a debate**, and three papers of 2025 find debate adds little over a vote
   and can turn right cells wrong (2508.17536, 2502.08788, 2509.05396): count the answers that
   went from right to wrong and from wrong to right.
4. **Weighing cells per question without labels** (Smoothie, 2412.04692): the direct route to
   point 10.
5. **A classifier of the kind of question by embeddings** (SetFit, 2209.11055) in place of
   lists of words.
6. **Adapters merged as the change of the weights** (FedEx-LoRA, 2410.09432), not as the
   average of their two factors.
7. **Learning across different models by answers** (FedMKT, 2406.02224; Trans-LoRA, 2405.17258).
8. **Joining the next-token distributions of near-equal cells** (UniTE, 2410.03777): the most
   direct candidate for an interstice.

Left out because the vision leaves them out: routers that choose one model (point 11),
splitting one model across machines (point 3), a verifier in a cloud (point 7), merging the
cells into one model (points 1 and 9).

---

## 4. Goose

**What it is.** A systems language whose compiler writes C (v2026.4). Its own benchmarks put
it within a few percent of safe Rust. A Goose program linked into another is called through
exported functions, **from the one thread that started it**; its data never crosses threads.

**What that means here.** The node answers on many threads and spends its time waiting for
engines. The parts of it that compute — comparing answers, counting voices, classifying a
question by its words — take microseconds a question. Written in Goose they must run on a
thread of their own and be handed their work, and the hand-over costs more than the work. **No
part of the node becomes measurably faster by being written in Goose**, and saying otherwise
would be flattering the request. What Goose can do without getting in the way is hold a
self-contained rule, compiled to C that is kept in the tree, checked against the rule in Rust.

**What was written.** The comparison of the answers of a question — the rule that decides
whether two cells said the same thing, and the grouping of all the answers by it — is
`crates/core/hecate-goose/goose/tissue_kernel.goose`. It reads ASCII and the accented Latin
letters the rule folds, and declines anything else, which the rule in Rust then decides. The
node groups the answers of a question with it in one call. It is built into the binary on 64-bit
Windows, where it was run; on other targets the rule in Rust is used, because the C the Goose
compiler writes for Linux and ARM64 has not been run by this project.

**What was measured.** A test compares the kernel with the rule in Rust on 7 806 generated pairs
of answers and 2 657 groupings: they agree on every one. Timed on this machine, release build:

| | time |
| --- | --- |
| the kernel alone, two answers compared (called from C on its own thread) | 0,13 µs |
| grouping six answers by the rule in Rust | 27 µs |
| grouping six answers through the kernel, its thread included | 49 µs |

The kernel is far faster than the rule as it is written in Rust, which allocates a string for
every word; and reaching it costs more than it saves, because the work has to be handed to its
thread and waited for. **Through the node, Goose makes this step 22 microseconds slower**, on
a question whose generations take seconds. It is on by default because the holder asked for
it, and `HECATE_GOOSE=off` turns it off. The lesson for the next part to be written in Goose:
it pays only for work that is heavy and can be handed over once — a whole pass over many
texts, not a call a request makes many times.

**Written since (2026-11-23).** The holder said that hardly anything was in Goose, and two
outside auditors were asked what belongs in it. Three things were written:

| | what | checked how | what it takes |
| --- | --- | --- | --- |
| in the node | the whole judgement of a round in one call (grouping, voices by family, settled, decided without the rest), the shrugs of a round and the conclusions of a round | 7 068 readings on 4 000 generated rounds against the rules in Rust: none different | 12,2 µs a reading through its thread, 4,6 µs by the rules in Rust; grouping six answers 16,5 µs against 14,3 µs (it was 49 against 27) |
| a program | `goose/read_run.goose`: reads a run of the test and counts it again | the three stored runs: it agrees with the summary each carries | 10 ms the whole process, against 238 ms of the same count in Python |
| a program | `goose/merge_adapters.goose`: averages the adapters of the cells | three generated adapters, 659 462 values: the same as the merge with torch, bit for bit | 21 ms the whole process, against 1 652 ms of Python loading torch for it; inside a process that has torch already, torch takes 12 ms |

The lesson of the first kernel held: inside a request the hand-over to the kernel's thread is
most of what a call costs, and one call a round narrows the difference without closing it.
Where Goose pays is a job that stands alone.

**The holder's rule, the same day: Goose only where it is the faster one.** By it the reader of
runs stays in Goose; the merger is used only where torch is not loaded; and **the kernel inside
the node is off by default on every machine**, since the rules in Rust are faster than reaching
it. It stays in the binary, built for Windows and for 64-bit Linux, and `HECATE_GOOSE=on` turns
it on. Nothing else was found that Goose would make faster: the node waits for engines, the
cells written in Python spend their time inside torch and OpenVINO, and the one slow script of
the gates spends its 34 s in `cargo` and `pytest`.

---

## 5. What was done about it

See the changelog of the release that follows this audit: each drift and each finding above is
either closed there, with its test, or listed as left open with the reason.

---

## 6. Where each finding stands (2026-11-23)

Asked for by the holder, who said that much of this audit had been skipped. Every finding and
drift of sections 1 to 4, and the eight techniques of section 3, with what was done and what
was not. "Open" is work owed; "measured, left" is something tried and not changed, with the
figures in the place named.

### The drifts (section 1)

| | drift | state |
| --- | --- | --- |
| D1 | headroom | **partly.** A cell gives way while other processes take a third of the processor; a named model leaves a gigabyte of the accelerator and four of memory; a model placed on the processor takes no video memory. **Open:** nothing reads who uses the accelerator, and the cell's own engines written in Python count as "somebody else"; threads of an engine are not bounded (measured, left: section 3) |
| D2 | the tissue off under `serve` | done (4.7.0) |
| D3 | the split-model plane mandatory | done: no worker of it starts unless a pipeline is asked for. The nine subcommands of that design are still in the binary: the holder's decision (ADR 0282) |
| D4 | nothing behind point 10 | **partly.** A cell without a record does not count as a voice. The test — one tissue with and without each cell — is written before it is run (report 23.14); **open until it is run** |
| D5 | LoRa | done as a link over a local socket; no radio has carried anything |
| D6 | English | **partly.** The help, the errors of the HTTP layer and some seventy log lines and errors of the node. **Open:** the errors of the other crates, flags such as `--instruccion-sistema`, keys of the JSON (`referencia`, `tareas`), identifiers |
| D7 | remnants of the router and the judge | **open, the holder's decision** (ADR 0282). Two outside auditors say: out of the default binary |
| D8 | most answers are one cell's | **open: the open question of the project.** Nothing built has passed the best cell by more than noise (report 23.11, 23.16) |

### Where the time goes (section 2)

| # | finding | state |
| --- | --- | --- |
| 1 | cells not told to stop | done (4.7.0) |
| 2 | patience | done (4.7.0), and by record (4.9.0) |
| 3 | every cell asked on a disagreement | done (4.7.0) |
| 4 | the judge on the path | done (4.7.0) |
| 5 | cells of one machine do not know of each other | **open.** What exists is between a cell and the rest of the host, not between cells |
| 6 | the engine started with six flags | measured, left (section 3); three flags **never tried** |
| 7 | a request copied and deflated once a cell | **open** |
| 8 | an answer waits for the tissue's memory to be written | left as it is: a few hundred bytes, written off the async threads; waited for so that the file is whole when the answer returns |
| 9 | the bus without a bound | done (4.8.0) |
| 10 | token probabilities on every generation | **open**; the doubt of a lone cell reads them |
| 11 | learning from the others, one peer after another | done: every peer at once |
| 12 | `up` starts cells one after another | left as it is, on purpose: each cell is placed by the memory that is free when it starts, which is what the cells before it left. Started at once they would all count the same memory |

### Recent technology (section 3)

| | technique | state |
| --- | --- | --- |
| 1 | measure complementarity first | done: every run says what some cell had; the reader in Goose says it for each path |
| 2 | synthesis with its control | **open**; a run of its own |
| 3 | count what the second look turns right and wrong | **open**; the stored runs do not keep the first answers of the cells that looked again |
| 4 | weighing voices without labels | replayed on stored answers, **not built**: it does not pass the best cell even with the labels (report 23.16) |
| 5 | a classifier of the kind of question | **open** for the niches; replayed with the kind known for certain, it does not pass the best cell on text (23.16) |
| 6 | adapters merged as the change of the weights | **open** |
| 7 | learning across different models | **open** |
| 8 | joining next-token distributions | **open**; needs the engines to give their distributions step by step |
| | quantised cache, table speculation, sleep when idle | **never tried** |

### Goose (section 4)

| | state |
| --- | --- |
| the comparison of answers | done (4.7.0) |
| a whole round judged in one call, the shrugs and the conclusions of a round | written on 2026-11-23, compared with the rules in Rust on generated rounds |
| built for the board | built for 64-bit Linux, x86 and ARM |
| on by default | **no longer** (2026-11-23): slower than the rules in Rust through its thread, so off unless `HECATE_GOOSE=on` |
| a program that stands alone | `goose/read_run.goose`, the reader of a run; it agrees with the stored runs and is what the runs are read with |
| the merging of adapters | `goose/merge_adapters.goose`: the same values as the merge with torch, bit for bit; the learning cells merge with it when a C compiler is there |
| **not written, on purpose** | the checker of answers of the banks: it is the instrument every figure of the report was read with, it leans on the rules of Unicode of the language it is written in, and a second copy of it could only disagree with the first |

### Not in the audit, found since

- An engine written in Python that stops is not started again (the segmentation cell in the run
  of thirteen cells, the cell of the neural processor on 2026-11-23): watched since.
- A cell placed on the processor took video memory: fixed.
- The development machine stops with hardware errors of its discrete graphics card; six times
  in four days. It is not the program's, and it has cost several runs.
- Nothing has run on two machines.
