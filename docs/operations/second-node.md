# Connecting the second node: a laptop and a Jetson

> **Not executed.** Nothing in this document has been run on a board. It is the procedure the
> tree supports on 2026-11-20, written so that the first run is a matter of following it and
> writing down what differs. Every command of the laptop half has been run on the laptop.
>
> It replaces `deploy-radxa-jetson.md` and `jetson-formateado.md` for this pair of machines: those
> were written for another pair, before `hecate-node up` existed, and one of them puts the engine
> and the node on the same port.

## The day, on one page

State of the tree on 2026-11-20 (version 4.4.0 and what followed it). The ARM64 binary was rebuilt
from this tree that day; it has never been run.

| # | where | do | it is right when |
| --- | --- | --- | --- |
| 1 | laptop | plug it in; `hecate-node check --models-dir <dir> --engine <llama-server>` | no line says `FAIL`, and none says `power … on battery` |
| 2 | laptop | open the firewall and start its cell: `hecate-node up …` as in step 3 below. **Before the board is asked anything**: the board's check asks the laptop who it is | it prints `the cell generates tokens_per_second=…`; from another device on the network `curl http://<laptop-ip>:8080/health` answers |
| 3 | laptop → Jetson | copy the ARM64 `hecate-node` and one model file (see "Which model for the board"); build `llama.cpp` on the board (steps 1 and 2 below) | `~/hecate-node --version` answers on the board. **This is the first time the binary runs anywhere**: if it does not, see "If the binary does not start" |
| 4 | Jetson | `~/hecate-node check --models-dir ~/models --engine ~/llama.cpp/build/bin/llama-server --ingress-seed http://<laptop-ip>:8080 --token "$TOKEN"` | every line `ok`; the machine line says `shares the system memory`; the seed line names the laptop's cell |
| 5 | Jetson | `~/hecate-node up …` as in step 3 below, **the first time with `--draft none --engine-slots 1`** | it prints `the cell generates tokens_per_second=…`, above 5 |
| 6 | either | `hecate-node tissue --node http://<ip>:8080 --token "$TOKEN"` | both cells are listed, each with its model |
| 7 | either | `hecate-node ask --node http://<ip>:8080 --token "$TOKEN" "…"` | the line under the answer says which cells proposed |
| 8 | — | stop one cell and ask again (step 5 below) | the other answers |

Three things that are new since this guide was written, and matter on the board:

- **A cell started with `up` reconciles**: when the cells disagree each sees what the others
  concluded and works the question out once more. It costs more generations; `--tissue choose`
  is the cheaper mode.
- **`up` drafts speculatively** when a smaller model of the same series sits beside the cell's
  model. The engine has to know `--spec-draft-model`; **with an older `llama-server`, or if the
  engine does not start, pass `--draft none`.**
- **Start cells with `up`, not `serve`**: `serve` alone keeps an old instruction to the model, in
  Spanish, and cells started that way answered worse (report §21.2).

Added on 2026-11-21, after the ARM64 binary of 4.4.1 was built (**rebuild it before the day**:
`bash scripts/build-aarch64.sh`):

- **What the two machines say to each other crosses the network deflated.** Nothing to set: each
  reads in the other's `/health` that it unpacks. `curl http://<ip>:8080/health` shows, under
  `between_nodes`, how many bodies were packed and the bytes before and after — worth writing
  down on a real network.
- **`hecate-node tissue --catalogue --node http://<ip>:8080`** lists every cell with what was
  measured of it. On the first day every cell will say `never checked`; a question asked with its
  right answer (`"referencia"`) is what fills it.
- **`hecate-node check` names a neural processor** when the machine has one. The Jetson has none
  (its accelerator is the GPU); the laptop's is used by a cell of its own:
  `hecate-node up --cell npu --model <dir of an OpenVINO model>`.
- **`hecate-node up --adapter <file>`** starts a cell with what was learnt (report §24). Not
  needed on the first day.

Added with 4.5.0 and after it (**rebuild the ARM64 binary if the tree has moved since it was
built**: `bash scripts/build-aarch64.sh`):

- **Every cell of the laptop with one command**: `hecate-node up --cells <file>`
  ([cells-file.md](cells-file.md)). The board needs no file: it is one cell, started with `up`
  and the address of any cell of the laptop as `--ingress-seed`.
- **A cell gives way to its own local AI while it is being used** (report §25): a question asked
  of a machine's own model is answered first, and the tissue gets one answer at a time from that
  cell for the next twenty seconds. On one machine the node's own answer was still 3,9 times
  slower under tissue load, with two cells on one accelerator. **With two machines this is the
  figure to take again**: `python scripts/measure-local-under-tissue.py --local
  http://<board>:8080 --model <its model> --tissue http://<laptop>:8080`.
- **Cells that learn** (`hecate-node up --learn <file>`, report §24.7) need Python, PyTorch and
  the full weights of their model on the machine. The board is not expected to train on the first
  day; it can carry an adapter the laptop's cells merged (`up --adapter`), which has not been
  tried on a board.
- **A specialist says what its niche covers** (`--role specialist:<niche> --niche-covers "…"`),
  and `hecate-node tissue --catalogue` shows what was measured of each cell.

Added with 4.7.0 and the audit of 2026-11-22 (**the ARM64 binary has to be the one built from
this tree**: `bash scripts/build-aarch64.sh`):

- **Asked for no model, any node answers as a tissue**, however it was started. `--tissue off`
  is the single-expert path of before.
- **A cell the tissue stops waiting for is told to stop.** With a board several times slower than
  the laptop this is what the day will exercise: the laptop's answer does not wait for the board
  when the board cannot change it, and the board does not go on generating for nobody
  (`/health` → `tissue.released`, `tissue.not_waited_for`).
- **The board is a new cell: it is on probation.** Once the laptop's cells have a record (they
  are taught with tasks that carry their answer), a cell nobody has checked proposes and is
  examined, and does not settle a disagreement by itself until it has a record of its own. Ask
  the tissue some tasks with `"referencia"` after the board joins, so that it earns one.
- **Connections under TLS are kept**, and a peer behind TLS hears the gossip
  (`/health` → `peer_connections`, `gossip`). Worth turning TLS on between the two machines
  once the plain connection works.
- **`--link lora|wifi|bluetooth|mobile`** opens the door of a cell over another kind of link; over
  a radio none of them has been run.
- **The kernel written in Goose is in the ARM64 binary, and off, as on every machine.** The
  rules in Rust are faster than reaching it, so nothing needs it. Its C compiles for the board
  and had never been run on one; if there is a minute on the day, this says whether it works
  there and what it takes, and it is worth keeping what it prints:

  ```sh
  ./hecate-node goose          # built in? do the two agree? what does each take?
  ```

Added with 4.8.1 and 4.9.0:

- **`up` starts again an engine that has exited or has stopped generating** (`--engine-watch
  off` not to). On a board whose engine hangs this is what keeps the cell in the tissue; it has
  not been seen to recover a real stall.
- **A cell gives way to whoever is using its machine**: above 0,30 of the processor taken by
  processes that are not the tissue's, the tissue is given one answer at a time
  (`--yield-to-host <share|off>`, `/health` → `host`). On the laptop, with somebody working on
  it, expect the tissue to slow down: that is the point.
- **The tissue holds on for the cell with the better record.** The board will be slow; once the
  tissue has a record of both machines' cells, an answer from the poorer one does not make it
  stop waiting for the better one (up to three times `--tissue-patience-ms`).
- **A cell starts no worker of the older pipeline**: only the door (`--ingress`) is opened, and
  only that port has to be reachable between the two machines.
- **A named model leaves a gigabyte of the accelerator and four of the system memory free.** On
  a board with 8 GB of shared memory, `--model` with a model that leaves less than four free
  is refused: let `up` choose, or name a smaller one.

Added since 4.9.0:

- **A machine that is stopped and started again is asked again**, within the half minute, by
  the one that stayed (`--tissue-share-ms` is how often each reads the other; do not set it to
  0 between two machines). Before this a node that had failed three times was never asked
  again in a tissue of two. Tried with two nodes on one machine; pulling the board's power on
  the day is the same test on two.
- **A node stopped in the middle of an answer does not take the answer with it**: the other
  answers by itself. Also tried on one machine only.
- **The tissue says what it is doing on a stream**: `hecate-node ask` prints which cells were
  asked and each one as it answers, beside the answer. With a slow board this is where it is
  seen waiting, and for whom.
- **Read a run with one command**: `bash scripts/read-run.sh <run.json>`, and
  `--against <other.json>` for the tissue with the board against the tissue without it, task
  by task. It needs a C compiler and nothing else.
- **A model placed on the processor takes no video memory** (on the laptop; the board shares
  its memory and is started as before).

Added on 2026-11-24, after two outside models were each asked, alone and without being told
what the project thought, what would break on the day. Both put the same thing first: **the
ARM64 binary has never been executed**, and `file` saying "ARM64" does not say it starts.

- **What the binary asks of the board's system is now read when it is built**
  (`scripts/build-aarch64.sh`): its loader is `/lib/ld-linux-aarch64.so.1` and the newest C
  library it needs is glibc 2.30; the build is told 2.31 and fails if the binary asks for
  more. Ubuntu 20.04 (JetPack 5) has 2.31 and Ubuntu 22.04 (JetPack 6) has 2.35: `ldd
  --version` on the board says which. That removes one way of not starting. **It is still not
  a run**: this machine has nothing that executes ARM64.
- **A Jetson is read as a Jetson first.** The node used to ask `nvidia-smi` before it looked
  for `/etc/nv_tegra_release`, and a board whose `nvidia-smi` prints a number would have been
  taken for a card with memory of its own. Now the file decides. And if the board is still read
  wrongly, say it: **`--accelerator shared`** (or `none`, to run on the processor) on `check`
  and on `up`.
- **The table above was in the wrong order**: the board's check asks the laptop who it is, and
  the laptop was started after it. The laptop's cell is now step 2.

Added the same day, after the guide was **rehearsed on one machine** — a "laptop" of two
cells and a "board" that was a second node with its own models folder, one token, a seed, and
the measuring script — which found two things the day would have stopped on:

- **`hecate-node --version` did not exist**, and this guide had it as the first thing to see on
  the board. It does now (4.10.1): `hecate-node 4.10.1 (aarch64-linux)` is what the board has
  to say.
- **The script that asks the tissue a bank carried no token**, so on two machines with a token
  every request would have come back 401. `scripts/measure-coverage.py --token "$TOKEN"`, or
  `HECATE_TOKEN` in the environment.

The rest of the rehearsal went as written: the door refuses without the token (401), the
board's `check` names the laptop's cell, the three cells are listed from either door, a
question asked at the board's door is answered by the tissue, and the bank is asked with the
token. It was one machine and a loopback network.

What has never been seen and the day will show: anything at all running on ARM64; the speed of a
cell on the board; discovery and the token across two real machines; what a second machine adds.

Two things worth writing down on the day, because nothing else can give them: what the laptop's own
cell does while the tissue is using it (its tokens per second asked alone, and asked while the
board's questions arrive), and what the second machine adds or takes away on a few questions with
a known answer (right answers, generations, how often the cells disagreed).

## The board's half, from the laptop

`scripts/board-setup.sh` runs the board's half of this guide from the laptop, over ssh, one
step at a time, and says after each what it found. Every step can be run again.

```bash
ssh-copy-id user@board                          # once: a shell on the board without a password
bash scripts/board-setup.sh user@board look     # what the board is; nothing is changed
bash scripts/board-setup.sh user@board binary   # copies hecate-node and runs it there: the first run on ARM64
bash scripts/board-setup.sh user@board model    # copies the model of "Which model for the board"
bash scripts/board-setup.sh user@board engine   # builds llama.cpp there, in the background (engine-log follows it)

export HECATE_TOKEN='…'                         # the secret of the tissue: sent on ssh's input, never an argument
export HECATE_LAPTOP=http://<laptop-ip>:8080    # the laptop's cell has to be up (step 3 below)
bash scripts/board-setup.sh user@board check    # hecate-node check on the board, the laptop as its seed
bash scripts/board-setup.sh user@board up       # starts the cell and waits until it generates
bash scripts/board-setup.sh user@board status   # · log · stop · forget · alone
```

Everything of HECATE on the board goes in `~/hecate`, or in the folder named by
`HECATE_BOARD_HOME`.

**A board that already keeps a cell of its own.** A board set up to serve by itself runs its
cell as a systemd unit (`scripts/board/hecate-cell.service`: started with the board, started
again if it ends, the options of the board alone in its `cell.env`) in a folder of its own,
for one `/opt/hecate`. For such a board:

```bash
export HECATE_BOARD_HOME=/opt/hecate          # where its unit runs the node
bash scripts/board-setup.sh user@board stop   # stops the unit first, then anything left
bash scripts/board-setup.sh user@board up     # stops the unit, then starts the tissue's cell
bash scripts/board-setup.sh user@board alone  # the board back to its own cell: its unit again
```

`up` and `stop` stop the unit before anything else: a node ended by a signal is started again
by its unit a few seconds later, with the options of the board alone, and the tissue's cell
would find its door taken. That needs `sudo` without a password on the board, for
`systemctl stop` and `start` of that unit and nothing else. An `up` whose cell does not start
starts the unit again: a start that fails leaves the board as it was found.
`scripts/board-day.sh` gives the board back (`alone`) when the day ends, and when it is cut
short. `alone` stops whatever of the tissue's cell is left, starts the unit, and waits until
the board's door answers. `status` reads the node with the board's `python3`: a board need
not have `curl`.

While the tissue's cell runs the board still answers whoever asks it at its own door: it is
the same node, in a tissue. What is stopped is the unit that keeps it out of every tissue,
not the board's AI.

**What has been run against a board** (a Jetson Orin Nano, 2026-12-03, its cell a unit in
`/opt/hecate`): `binary`, `status`, `stop` and `alone`. Run for the first time, `binary`
copied a file the board already had and then called the copy wrong: the digest of a file
named by a Windows path came with a backslash before it; mended, with its test. **Not run
against a board:** `model`, `engine`, `check`, `up`, `forget`, and the day itself; `up`
joins the board to a tissue, which waits for the holder to open that phase.

## What has to be true first

| | |
| --- | --- |
| the two machines are on the same network and can reach each other | `ping` both ways |
| the Jetson runs JetPack and you can open a shell on it | `ssh user@jetson` |
| the laptop's firewall lets the door of the tissue in | step 3 |
| one secret both cells will share | any long random string; below, `$TOKEN` |

## 1 · Build the node for the board (on the laptop)

```bash
bash scripts/build-aarch64.sh
# ✔ el binario es ARM64: <CARGO_TARGET_DIR>/aarch64-unknown-linux-gnu/release/hecate-node
```

It needs `zig` and `cargo-zigbuild` (`cargo install cargo-zigbuild`) and the Rust target
(`rustup target add aarch64-unknown-linux-gnu`). Measured on this laptop: 2 min 08 s, a 7,7 MB
ELF for AArch64. **Whether that binary runs on the board has not been seen.**

## 2 · Prepare the board (on the Jetson)

```bash
# the engine, with the GPU: the commit the laptop's engine was built from, so that both
# machines know the same options (the node passes `--spec-draft-model`, `--parallel`, …)
git clone https://github.com/ggml-org/llama.cpp && cd llama.cpp
git checkout 19cce69
cmake -B build -DGGML_CUDA=ON
cmake --build build --config Release -j 2    # two jobs: a board with 8 GB runs out with more
# a model: start with ONE small GGUF (1 to 2 GB), whatever else is copied later
mkdir -p ~/models   # copy a .gguf here, e.g. with scp from the laptop
```

The build takes a long while on a board; start it first and do the rest meanwhile. If CUDA is
not found, `cmake -B build` (no option) builds an engine for the processor: slow, and enough to
see the two machines as one tissue while the other build is sorted out. That the engine uses
the GPU is seen in its own first lines (`offloaded N/N layers to GPU`; `up` keeps what the
engine writes in `/tmp/hecate-engine-<node-id>.log`, and prints the last of it when the engine
does not come up) and in `tegrastats` (`GR3D_FREQ` above 0 %
while it generates).

### If the binary does not start

| what the board says | what it is | what to do |
| --- | --- | --- |
| `version 'GLIBC_2.xx' not found` | the board's C library is older than the build asked for | `HECATE_GLIBC_MAX=<the board's, from ldd --version> bash scripts/build-aarch64.sh` on the laptop, and copy again |
| `cannot execute binary file: Exec format error` | the board is not 64-bit ARM, or the copy was cut | `uname -m` has to say `aarch64`; compare `sha256sum` on both sides |
| `Illegal instruction` or it stops with no line | not seen, and the worst case | build on the board itself: `git clone` the repository there, install Rust (`rustup`), `bash scripts/build-aarch64.sh --native` — a quarter of an hour or more |
| `Permission denied` | the copy lost its mode | `chmod +x ~/hecate-node` |

Copy the node from the laptop: `scp <…>/release/hecate-node user@jetson:~/hecate-node` and
`chmod +x ~/hecate-node`.

The judge's sidecar (`scripts/embedding_judge_sidecar.py`) is optional. Without it the node scores
with its fallback and says so under `tissue.judge` in `/health`. To have it, copy `scripts/` next
to the binary and install its Python dependencies on the board.

## 2 bis · Ask the board whether it is ready

Before starting anything, with the options `up` will be given:

```bash
~/hecate-node check --models-dir ~/models --engine ~/llama.cpp/build/bin/llama-server     --token "$TOKEN" --ingress-seed http://<laptop-ip>:8080
```

It starts nothing. It says, a line each, what it found: the machine and its accelerator, the
address the board has on the network, whether the engine runs, which model would be served,
where, with how many slots and how much memory, whether the two doors can be opened, and whether
the laptop answers and says who it is. A line marked `FAIL` says what to do about it, and the
command exits with a failure. On this laptop it looks like this:

```text
      machine    Intel(R) Core(TM) Ultra 7 255H, 37.8 GiB of memory free, accelerator: its own memory, 5.7 GiB free
ok    network    this machine is 192.168.1.160 on its network: what its peers will call
ok    engine     …/llama-server.exe: version: 0.7.0-dev (build 1, commit 19cce69)
ok    model      qwen2.5-3b-instruct would be served on the accelerator with 3 slot(s), needing 2.7 GiB (its file states its shape)
ok    door       --ingress 0.0.0.0:8080 can be opened
ok    seed       http://…:8080 is `laptop`, serving text-mock (3 ms)
```

The three things most likely to be wrong the first day each have their line: a seed that does
not answer (the door of the laptop is not on the network, or its firewall), a seed that answers
and does not say who it is (the two tokens differ), and a model that would run on the processor
(it does not fit beside what the board already has in memory).

## 3 · Start the two cells

On the laptop (PowerShell, once, as administrator, to open the door):

```powershell
New-NetFirewallRule -DisplayName "HECATE tissue" -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow
```

The rule is for every profile of the network. If the board still cannot reach the laptop,
Windows has the network as *public* and something else is closing it: `Get-NetConnectionProfile`
says which it is, and `curl http://<laptop-ip>:8080/health` from the board is the test.

The commands below are written for a POSIX shell (on the laptop, Git Bash). The secret is the
same string on both: `TOKEN='…'` in bash, `$TOKEN = '…'` in PowerShell — in single quotes, and
without `$`, `!` or spaces in it, so that neither shell changes it.

```bash
# laptop
hecate-node up --models-dir C:/hecate-engines/models \
    --engine C:/hecate-engines/llama.cpp/build-gpu/bin/Release/llama-server.exe \
    --node-id laptop --token "$TOKEN"

# jetson: it is told the address of ONE cell of the tissue.
# The first time with no draft model and one slot: the least memory, the fewest things to go
# wrong. Take the two options away once the cell has answered.
~/hecate-node up --models-dir ~/models --engine ~/llama.cpp/build/bin/llama-server \
    --node-id jetson --token "$TOKEN" \
    --ingress-seed http://<laptop-ip>:8080 \
    --draft none --engine-slots 1
```

To stop a cell, Ctrl-C in its terminal: the node stops its engine. If the node was killed
instead, `pgrep -a llama-server` on the board shows an engine left behind; the next `up` of
the same cell stops it, or `pkill llama-server`.

A seed is an address. The cell asks whoever is there for its name, its model, its role and what it
reads, and writes down what it says; it asks again, a little later each time, until the other cell
is up, so the order in which the two are started does not matter. The older form
`name=http://…,model,role:…` is still read, and what the cell says of itself replaces it.

A model that has its projector next to it (`mmproj-…gguf`) makes the cell a vision cell: `up`
starts the engine with it and the cell announces that it reads images.

Each `up` prints the machine it found, the model it chose, where it runs it, when the engine
answers and **how fast the cell generates** (`the cell generates tokens_per_second=…`): one short
generation is made before the cell joins. Under 5 tokens a second it says the cell is slow; on a
board that usually means the model fell back to the processor. Give a cell a role with `--role specialist:<niche>`, `--role reserve`, or leave it
multipotential. `--memory-share 0.5` is the default: a cell takes half of the free memory, for
its model and for the context of its engine slots. On a machine that runs one cell and nothing
else, `--memory-share 0.9` lets it take more slots and serve more at once.

## 4 · See the tissue, and ask it

```bash
export HECATE_TOKEN="$TOKEN"
hecate-node tissue --node http://<laptop-ip>:8080     # both models, each with its node
hecate-node ask    --node http://<laptop-ip>:8080 "Calculate 17 plus 25."
hecate-node ask    --node http://<jetson-ip>:8080 "Calculate 17 plus 25."   # the other door
```

The line under the answer says who served it and what the tissue did
(`tissue: unanimous, 2 cells, 2 generations`). `--json` shows the whole report.

## 5 · Lose a cell

Stop the node on the Jetson (Ctrl-C) and ask the laptop again. It has to answer, alone, within
seconds: a peer that does not answer its probe in 2 s is set aside. Start the Jetson again; within
a few seconds `hecate-node tissue` lists it.

## Options worth knowing on the day

| option | what it does |
| --- | --- |
| `--engine-slots <n>` | answers the engine generates at once (4 by default, each with the whole context). On the laptop: one slot 70 requests a minute, four 150, eight 220. A board short of memory may want 1 or 2 |
| `--accelerator-device <name>` | the one device this cell's model lives on, by the name the engine itself lists it under (`check` says the names when the one given is not there); what the machine's cells were given is then counted by device. Not said, the engine places the model on the devices it sees, over several if there are several, and the count is of all together, as before |
| `--engine-cache-mib <n>` | memory of the machine the engine may keep for prompts it has read before (none by default; what is granted is not counted as free when the model is chosen) |
| `--tissue-spread-after <n>` | beyond `n` requests in hand, each new one goes to one cell in turn: the two machines then add their capacity instead of both answering everything |
| `--tissue-doubt <f>` | the answer of a cell asked alone whose engine gives it a low confidence is marked as doubted (0,718 by default; 0 turns it off) |
| `--tissue-doubt-asks <held\|nobody>` | what a doubted answer brings: the cells that were held asked too, when at least two more are left to settle a disagreement (`held`, the default), or nothing more (`nobody`, not yet measured: report §23.88) |
| `--tissue-weak-voices <count\|silent>` | whether a cell checked and established more often wrong than right on a kind of question is a voice when a disagreement on it is settled: it is (`count`, the default), or it proposes and is none where a cell shown able has answered too (`silent`, not yet measured: report §23.91) |
| `--tissue-fact-rivals <any\|checked>` | who takes a question of a niche of taught facts from its specialist: a cell shown better by what was checked of it anywhere (`any`, the default), or only one checked in that niche (`checked`, not yet measured: report §23.91) |
| `up --draft <auto\|none\|file>` | the small model that drafts for the cell's model in speculative decoding: the smallest of the same series found beside it, when it fits (`auto`, the default), none, or a named file. On this machine it gave 10 to 20 % more tokens a second (report §19) |
| `--tissue-classify <cell\|words>` | who says what kind of question it is, when the tissue has specialists: its fastest cell, asked for one word among the niches its specialists declare (`cell`; the generation is counted), or the list of keywords (`words`, the default since report §18.2) |
| `--tissue-activate <needed\|all>` | which cells a question activates: only what it needs (the specialist of its niche, or one cell per model family; the others wait and enter if the cell that answered doubts or the cells disagree), or every cell that qualifies (`needed`, the vision's point 12) |
| `--tissue-doubt-share <f>` | the share of a cell's own answers that count as doubted: its least sure ones (0.3). `0`: only the fixed threshold of `--tissue-doubt` |
| `--tissue-patience-ms <ms>` | the least the tissue waits for a cell that has not answered once another has (10 000). A board that hangs is not waited for a minute |
| `--role reserve` | a cell that is asked only when the others do not agree or one fails. It is the role for the stronger or the dearer cell |
| `--tissue-memory <file>` | where what was learnt of the cells is kept (`up` sets it under `~/.hecate/`) |

The tissue does not wait for a slow cell when the others have already decided the answer: a board
slower than the laptop is asked, is paid for, and does not set the pace. The reply says how many
cells were not waited for (`not_waited_for`).

To put the two machines under load and see what they serve together:

```bash
python scripts/measure-load.py --node http://<laptop-ip>:8080 --clients 8 --requests 64 --work --token "$TOKEN"
```

## Which model for the board

**One of a family the laptop does not have**: `Phi-3.5-mini-instruct-Q4_K_M.gguf` (2,2 GiB,
from `bartowski/Phi-3.5-mini-instruct-GGUF`). The laptop's two general cells are a Llama and a
Qwen; two cells of one family make the same mistakes and count as one voice, so a second Qwen
on the board would be asked only when the first is busy. The same Phi is on the laptop's NPU,
where it is too slow to be waited for (report §23.17); on the board's GPU it is the third
voice. If the board cannot hold it beside its system, `granite-3.0-3b-a800m-instruct` (1,9 GiB)
is the next choice. Copy the one file to `~/models` and nothing else, so that `up` has one
model to choose.

## The measurement of the day

Written before the day, with what is predicted: report §23.18. In short — the same bank,
never asked, put to the laptop's tissue without the board and with it:

```bash
# on both machines, before each arrangement: stop the cells, forget what was learnt, start them
rm -f ~/.hecate/*-competence.json

# on the laptop, once every cell is listed by `hecate-node tissue`
export HECATE_TOKEN="$TOKEN"
python scripts/measure-coverage.py --node http://<laptop-ip>:8080 --tissue-only \
    --cells <the models of every cell, by commas, as `hecate-node tissue` lists them> \
    --bank examples/bank-verifiable-test-14.json --only reasoning,code \
    --teach examples/bank-verifiable.json --out with-board.json

# the same with the board's cell stopped  ->  without-board.json ; then, task by task:
bash scripts/read-run.sh without-board.json --against with-board.json
```

An arrangement takes about an hour. **Rehearse first** with `--per-family 5 --bank
examples/bank-verifiable-test-12.json` (a bank that has been looked at): a quarter of an hour
that shows the commands work before the bank that counts is spent.

**All of it with one command**, from the laptop, once `scripts/board-setup.sh … up` has
worked by hand: `scripts/board-day.sh` stops both machines, forgets what was learnt, starts
the laptop's cells and the board's (or leaves the board stopped), teaches, asks, and goes on
to the next arrangement; one whose result is there is skipped, so the day can be cut and taken
up again.

```bash
export HECATE_TOKEN='…' HECATE_LAPTOP=http://<laptop-ip>:8080
export HECATE_DAY_CELLS=<the laptop's cells file> HECATE_DAY_MODELS=<its models folder>        HECATE_DAY_ENGINE=<its llama-server> HECATE_DAY_PYTHON=<the Python of the engines>
bash scripts/board-day.sh user@board rehearse   # a quarter of an hour, a bank already seen: no result
bash scripts/board-day.sh user@board run        # the four arrangements of §23.18: four to five hours
bash scripts/board-day.sh user@board read       # pair by pair, and the tasks answered with one voice
```

It stops every `hecate-node` and `llama-server` on the laptop before each arrangement. **Not
run with a board**: `rehearse` is how the day finds out early whether it works.

## What to write down the first time

- `uname -a` of the board, and the lines `the machine this cell runs on` and `the cell generates`
  that `up` printed there.
- Whether `up` saw the GPU. A Jetson is recognised by `/etc/nv_tegra_release` and its GPU is
  treated as sharing the system memory; if the file is not there the engine is started on the
  processor. **This has not been seen on a board.**
- The output of `hecate-node tissue` and of one `ask --json` through each door.
- The time the laptop took to answer after the Jetson was stopped.

## Known limits of this first connection

- **The token travels in clear on the network** unless both cells are given certificates
  (`--tls-cert`, `--tls-key`, `--peer-ca`). On a home network that is the usual trade.
- **Discovery without a seed has been seen on one machine, not across two.** Two nodes started
  with no seed, each with its ingress on `0.0.0.0`, listed each other within seconds and one
  answered a request for the model of the other (2026-11-19). A node whose ingress is on
  `127.0.0.1` hears the others and is not announced: nobody could reach it. An address given as
  a seed is kept whatever is heard afterwards. Whether the announcement crosses a real network
  between a laptop and a board is the first thing to look at; the seed above does not depend on
  it.
- **A node that is killed leaves its engine running**; the next `up` of the same cell stops it.
- **What a cell learnt of the others is kept between runs**, in
  `~/.hecate/<node-id>-competence.json`, by node and model: a cell that comes back with another
  model starts unmeasured.
- **Measuring the tissue across the two machines** is done with nodes that are already running:
  start, on the laptop, a second node on the same engine with `--tissue off` and another port
  (`hecate-node serve … --backend llama_cpp --backend-endpoint http://127.0.0.1:<engine port>`),
  and then

  ```bash
  python scripts/measure-tissue.py --bank examples/bank-verifiable-test-2.json --arms steps       --token "$TOKEN" --out two-machines.json       --use-nodes off=http://<laptop-ip>:8081,synthesize=http://<laptop-ip>:8080       --cell-names <model of the laptop>,<model of the jetson>
  ```

  The script asks every cell alone and the tissue, and reports the same table as on one machine.
  It has been run against nodes on one machine; not across two.
