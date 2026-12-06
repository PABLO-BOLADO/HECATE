# Historial de cambios

Todos los cambios relevantes de este proyecto se documentan aquí.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el
versionado sigue [SemVer](https://semver.org/lang/es/). La versión se declara **una sola
vez**, en `[workspace.package] version` de `Cargo.toml`; `pyproject.toml` la lee de ahí y
`scripts/check_versions.py` comprueba que este fichero y `CITATION.cff` no se queden atrás.

## [Unreleased]

### Changed

- **A question that is a taught one, whole, goes first to the cell that was taught it,
  and its answer stands.** A node asked a question that is, character for character
  (spaces at the ends and runs of spaces aside, capitals kept), one of the questions a
  cell of the tissue was taught with, asks that cell alone and returns what it says: no
  other cell is asked first, none is asked to doubt it. The node knows its own cell's
  questions; of another node's it asks whether (`held_whole` in the request, answered
  with no generation), and only nodes that publish that they answer
  (`says_whole` in `/tissue`) are asked. A node of an earlier version publishes nothing
  and is not asked: with it the question is served as before; a node that left is not
  asked until it says so again, and the word alone, with no question, is not passed on.
  What is asked of another node is the question and nothing else of the request. Counted
  in the ledger (`taught_whole`; `taught_whole_asked`, the times another node was asked
  whether) and named in the answer (`tissue.taught_whole.holder`). White space of any
  kind is set aside (two of three). Broken by hand fifteen ways, each caught, two of
  them only after a test was added. Decided by
  three apart (report 23.145): in the exam of bank 59 no node was told any taught
  question and the learnt fact with a sum was 0 of 36; of the lost learnt tasks read in
  stored pairs, most were a near cell asked first where the taught one was not asked.
  **Not measured yet**, and not in the exam of bank 60, which is asked with the release
  as it is (two of three, report 23.147): a pair of its own after that exam measures
  it, with the bound written before it under which the change goes back (more than 5
  tasks outside the learnt kinds, in either asking, where it acted and the answer was
  wrong).
- **`hecate-node up` tells its node the questions its adapter was taught with, by
  itself.** Started with an adapter that has `<adapter>.taught.json` beside it, or with
  `--learn <file of facts>`, `up` passes `--taught-questions` to the node; told
  `--taught-questions` by the operator it changes nothing, and `--taught-questions none`
  is none; a file to learn from that is no list of questions tells it none, and not
  those beside an adapter. The questions are only those of the node's own machine: the
  file is written beside an adapter by the training on that machine and a merge carries
  none.

### Added

- **`scripts/federated-adapters.py taught`, and the questions left beside an adapter.**
  The training of a cell leaves the questions it was taught with (never the answers) as
  `taught.json` beside its adapter; the adapter written for the engine carries them as
  `<adapter>.taught.json`; `taught --own <files of facts> --out <adapter>` writes that
  file for an adapter from the files this machine holds. The merge is given no
  questions, writes none and removes any left in its directory; the procedure `all`,
  one machine playing every cell, leaves none beside the merged adapter either (two of
  three, report 23.147) and says how its operator writes them for that machine.
- **`scripts/judge-asked-thrice.py`: the judge of an exam asked three times.** Three
  teachings from nothing, each asked the whole bank once with its router; the three
  gates are read on the three askings together by `judge-three-gates.py` as it stands
  (every task three times, named by its asking; none of its constants given a value),
  and in no asking, in no kind, may the tissue be under the best cell of that asking by
  more than three tasks. A cell's failed request is settled in its own asking before
  the three are joined, and a count the judge rounds up is asked of the three as the
  sum of what each asking needs. Void: an asking void by the judge, askings not of one
  bank, seed and set of tasks, one run handed in twice. Decided by three apart before
  any of it was asked (report 23.147, 23.148); audited blind twice, two readings of my
  draft dropped by two of three; held by a self-test and by twenty-six ways of breaking
  it in `tests/python/test_judge_asked_thrice.py`. **It has judged nothing yet.**

## [4.22.0] - 2026-12-05

Release decision: [ADR 0298](docs/adr/0298-release-decision-v104-a-minor-for-mends-of-the-serving-path-and-options-that-are-off-released-with-its-exam-failed.md).

### Added

- **`--tissue-record-deviations`, `--tissue-record-least`, `--tissue-record-level`: how a
  record of checked answers is read can be told to a node.** How many deviations under
  its share of right answers a record shows a cell to be (1; 0 to 3), the fewest
  checked answers that make a record (10; 1 to 1000), and which of two cells their
  records show the same goes first, the one of this network or the one beyond it
  (`near`; `far`). They were figures in the source; the variants a failed comparison
  was written to get (report 23.96, 23.137, 23.138) have to be something a node can be
  started with. Read once at start for the whole process, published in `/health`
  (`record_reading`), refused at start when out of range. **Told nothing, a record is
  read exactly as it was**, held by tests to the last bit. Experimental: nothing was
  measured with any other value (report 23.140). Broken by hand twenty-two ways, each
  caught.
- **`--taught-match name`: the taught question a question needs, found by its name.** On a
  node started with `--taught-questions`, the taught question is found when its names are
  in the question (the words written with a capital where no sentence begins, and those
  that carry a figure), and no longer only when every word of it is: a fact asked in
  other words is handed on. Two facts of one thing: the one that shares most of its
  other words; as many of each, or names of two things, nothing. Unless told the rule on
  all the words stays. On 48 cases two outside models wrote against it without seeing
  it, with a bar written before they were asked for (12 of 16 found, never another
  taught question taken): 14 of 16 found and none taken for another, where the rule on
  all the words finds 5; and it hands on in 17 of the 32 cases where nothing should be,
  against 12. Experimental; no cell was asked with it (report 23.136). Decided by three
  apart, two of three.
- **Bank 58** (240 tasks, none in any bank before it by the builder's own check) for the
  comparison report 23.96 said would be asked on another bank. Not read, not asked.
- **`HECATE_HANDLER_LAM_PRECISION=half`: the action model may be loaded in half precision.**
  The action model of the data plane (seven thousand million weights) was loaded in the
  precision its library takes on its own, four bytes a weight: some thirty GiB, which no
  card of this machine holds and its memory does not either, so the cell could be
  declared and never asked. With `half` it is loaded in two bytes a weight, in the format
  the model was published in, and what it reads is sent to it in the same numbers;
  `full` names the four. Unset, nothing changes: the library is handed no precision at
  all. A word that is not one of the two is said as the reason the model is not there,
  and nothing is loaded. No card and no maker is named: where the model goes is still
  what `HECATE_HANDLER_DEVICE` or the machine says. Tested with stand-ins for the
  libraries (what is loaded and what is read, in each case) and broken by hand five ways,
  each caught.
- **`HECATE_HANDLER_LAM_PRECISION=eight` and `four`: the action model in bits a weight, on
  an accelerator.** Loaded in half precision the real model answers, and does not stay on
  a card of 16 GiB: its 14 GiB leave less than the gigabyte the node keeps free on every
  card, so the handler puts it back on the processor, where it takes the machine's memory
  (report 23.126). With `eight` or `four` it is loaded in that many bits a weight by the
  library its publisher names (`bitsandbytes`), on the card the machine gives by the rule
  of every model, and it stays there: such a model cannot be moved. So a machine with no
  accelerator, or a card the model leaves without its margin, says that the model is not
  there and why, and nothing is loaded on the processor in a precision nobody asked for.
  Seen with the real model: in eight bits 7.8 GiB of the card and 0.9 s an action; in
  half precision on the processor, 9.2 s. Tested with stand-ins and broken by hand seven
  ways, each caught.

- **`--stream-idle-seconds <s>`: a stream that falls silent in the middle of an answer is
  ended as an error.** A cell, or a node of another machine, that answers piece by piece
  and then says nothing for that long after its first piece is taken for lost, before the
  timeout of the whole answer, which stays as it was. The silence before the first piece
  is never counted. Off unless given: nothing has measured the silences of real runs
  (decided by four apart, report 23.113).
- **`scripts/judge-asked-twice.py`: an exam asked twice, and both askings have to pass.**
  Each asking is judged by itself by `judge-three-gates.py`, loaded and not touched; void
  if either is, or if the two are not the same bank, seed, arms and tasks. Decided by
  four apart before any task of the next exam is asked (report 23.112). `--empty-is-wrong`
  reads a model that spent its room and wrote no answer as answered and wrong, where the
  judge gives it as right: proposed, the owner's to sign, off unless given.
- **Bank 55** (240 tasks, none in any bank before it) for that exam. Not read, not asked.
- The harness keeps what a node said of a request that did not end in an answer (`error`
  in the row of `measure-coverage.py`).
- **The last cell that can be asked answers as it is written**: after one cell asked and
  failed, a reserve of one cell writes its answer piece by piece to the caller; with
  another cell behind it, whole as before.

- **`--taught-questions <file>`: the holder of a taught fact is asked the question it was
  taught with, by its own node.** The tissue that hands a question on sends the holder's
  node the whole question (`held_for`); that node finds the one taught question in it,
  asks its cell that question word for word and says which it was (`held_question`). The
  taught questions stay in the node. Asked by any wording of the tissue's, such a cell
  gave its fact in 1 of 48; asked as taught, in 45 (report 23.100, 23.111). **Not asked
  through real cells. Experimental: the rule that finds the taught question failed the
  72 cases three outside models wrote against it** (10 of 24 found where 12 were asked
  for, 11 taken wrongly where none were allowed); the cases are in the tree as a test
  that holds those figures.

### Changed

- **The front page says how much of the claimed superiority shows today**, from the last
  exam asked (report 23.99): failed on each of its three gates, what was shown and what
  was not, and that no exam has been asked on two machines. Decided by three apart, two
  of three (the third would have written it after the next exam); it is written again
  after each exam, pass or fail (report 23.135).
- **The client says whether a busy service named a time**: the line it writes when a
  request is sent again, and a new one when the service is still busy after its tries,
  carry what the service asked for (`said_s`, its `Retry-After` in seconds, or nothing).
  Nothing else changes: the node that asked still leaves a busy cell alone for 1 s
  doubled, half a minute at most. Decided by three apart that this wait does not follow the
  service's figure until runs show busy answers in a row with a longer one; until now
  no log could show it.
- **A specialist of facts whose node names no taught question hands nothing on**: a node
  started without `--taught-questions`, or of an older version, is no longer a holder in
  a relay, and its questions go whole. A holder that reads a picture is asked as before.
- **What a question already states is not handed to it**: the holder is asked, and when
  its answer adds no word the question lacks the question goes whole
  (`tissue.holder_asked` in the reply; its generation is counted).

### Deprecated

- **The twelve commands of the design of earlier phases** (`orchestrate`, `plan`, `swarm`,
  `swarm-sim`, `swarm-live`, `fine`, `halda`, `speculative`, `moe`, `zoo`, `probe`,
  `bench`: one model split in layers across machines, which no request to the tissue
  reaches, ADR 0282) say so on the error stream each time one is run, and the help says
  it under their heading: deprecated, to be removed in version 5.0. Nothing is removed
  and what they print for another program is untouched. Decided by three apart, three of
  three (report 23.135); earlier sections called them nine, the help and the ADR count
  twelve.

### Fixed

- **A node started again had forgotten what unsure means for each of its cells.** An
  answer is doubted when its confidence is low for the cell that gave it, by the last
  confidences of that cell, and those lived in the process: the file of
  `--tissue-memory` kept which cell to ask first and not them, so a node that restarted
  went back to the fixed threshold for the first twenty answers of each cell. The file
  now keeps them, at most 256 a cell and the model they were of, written when it was
  already written (after a checked answer: what it holds is as of the last checked
  answer); read back for a cell that serves the same model and for no other, in the
  file and in one life of the node; a file of before reads as it did. Nothing changes
  for a node without the file. Decided by three apart (report 23.139); broken by hand
  eleven ways, one caught only by the test through real nodes.
- **A cell that names no card is placed by the node where another cell is on a known
  card, and no longer sent to the processor with a card unused.** Once a cell was on a
  named card, a cell that named none counted on the card with least left: a rule written
  for an operator who names cards. Since a model served by the handlers says its own
  card, a card is known with nobody having named any, and beside one such model two
  cells that write went to the processor with 4.6 GiB unused on the other card (report
  23.133). In that case the node now puts the cell on the card with most left, tells its
  engine by the engine's own option and counts it there, as if the operator had named
  it; a model that does not fit there fits on no card and goes to the processor as
  before. With no cell on a known card nothing changes: the engine spreads the model.
  `check --cells` says where each such cell would be put. A count of room, not a guess
  of which card is faster; no card and no maker named. Decided by three apart, two of
  three, the fourth without credit (report 23.134).
- **A model served by the handlers says which card it is on, and the node counts it
  there.** Such a model wrote for the node how much of the accelerator it took and not on
  which card; the node counted the cards together and saw room that was not on any one
  of them: beside an action model of 7.8 GiB the engines of the other cells filled the
  larger card to 0.4 GiB of its 16.3, twice (report 23.128). The handler now writes
  beside its figure one line a card that holds any of the model, how much and what the
  runtime calls the card; the node matches those words to the engine's own list of
  devices, exactly and only when one device is described so, and counts the model on
  that device. A name that is not in the list, two cards described alike or a line that
  cannot be read place nothing, and the model is counted as before. No maker and no card
  is named in the code. Decided by three apart, the fourth without credit (23.128);
  broken by hand ten ways, one not caught at first and a test added for it (23.130).
- **A node whose own engine refuses a request says so with a kind, and its cell is not
  set aside for it.** A request an engine cannot take (a 400: an action model asked
  without its picture) was answered by its node with 502 like an engine that broke; the
  node that asked counted a failure in a row, and three such requests set the cell aside
  for half a minute for everybody. The mend of 23.122 did not reach it: it reads a 4xx a
  peer answers, and I had written that it would (my fault, said in 23.129). The node now
  keeps the 502 and adds `error.kind = "refused"` for a 4xx of its engine about the
  request (not 401, 403 or 404, not the busy ones); the node that asked reads it as a
  refusal of the request, in the count of peers and in the tissue's ledger: nothing
  counted, nothing forgotten, another cell asked; passed on, it names who said it.
  Decided by three apart, the fourth without credit, my position written first (23.131).
- **A request a cell cannot take is not a failure of the cell, and no longer forgets the
  failures it had; a cell that refuses this node is a failure.** The node keeps two
  counts of the cells it asks, and they read a refusal (a 4xx) in opposite ways. In the
  count of peers a refusal was an answer: it forgot the failures in a row, so a peer that
  was failing was back in its place after one request that was wrong, and a peer that
  refused every request (a token that is not its own, a model it does not serve) was
  asked first for ever. In the tissue's ledger of the fallen a refusal was a failure:
  three requests no cell can take (too large, of a kind it does not read), from one
  caller, took the far cells for fallen for everybody. Now both read it one way. A
  refusal about the request (400, 413, 415, 422 and any other 4xx) says nothing of the
  cell: nothing is counted and nothing forgotten. A refusal of this node (401, 403, 404)
  is a failure in a row in both, as a 5xx is. Decided by three apart, the fourth without
  credit, my position written first (report 23.122). **Not in the binary of the
  rehearsal and of the exam of bank 55.**

- **On the path of one model asked by name, a peer set aside or left alone is asked after
  the others, and a probe no longer forgets its failures.** Two defects older than this
  block, on a path the tissue does not take. The candidates for a request that names a
  model came from the router alone, which does not know that a peer failed three times a
  moment ago or that its service said "later": such a peer was still the first asked, and
  with one replica asked at a time (`--replicated-read-fanout 1`) the request came back
  as its failure with a node that would have answered beside it. Now those peers go after
  the ones that are not set aside, in the router's order inside each group; they are not
  taken out, so the only node that serves a model is still asked and the caller has what
  it said, not a 404. And the probe of whether a peer is there, sent before a request to
  a peer not heard from for a moment, forgot its failures in a row each time it was
  answered: a node that was up and failed every question never reached three on this
  path. A probe now forgets nothing; only an answer to a request does, and a peer set
  aside is tried again when its half minute is over, as on the path of the tissue. With
  the reading of two at once that a node has by default both replicas are asked every
  time, and the order between two decides nothing there. Each decided by three apart (the
  fourth has no credit left), my position written first (report 23.120). **Not in the
  binary of the rehearsal and of the exam of bank 55, and not on their path.**

- **A cell whose service is still busy after its client's tries is left alone for a
  moment, and is not a cell that broke.** A limit of rate of a service can last longer
  than the three tries of the client (10 to 65 s, in the runs of report 23.117, against 7
  s of tries). What was left came back as failures of the cell, three in a row were
  reached in three runs of four, and the cell was set aside for half a minute as one that
  broke; until then every task was sent to it first and paid those tries. Now the node of
  the cell says what it was by a kind in its error (`error.kind = "busy"`, for a 429, 503
  or 529 left after the tries, from any service or engine); the task goes to another cell
  at once, as before; it is not a failure in a row, in the count of the peers or in that
  of the tissue; and the cell is left alone for 1 s, doubled each time it says so again
  after that wait, up to the half minute of a cell that broke, and forgotten when it
  answers. A busy answer to a request that was sent before that wait was over, whenever
  it arrives, neither adds to the count nor begins the wait anew: four requests sent at
  once do not make four times of one. `/health` lists the cell under `peers_degraded`
  while it is left alone. A node that passes on such a failure of another node, or an
  answer of nothing, names who said it (`error.from`), and whoever asked that node does
  not take it for the one that was busy: for it the failure is what it always was. One
  function reads what a reply says of a peer for every path. And a probe of whether a
  peer is there no longer forgets the answers of nothing or the busy answers it gave.
  Decided by four apart (report 23.117); the code read by two of the three apart, the
  third having no credit left (two defects of the first writing mended, and two found by
  my own reading). **Not yet asked through real cells.** What was said here as not mended
  (the path of one model asked by name) is the entry above.

- **A remote service asked too fast is asked again, and a model that wrote nothing is not
  a cell that broke.** The client of a remote model sent each request once: a 429 of a
  service's plan was a failure of the cell, and so was an answer of nothing from a model
  that spent its room thinking; at three in a row the tissue left the cell alone for half
  a minute while it was up (in runs of 978 tasks, 113 to 183 of the 604 tasks of its
  kinds went to another cell; report 23.115). Now the client sends the request again
  itself on 429, 503 and 529, after the service's `Retry-After` or 1, 2, 4 s (up to a
  quarter more, to set the requests apart), three times at most and never past the time
  the cell is given; the requests that go at once wait together, and a wait that does
  not fit that time fails at once with nothing sent. A service is believed for a minute at
  most, whatever its `Retry-After` says. An answer of nothing is still a failure of its
  task and another cell is asked; the node of the cell says what it was by a kind in its
  error (`error.kind = "wrote_nothing"`), and it no longer counts towards setting the cell
  aside, nor as a success. A cell that only ever writes nothing is left alone after twice
  the failures in a row of a cell that broke, for the same wait. Decided by four apart,
  and the code read by three apart before it was kept (six defects of the first writing
  mended). Asked through real cells in report 23.117: no request of the tissue failed in
  eight runs, and the cell was still passed over (see the entry above). Not done: the
  time a cell is set aside for following what the service said when it says it.

- **The best cell, slow once, is no longer dropped for a poorer one.** A cell asked alone
  whose record is clearly better than that of every cell that would be asked in its place
  is waited for as a clearly better cell already was in a round of several: three times
  the least wait, and no longer (`tissue::waited_for_as_the_better_cell`); with a cell
  never checked behind it, as before. Read in the
  file of the exam: of eight tasks lost to the far cell in the kinds of one cell, five
  were that cell dropped at ten seconds and a local cell wrong in its place, three its
  own answer in another run, and none the relay (report 23.110). **Not asked through real
  cells**: what it does to an exam is not known. It costs time when a far cell says
  nothing: 30 s where it was 10 s.

## [4.21.0] - 2026-12-04

Release decision: [ADR 0297](docs/adr/0297-release-decision-v104-a-minor-for-the-answer-as-it-is-written-and-the-rule-of-roles-held-by-one-test.md).

### Fixed

- **A caller that goes away stops the cell that was writing for it, on whichever
  node.** A request that carries an id runs in a task of its own; when the wait for it
  was dropped the task went on, its engine wrote an answer nobody read, and its entry
  stayed on the register of requests in flight, where a leaving node counts it. The
  wait now asks the task to end, and the task leaves the register when it has ended.
  Found by a test that counts what the engine of a far cell writes after its caller
  left. Report 23.109.

- **A reply that is cut, or that cannot be read, is not an answer.** A whole reply
  shorter than the length it said, or whose read failed, is an error of the transport;
  a `2xx` with neither events nor a body, and a length no body can have, are errors of
  the protocol; `text/event-streaming` is not `text/event-stream`. An engine that
  answers a request for a stream whole is read as the whole answer it is, in one
  piece, by the node and by `hecate-node ask --stream`. Report 23.109.

- **An engine cut in the middle of its answer is an error, and no longer a short
  answer.** The transport that reads an engine's stream took the close of the
  connection for the end of the answer: what the engine had written so far was returned
  as its whole answer, to a caller that read the pieces and to a tissue that compared
  it with whole ones. A body in chunks that closes before its last chunk is now an
  error, and so is one not in chunks that ends without the last event (`[DONE]`).
  Found by a test of a cell that breaks off. Report 23.108.

- **A stream that fails does not end with `[DONE]`.** The error is its last event; the
  marker of a stream that ended well is not sent after it. `hecate-node ask --stream`
  reports the reason the node gave. And pieces that were sent as the answer and are
  not the answer the node gives end the stream as an error, where it was closed as if
  all went well. Report 23.108.

- **Whoever can read the task, somebody is asked.** Told a least number of cells of
  none (`--tissue-min-cells 0`), a tissue whose only cells able to read a task were
  reserves asked nobody; and with a specialist of another niche beside them it asked
  nobody either, where without the reserves that specialist is asked: a cell added
  made a tissue that answered into one that did not. When nobody else is asked, the
  best reserve that can read the task now is. `recruit` also holds a cell as seen to
  add nothing only when a cell is already asked (the node never marks the first), and
  takes a floor as a share: at most the whole, and no floor when it is no number (the
  node already refused one outside 0 to 1). With the options as they are, nothing
  changes: the least number is two unless told. Four of four (three outside models
  apart, mine first). Report 23.107.

- **A cell is seen to add nothing to a cell that stands before it by what its record
  shows; the share of right answers is not asked again.** The cell it adds nothing to
  also had to have a share no smaller, and a short record with the greater share went
  before what a long record shows: right 20 of 34 (shown 0.50), seen right on none of
  fourteen tasks that a cell right 110 of 200 (shown 0.51) got wrong, was asked beside
  it all the same. The fault of the floor in another place; it only ever held fewer
  cells. A cell held so is not left out: it is called when the cells asked cannot
  settle the answer. Four of four. Report 23.107.

- **`--tissue-floor` is a share of what the best record shows, and no longer of the shares
  of right answers.** Shares do not say how many answers they rest on: told a floor of
  0.95, a cell right 110 times of 200 (shown 0.51) was left out and one right 6 times of
  10 (shown 0.45) was asked alone, the cell that stands first by the rule being the one
  left out. A cell is now under the floor by what its record shows; a cell nobody checked
  never is; a reserve that shows under it is not called to make up the number, and waits
  where it was for when a cell fails. Off
  unless told, and 0 by default, where nothing changes. Found by the test of the rule
  over pools made at random; three of three that it was a fault (two outside models
  apart and mine first; the third gave empty answers). Report 23.105.

- **`scripts/board-setup.sh` drives a board whose cell is a service.** A board set up to
  serve by itself keeps its cell as a systemd unit in a folder of its own; the script
  took `~/hecate`, ended the node by a signal (its unit started it again fifteen seconds
  later, with the options of the board alone), and read the status with `curl`, which
  the board need not have. Now: `HECATE_BOARD_HOME` names the folder,
  `HECATE_BOARD_SERVICE` the unit (`hecate-cell`); `up` and `stop` stop the unit first; a
  new step `alone` gives the board back to its own cell, and `scripts/board-day.sh` does
  that when the day ends; `status` reads the node with the board's `python3`. Run
  against the board for the first time (`binary`, `status`, `stop`, `alone`), which found
  that **the digest of a file named by a Windows path came with a backslash before it**:
  the binary was copied every time and the copy called wrong. Two outside models read
  the scripts apart; what they found and held in the code is mended: every step checks
  what is typed before it is sent to the board (the status, the log and the copy did
  not), and a folder that is the root or climbs is refused; a board that does not say
  whether it keeps a service is not touched (the step went on and ended its node by a
  signal); an `up` whose cell does not start starts the service again; `alone` stops
  the tissue's cell also where there is no service and waits for the door itself, not
  for a line of the journal that could be of the cell before; a day cut short gives the
  board back, and a board not given back is a day that ended with an error. `up` has not
  been run: it joins the board to a tissue.
- **The requests that wait for a model behind the sidecar are bounded**, owed since the
  mend of 23.98: a model runs one request at a time and the rest waited without limit,
  each holding its picture. With 32 already with a model (`HECATE_HANDLER_MAX_WAITING`),
  one more is told at once that the model is busy, with a 503 that does not say the
  model is not there. Two outside models, apart, found the bound came too late: a
  request was counted after its picture had been decoded, and 32 requests may bring
  64 MiB each. A request is now counted before it is prepared; a sidecar with as many
  requests inside as the bound, or holding two bodies of the largest size, reads the
  next body without keeping it and says it is busy.
- **One cell is placed at a time on a machine, and a cell behind the sidecar is counted
  before its model is loaded**, the third thing owed since 23.98. A cell counted what the
  others had been given and then wrote its own figure: two started together each counted
  without the other, and for a model behind the sidecar that lasted the whole load,
  because what such a model takes is not known until it is held. Now a cell takes its
  turn before it counts and gives it back when its figure is written (an engine's cell, a
  moment; a sidecar's, when its model is held). The turn is a file of the machine that
  the system keeps locked for the process that has it and frees when that process ends,
  however it ends; nothing is written in it. A cell waits for its turn for as long as a
  model is given to load; if the cell before is still being placed then, or the turn
  cannot be kept on the machine, it stops with the reason and is not placed without one
  (it went on at first: three of three said that was the fault the turn is there to
  end). The sidecar is told what the cells before it were
  given (`HECATE_GIVEN_TO_OTHERS`) and puts no model on cards that, less that, less what
  it holds itself and the headroom, hold nothing more; that figure is used for the model
  loaded at the start and forgotten then; what a model holds is written again after its
  first run, which takes more than the load, also when that run fails. Put to three
  outside models apart, mine first: three of three for the count made one cell at a time.
  My first form of the turn, a file with a process number, was read by the three apart
  and could give two cells the same turn (three of three): it was replaced before it was
  ever committed. Held through the binary by three tests; the two that ask for the wait
  fail with the turn taken out. **Not done:** the record does not say which card a sidecar's model went
  to, so a cell told a device by name counts it on none; a model loaded later than the
  start is placed by what is free then, with nothing counted before; cells whose folder
  of temporary files is not the same share neither turn nor records; a node of a version
  before this one takes no turn; two real sidecars at once on the cards were not run.
- **The minimum Rust is 1.89** (it was 1.88): the turn above is kept with the file locks
  of the standard library, which are of that version.
- **A request to the sidecar whose body does not arrive gives its place back** after a
  minute with no byte: counted as inside before its body is read, as many of them as the
  bound would have closed the sidecar to everyone.
- **The model of action is run once as it is loaded**, as the other two are, owed since
  23.98: what its first run takes is held when its cell says it is ready. Held by a test
  with a stand-in; **not run with the real model**, which the machine has no memory for
  by day.

- **The measuring harness asks again when a node's door is full, and a cut connection is
  a request with no answer.** A door admits 32 requests and answers 503 to one more, on
  purpose; `scripts/measure-coverage.py` wrote that refusal down as what the cell or the
  tissue had said (seven of fourteen reasoning tasks at eight tasks at once). It now asks
  again after growing waits, for up to 120 s, and a run writes how many requests were
  asked again and how many were left (`refused_by_a_full_door`); any other 503 is the
  answer it was. The door is not changed. And a node that cut the connection while it
  was being read ended the whole run with a traceback. Report 23.101.

- **A cell that draws masks or makes vectors is ready when it holds its model, and not
  before.** `up` called such a cell ready as soon as its sidecar answered, with the model
  still on the disk: the cell was in the tissue holding a fifth of what it would hold, and
  took the rest at its first question, after every other cell had been placed by what was
  free. The node now tells the sidecar to load the model of the cell at its start, and
  waits until it says it holds it; a model that cannot be loaded stops the cell with the
  sidecar's reason, at the start and not at the first question; a load that never ends
  stops it after `--model-load-minutes` (30). A model is also run once as it is loaded, on
  an input made for that, so that what its first run brings in is held before the cell is
  ready (the model that draws masks: 0.9 GB loaded, 1.8 after its first mask). The model
  of action has no first run.
- **A model behind the sidecar is loaded and run by one thread of its own.** The sidecar
  gave every request a new thread, and the model that draws masks, run from a new thread
  each time, left fifteen threads and some 6 MiB behind with each request and never gave
  them back (120 requests: 65 threads to 1 850, 1.8 GB to 2.5, still rising). Requests of
  one model now wait their turn; two models do not wait for each other. Found rehearsing
  a pool on a bank already spent, before an exam that would have been stopped by it
  (report 23.98). **Not done:** the node still counts nothing for such a cell when it
  places it; requests that wait are not bounded.

### Added

- **A cell of another node answers piece by piece.** The door between cells
  (`POST /v1/completions`) takes `"stream": true` and serves the stream the chat door
  writes; the node that asked passes each piece on by the rule of 23.108 (as the
  answer when no cell waits in reserve, beside it under `hecate.writing` otherwise)
  and puts together the body a whole answer would have been. Over the same ways a
  whole request travels: in the clear, the operator's TLS, the tissue's own. A peer of
  an older version answers whole and is read whole; absent, the field leaves the
  request byte for byte what it was. That it was the piece to build was decided by
  three of four before the code; the code was read by the three. Held with two nodes on one machine and stand-in engines; no
  measure with real ones, and the tissue's own TLS with a stream is unrun. Report
  23.109.

- **The answer of the tissue as it is written, when one cell of this node is asked.**
  A caller that reads a stream (`stream: true`, `"model": "hecate"`) receives the
  pieces as standard `delta`s, and `hecate.incremental: true`, when nothing can take
  the answer's place once the cell starts: one cell is asked, it is of this node, and
  no cell waits in reserve. When the answer may still be replaced (`--tissue-first
  one`, a reserve behind the cell), what the cell writes is sent beside the answer, in
  events with an empty `delta` under `hecate.writing` (`cell`, `attempt`, `piece`,
  `text`): a client of the standard API sees what it saw, the answer whole, and
  `hecate-node ask --stream` shows the writing marked as not yet the answer. A piece
  that may be taken back is never sent as a piece of the answer. Not yet: a cell of
  another node, and several cells asked at once. Decided by four, each apart, before
  the code, and the code read by the three. Held with stand-in engines; no measure
  with real ones. Report 23.108.

- **The rule "no role stands before what was checked" is held by one test over pools made
  at random** (`no_role_stands_before_what_was_checked_in_any_pool`, 20 000 pools a run:
  roles, records, voices, newcomers, cells that cannot read, every way of recruiting). It
  works out where a cell stands from the answers counted of it, apart from the code it
  tests, and says seven things of who is asked. The rule and what it rests on broken on
  purpose in thirty-one ways: the test fails on the thirty-one. Its first form measured
  the order with the function under test and let four of eleven breaks pass, and leant
  on the code for what a record shows, the voices and who is left alone: mine, the first
  found by breaking it, the second by two outside models, and said. Report 23.105. After it the
  test reaches cells seen to add nothing, marked by the code that marks them in the node
  (an eighth point; eight more breaks, thirty-nine of thirty-nine noticed): the cell that
  stands first is never held so, and somebody is always asked. Report 23.106.

- **`scripts/measure-join-leave.py` judges the point added in 23.86**: every question
  about a picture, after a cell is added, is put first to a cell that was answering them
  before. It was left to be read by hand; how it is read was fixed before the run (report
  23.104) and is now a line of the verdict, with the tasks that went elsewhere listed.
  With no picture asked before the addition, or none after, it does not hold.
- **A judge for the trial of the holder's wording, fixed before the trial.**
  `scripts/judge-holder-wording.py` reads the two arms of the trial written in 23.97 (the
  wording a cell that reads a picture is asked, against the one before it, on the same
  tasks) and says PASSED, FAILED or VOID by the six criteria of 23.84, as they were
  written; where the text left a word open, how it is read is written in the script
  before anything is asked. The old arm is printed beside the new one and decides
  nothing. Its self-test takes each criterion at its edge, and the gate breaks each rule
  in turn to see that the self-test notices. `examples/bank-verifiable-test-54.json` is
  the bank built for the trial (160 tasks, none of them in any bank before). **Nothing of
  the trial has been asked:** report 23.103 says what is amended in it first (the pool
  of ten, both arms built from one source, the bank), each put to three outside models
  apart.
- **`scripts/measure-coverage.py --flow`**, off by default: every cell is asked the tasks
  at its own pace, `--tasks-at-once` of them at a time in the bank's order and never more
  than `--requests-at-once` (24) in flight in all, so that no task waits for a slow cell.
  As the harness asks by default both cards stand at 0 % a third of the time, waiting for
  the cell reached over a network. It is another way of asking and a run says which it
  used. On a bank already spent: 243 and 267 s against 453 and 311. **Not kept yet:** by
  the letter of the rule written before, one kind was further (upward) in one run; the
  fresh runs asked by three outside models of three wait for memory. Report 23.101.
- **`scripts/federated-adapters.py --carriers varied` and `--device`.** A cell can be
  taught each fact under several ways of asking (the default, `taught`, is as before),
  and is taught on an accelerator when the machine has one. **The adapter taught so was
  not adopted:** by the rule written before, the plain question fell from 45 to 33 of 48
  and the wording in the binary reached 11 where 39 was asked. Report 23.101.

### Changed

- **Beside a specialist left alone with its niche, the other specialists of the niche wait
  like any other cell.** They were asked beside it, for their role, while a
  multipotential cell with a better record than theirs was held: a role before a record,
  found by the test of the rule over pools made at random and called a fault by two
  outside models apart, against my first position. It changes who is asked only in a
  tissue with two specialists of one niche of which one is left alone; the pool this
  project measures with has one specialist to a niche. Not asked through the cells.
  Report 23.105.

- **What a cell that reads a picture is asked when another cell does the rest**: to list
  what it sees, in plain words, and it is no longer shown the question beside a form to
  fill. Decided by four after the run of 23.84 (the holder had given what was to be read
  on 39 of 114) and chosen as written then: the old wording and the four proposed, asked
  on sixty tasks of a seed kept for choosing, the rule for keeping one written before.
  On the cell that holds pictures the old one gave what was to be read on 25 of 60 and
  the one kept on 52. **It is a choice made on a development seed, not a result of the
  tissue**: the pictures are simple, the wording asks for colour and count, which is what
  those tasks need, and on the smaller cell that reads pictures, read more strictly, it
  was the last of the five. What the tissue does with it is asked on a bank not looked
  at, as written in 23.84. The holder of a learnt fact is asked word for word as before
  (report 23.97).

## [4.20.0] - 2026-12-03

Release decision: [ADR 0296](docs/adr/0296-release-decision-v104-a-minor-for-a-cell-told-its-device-memory-nobody-counted-and-a-record-read-whole.md).

Measured on banks never asked, with what counts as passing written first (report, 23.84
and 23.85). **The tissue answered tasks that none of its cells answers alone**: 57 and 65
of 114 where a picture has to be read and a sum worked, every cell alone and the tissue
without the relay right on none. It is half of the eight tenths written, at three
generations a task where two were written, and **none of 36 where a learnt fact is held**:
the relay works for one way of holding and was never taken for the other. Where the cell
that reads the picture said what it saw, the tissue was right on 38 of 39 and 41 of 41; it
said it on a third of the tasks. On what one cell can do the tissue is not above its best
cell: with the order of this version, reasoning one task under, **code four under**. And
**a cell added while the tissue ran made it worse**: it took every question about a
picture from a better cell, three of eight right answers lost, because what was checked of
a cell on questions it cannot read is held against it on the ones it is for. Nothing is
changed for it in this entry.

### Fixed

- **The record of a kind of question is given to a cell whole**: a cell is built with a
  share of right answers and the count that share rests on, from one record. Where the
  cell had been checked enough on the general kind of the question (reasoning, code),
  the tissue then put the share of that record in its place and left the count of the
  other. What a cell is shown to be, which orders the cells and says who is able and who
  is given company, was so computed from a share of one record over the count of
  another, in the path that is always on: surer than a dozen answers make a cell, where
  it had eighty elsewhere; as unsure as a cell checked the least, where it had forty on
  the kind and none elsewhere. Share and count are now given together, from one reading.
  Which record is read for which question is as it was; no figure and no option is
  added. Found reading the code; a fault by three outside models of three, and by me
  before reading them. **What it changes in what the tissue answers is not measured**:
  what is asked of it is written in the report before anything is asked (23.96).

- **A niche declared with a capital that is not a plain letter is the word a cell says**:
  where the tissue asks a cell what kind a question is, the word it says was made small
  and compared with the niches as declared, whose plain letters alone are made small when
  a role is read: a specialist of `Órdenes` was never told a question was its own. Both
  sides are compared without capitals. Found by an outside reader of the code.

- **A test that failed one run in eight on the board asked for a figure that depends on
  the clock**: the sum of what three cells served was written as 31, which it is when
  two of them answer every question before the head stops waiting for them; a cell
  counts a question once it has answered it. The test is about the summary adding what
  the peers say, and asks that. I had written (23.92) that the cause was a cell counted
  as having joined late: the head's own report in a failing run says no cell was
  (23.95).

- **The projector of a cell that reads pictures is counted**: the node counted a cell's
  model and its contexts and found its projector after it had chosen where the cell goes;
  nothing was counted for it, on the card or in the machine's memory, and nothing was said
  of it to the cells started after. Measured, each cell alone and a picture asked: a
  projector of 677 MiB took 1 072 MiB of a card and 990 of the machine's memory, one of
  104 MiB took 234 and 156; a cell counted as needing 1.4 GiB took 2.55 of a card, more
  than the gigabyte of headroom a device keeps. It is now in what the cell needs and in
  what it is given: its file by 1.5 and 0.1 GiB for the picture being read, a figure
  those four measures are under and whose factor is over the 1.46 by which what was
  taken rises from the smaller projector to the larger (two projectors, one size of
  picture, one engine; the two numbers are named so that another measure can change
  them). It is found before the
  cell is placed and kept with its path, so that the file counted is the file the
  engine is handed; the one the operator names is the one counted; `check` counts the
  same. On the pool this is measured with
  no cell changes place. A first figure, the file by 1.03, was put to three outside
  models before anything was measured and fitted the one number there was; the measures
  they asked for refuted it.

- **An engine no longer keeps memory of the machine the node never counted**: the engine a
  cell starts may keep, for prompts it has read before, up to a bound of its own in the
  machine's memory (8 192 MiB each, in the engine this is measured with), and the node
  neither said a bound nor counted it. Twelve cells on a machine of 32 GB, asked the
  questions of a teaching: one engine went from 0.6 to 2.8 GB in two minutes and the
  machine from 6 GB free to 2, where a watch stopped everything. The node now tells the
  engine the bound, by the name the engine lists the option with: nothing, unless the
  operator grants some with `--engine-cache-mib <n>`, which is taken from the memory the
  cell counts on (`up` and `check`). An engine that does not list the option is told
  nothing. With it the same questions end, every engine where it started, 5 GB free
  (report, 23.92).

### Added

- **A cell can be told the one device its model lives on, and the node then counts by
  device** (`--accelerator-device <name>`, off unless said): an engine that is told no
  device spreads a model over every device it sees. Measured on a machine with two cards
  (one engine, one model of 3 B parameters, the same 200 tokens): 108 tokens a second
  spread over both, 157 on the larger card alone, 64 on the smaller alone, and 0.26 GiB
  more of the cards' memory spread than on one; and the node could not say where a cell
  was. The name is the one the engine itself lists; the engine is told only by an option
  it lists, and a name it does not list or an engine that cannot be told is refused before
  anything is loaded. A cell that names its device counts, there, what was given on it
  and what was given to cells that named none (they may be anywhere); what went to
  another named device is not taken from it. `check --cells` foresees each cell with the
  cell's own options, as `up` places it. **A cell that names no device is placed and
  counted as before** while no cell has named one (after one has, it counts on no more
  than is left on the device with least left, because its engine will spread it over
  all of them), and the node chooses no device by itself: it has no figure of
  which is faster and does not guess (decided beforehand, three outside models of three:
  off until measured on the whole pool; report, 23.93). On this machine's pool it frees
  no memory: the two cards were already full either way, and a model kept whole on one
  card fits in fewer places than one spread over two.

- **A test that starts `up` with a stand-in engine and reads what the engine was started
  with**: the functions that say what an engine is told were tested each alone, and three
  outside readers said three times that those tests passed with the call to them taken
  out of `up`. This one runs the binary with a script in the engine's place that answers
  for its options and its devices and writes down its arguments and the records it finds:
  nothing kept of past prompts unless granted and then what was granted, the device a
  cell named and its record with the name beside a figure alone, no device for a cell
  that names none, and a refusal before any engine is started for a device the engine
  does not list, an engine that cannot be told one and a grant nobody can keep. With the
  call taken out it fails (tried). On a board that shares its memory it asks that naming
  a device is refused.

- **A judge of the three gates, its rules written before the exam**:
  `scripts/judge-three-gates.py` reads an exam of the tissue and of every cell alone and
  says PASSED, FAILED or VOID: per kind not under the best cell, over all above the best
  single cell, eight tenths of what needs two cells and above a router, 1.2 and 2.5
  generations a task, more right for each generation than the best cell. Decided by four
  apart, read twice by three; nothing has been asked with it (report, 23.90).
- **Two options of the tissue, off unless asked for, not yet measured** (report, 23.91).
  `--tissue-weak-voices silent`: a cell checked and established more often wrong than
  right on a kind of question proposes and is no voice when a disagreement on it is
  settled, where a cell shown able has answered too (read from stored answers: 38 of 40
  such majorities were wrong). `--tissue-fact-rivals checked`: in a niche of taught
  facts only a cell checked in that niche takes a question from its specialist. With
  the first, a tissue waits for an able cell it asked before it takes what weak cells
  agreed on: it can answer later, up to its patience, never sooner. Read seven times by
  outside models before it was compiled.
- A test of `check` failed on Linux three runs of four: a test beside it that starts a
  program held the door for an instant. It looks again for a second.
- The tests' own ports, on Linux: a port was tried by opening a listener on it, and a
  program started by a test beside it at that instant kept a copy of that listener for
  a moment. The server the test then started could not open its door, the test's look
  was answered by the copy, and the first request found nothing (4 runs of 25 of the
  pipeline's tests on a board; none of 60 after). The port is now knocked at there.
- **A caller that reads no confidence does not pay for it.** With `"logprobs": false` at
  the chat door (`"confidence": false` at the node's own) and a model asked by its name,
  on a node that reviews nothing, the engine is not asked for the probability of each
  token and `confianza` is `null`. A request that says nothing is what it was; asked of
  the tissue, the confidence is always computed. Measured through a node's door on one
  model of a large vocabulary: 16.0 tokens a second as always, 18.2 so (report, 23.89).

- **A cell leaves a tissue that is running, and one is added to it, without the tissue being
  stopped.** `hecate-node leave --node URL` tells a cell to go: it says so to every cell it
  knows, which stop asking it at once, finishes what it has in hand and stops. A cell stopped
  without a word is taken out once it has not been heard of for a minute (`--peer-ttl-s`) and
  has not answered its health on two looks in a row; before, a stopped cell stayed in every
  registry and catalogue for as long as the others ran. A cell given as a seed keeps its
  address and is back when it answers again. `hecate-node up --cells FILE --only a,b` and
  `--without a,b` start part of a file of cells, each at the door it has in the whole file:
  it is how a cell is added. `/health` lists the cells that have gone under
  `tissue.composition.left`. What was checked of a cell is kept through its leaving. By test
  with real nodes (`tests/a_cell_joins_and_leaves.rs`); what the tissue answers through the
  real cells while they change is asked with `scripts/measure-join-leave.py`, its criterion
  written before, and has not been run yet.
- A farewell is the farewell of one process: every announcement says when its process was
  born, so the cell started again is taken at once and an old farewell said again takes
  nobody out. Telling a cell to leave needs a token of the cell; a cell started without one
  is not stopped over the network.

### Changed

- **A question that needs a learnt fact and other work is handed on** where it was never:
  what was checked of a cell that keeps facts is its facts and is not read as its record
  at the work, and the question goes on only when something is left once the words of the
  niche are taken out. Read three times by three outside models; **not yet measured with
  models**, and what would withdraw it is written first (report, 23.89).
- **On Linux a node no longer keeps a file open for every process of the machine**
  (11 open before, 338 after one reading of the machine; now 11).
- **An idle node costs a fifth less processor**: its look at the processes of the machine
  reads only what it uses (2.6 % of one core before, 2.1 % now, on a board; report, 23.89).
- **A node says which door it could not open** ("address already in use" alone did not).
- **The tests of real nodes no longer fail now and then on Linux** (4 runs of 100 of one
  file, then 0 of 1200): their ports were inside what Linux hands out by itself, and a node
  was held to have started when something else answered at its address.
- **On Linux the link that stands in for a radio delivers a long message**: one of some
  280 segments or more was dropped by the socket at every resend when sender and receiver
  shared a thread; the sender gives way every 32 segments.

- **A model that lives on the card is no longer kept in the memory of the machine as well.**
  A cell whose model is placed on an accelerator with memory of its own tells its engine not
  to map the file; the name of the option is read in what the engine says of itself, and an
  engine that knows none is told nothing. Measured on one engine and one model of 2.4 GB:
  2 800 MB of the machine's memory kept before, 625 MB after, the same tokens a second. On a
  machine of 32 GB a pool of eleven cells went from 14 GB free to 1 GB at its fifth cell
  (report, 23.87). A model on the processor stays mapped.
- **What was checked of a cell is kept by what the question carries, and a cell that has
  just joined waits.** A cell's place for a question was read from its record in the niche
  or, failing that, from its record over everything: a cell that reads pictures, examined
  on questions in words, stood behind a cell nobody had checked that was added while the
  tissue ran, and three of eight right answers about pictures were lost (report, 23.85).
  The record read is now the one of questions that carried and wanted the same; the one
  over everything orders nothing. A cell first heard of after the tissue has answered a
  question stands behind the others until something was checked of it for that kind of
  question (`tissue.composition.joined_late`). Decided by four (23.86). **Not yet asked
  through the real cells**: bank 46, written before.
- **Cells stand by what was checked of them, and a role only breaks a tie.** The order of
  the cells was four separate tests, each comparing a cell with its rivals by a margin of
  a tenth: inside the margin a role still went before a better record, a specialist nobody
  checked went before any cell checked up to 0.60, and a cell held in reserve could change
  the order of two others. It is one key now, read from the cell alone: what its record
  shows (its share of right answers less one deviation, so that ten answers show less than
  eighty), then its role, then whether it is local. A cell nobody checked stands behind
  every cell checked and not found bad. Decided with two outside models that read the code
  apart (report, 23.83). **Not yet asked through the real cells**: bank 44, written before.
- That a cell's model is a service beyond the network is a field of its own in the
  announcement and in `/health` (`beyond`), no longer only a word in the list of what the
  cell reads. The word is still written there too, so nodes of 4.19.0 understand a cell of
  this version and verify its signature; a reader of this version takes it out of the list.

## [4.19.0] - 2026-11-30

Release decision: [ADR 0295](docs/adr/0295-release-decision-v104-a-minor-for-one-cell-first-a-relay-between-cells-and-headroom-on-every-card.md).

Measured on three banks never seen, with a criterion written first: **the tissue with
`--tissue-compute` is not shown above its best cell alone** (29 tasks for 21, p = 0.32;
above on two banks, under on the third), and what 4.18.0 said of it below is taken back to
22 for 8 on two banks, one of them seen before the criterion was written. Taught only by
`hecate-node teach`, the tissue asks several cells on every task and is not under its
best cell (report, 23.71).

On three more banks, with every cell on the cards: **asking the cells again when they do not
agree is not shown to earn its generations** (15 tasks for 10, p = 0.42, for half as much
time again). The tissue is far above the cell it asks on every task (39 for 8 and 46 for
15), which is not yet said of its best cell: the cell that may be its best was not asked
alone, and that control is written before it is run (report, 23.74, 23.75).

**The holder stopped the work that evening: every bank since the heterogeneous test had been
asked of text alone**, by an option of the script, and the exam had become a race against
the best cell of text, which the vision does not ask for. Those banks are kept as what they
are; the control of 23.75 is not finished; the exam is written again as the vision has it,
with a pool of two mixtures of experts, three dense models, two cells that read pictures
and a remote one, and a gate on what a question of text may spend (report, 23.76).

The first tasks that need two cells at once, 150 of them: no cell alone is right on one,
**and neither is the tissue: the relay built for them was never taken**, for want of a
record of the cells on the kind of work (report, 23.82).

The same exam with each question put first to one cell (`--tissue-first one`): what was
learnt goes from 8 to 31 of 36 and reasoning costs one generation where it cost 4.4; **code
falls from 15 to 6 of 20**, the specialist of code standing first against its own record;
and on 153 of 154 questions of text the tissue is the one cell it asked, **which is a
router** (report, 23.81).

That exam, twelve cells and 498 tasks of six kinds: **the tissue does 0.796 of the work
counted by kinds where its best cell does 0.306, at the height of the best cell in five
kinds, and fails in the sixth**: on what one cell had learnt it is right on 8 of 36 where
that cell alone is right on 34, outvoted by seven cells added beside it. Adding cells made
the tissue worse in a kind. A question of text costs it 4.4 generations (report, 23.77).

### Added

- **`/health` says what the answers of each cell were worth** on the questions somebody
  checked (`tissue.composition.worth`): how often the tissue's answer was the cell's, how
  often the other answers did not settle on it without the cell, right and wrong, and how
  often the cell was right and not taken. No rule reads it (report, 23.72).

- **Each card keeps its headroom, and the cells served through another runtime are
  counted.** One headroom was kept for all the cards together and those cells were not
  counted: a card ended a run at 15.8 of 16.3 GiB and its driver logged four faults
  (report, 23.82).
- The relay reads a cell's record on everything where too little of the kind of work was
  checked: asked with the record of the kind alone it was never taken on 150 tasks made
  for it. A specialist nobody checked no longer stands before a cell checked and found
  good. With one cell first, a cell checked and found more often wrong than right is not
  left alone; and a cell of this network is asked before one beyond it unless the far one
  is clearly better (report, 23.82).
- **A specialist that was checked and found clearly poorer than another cell no longer
  stands first for being a specialist.** With each question put first to one cell, a
  specialist of code right on 3 of 11 checked answers was given fourteen of twenty
  questions of code before a cell right on 11 of 11 (report, 23.81).
- `scripts/two-machines-first-day.py`: what section 23.79 predicts of two machines, asked
  from one of them.
- **`--tissue-relay on`: what one cell holds is handed to the cells that do the rest.** A
  question may need two cells at once: one that reads the picture it carries, or is the
  specialist of its niche, and another far better at the work asked. The first is asked
  only for what it holds and the question goes on with that. Decided by what was checked
  of the cells; no cell and no pair of kinds is named. Off by default; the tasks that need
  two cells (`measure-coverage.py --joint`) and what counts as passing are written before
  they are asked (report, 23.80).
- **`--tissue-first one`: a question is put first to the one cell best placed for it** (the
  specialist of its niche, then by what was checked of the cell on that kind of question)
  and the others are asked only if that cell doubts its own answer. A question of text
  cost four generations, and seven cells beside a specialist outvoted it (report, 23.77,
  23.78).
- `hecate-node up --cell segmentation|concept --model <id>`: a second cell of a kind that
  is not text on one machine, each its own model; the handlers serve the first SAM beside
  SAM 2 and any sentence encoder beside SONAR.
- A made bank of actions for the script that measures (`--actions`): a block and its
  target on a board, the move computed, told in words or shown in a picture.

### Changed

- `/health` counts what each cell's answers were worth **by kind of question**, and what the
  other answers settled on without it (`tissue.composition.worth`): right, wrong or
  nothing, and how often the tissue was right where they were not and wrong where they
  were. Asked for by two outside reviews; no rule reads it.
- A cell served through `torch` whose model does not fit on the accelerator stays on the
  processor and is a cell, where it failed to load.
- `hecate-node teach --at-once N` has N questions with the node at a time: taught one after
  another, eighty examples took a quarter of an hour of a run of half an hour.
- A cell served through `torch` (segmentation, concept, action) puts its model on the
  accelerator the machine has, the one with most memory free, and no longer on the
  processor (`HECATE_HANDLER_DEVICE` says otherwise).
- `scripts/board/`: what a board is doing on the small display wired to its I2C pins.
- **`hecate-node teach` asks each question with words after it that let a cell work the
  answer out, and with room to do so**, unless told `--as-written`. Asked as written, nine
  real cells were right on 19 of 80 at best and the tissue then asked one cell alone
  (report, 23.69). `examples/teach-verifiable.jsonl` is a file to teach with.
- `/health` of a node, to who holds its token, says which token it holds and whether it
  still takes the one being left, by marks that show neither (`tissue.token`).
- `scripts/build-verifiable-bank.py --wider`: thirty-three banks had used every task about
  a word and nearly every sequence.

### Fixed

- **What `/health` called a tip of a cell (`tissue.composition.worth`) was counted where
  nothing was tipped**: an only answer, two answers that agreed, an answer taken by the
  record of the cells, by asking again or from a program. It is counted only where the
  tissue answered by the agreement of three answers or more. Found by two outside reviews
  of the code (report, 23.74).
- **On a machine with two accelerators or more, `up --cells` and `check --cells` took every
  cell to fit**: what the engine says is free does not go down as cells are loaded, and
  the node's own count was kept for one device only. A cell now has no more than the most
  that is free on one device and no more than what all hold together less what the cells
  before it were given. Seen the day a second card was attached to the machine. The first
  count took what the cards hold and not what was free on them: seven models filled two
  cards to the last 0.4 GiB, engines stopped answering for minutes and a driver logged
  faults; it now takes what is free (report, 23.73).
- **While the token is being changed, a node refused with the new token presented the old
  one to a peer on another machine in the clear** (with `--plain-lan`); now only to a peer
  on its own machine. Found by two outside reviews of 4.18.0 (report, 23.69).
- A command that could not make the tissue's TLS from its token went on without it; it
  now says so and asks nobody.

## [4.18.0] - 2026-11-28

Release decision: [ADR 0294](docs/adr/0294-release-decision-v104-a-minor-for-teaching-from-the-binary-and-a-token-changed-without-stopping.md).

Measured with 4.17.0 as released, on a second bank never asked: with `--tissue-compute`
the tissue is above its best cell alone on both banks (22 tasks for 8, p = 0.016), which
was the criterion written first; without the option it is above by count on both and not
shown (17 for 9, p = 0.17); and its slowest cell asked as a third voice is three tasks for
a fifth more time (report, 23.66).

### Added

- **`hecate-node teach`**: a file of questions with their answers is asked of the tissue
  with each answer beside its question, every cell that proposes is checked against it, and
  what the node then holds of each cell is printed. `--per-kind N` asks so many of every
  kind. Until now only the script that measures could teach a tissue (report, 23.67).
- **`--token-old`** (or `HECATE_TOKEN_OLD`), beside `--token`: the token of a tissue is
  changed without stopping it, one node at a time, in two rounds. A node with both is known
  to nodes that hold either, 4.17.0 included (report, 23.67).

### Fixed

- **Between machines, what a node announces and a cancelled request were answered `401`**
  by a node with a token: over the tissue's TLS the token is not sent, and those two doors
  still asked for it. A tissue of 4.17.0 on two machines learnt of the other's cells only
  by seed. Never seen, since nothing has run between two machines; found by reading, shown
  by a test through the binary (report, 23.66 and 23.67).

## [4.17.0] - 2026-11-28

Release decision: [ADR 0293](docs/adr/0293-release-decision-v104-a-minor-for-a-tls-made-from-the-token-between-machines.md).

Between machines a tissue with a token now speaks a TLS made from the token and no longer
sends the token to a peer there (report, 23.63). Measured with this tree: the option that
runs a program gains on a third bank and loses for the first time (23.61); and taught on
every family it is then asked, the tissue is above its best cell alone on a bank never
asked, 134 right of 160 for 130 without `--tissue-compute` and 138 for 130 with it
(p = 0.06), where taught as every run before it was 128 for 130. One bank, not yet a
difference, at twice the time a task, and the gain is where its slowest cell is asked
(23.64).

### Added

- **Between machines a tissue with a token speaks a TLS made from the token**, with nothing
  else to set up: a caller from another machine is served only over it, a peer on another
  machine is called only over it and is no longer sent the token, and the door on the
  machine itself is as it was. `hecate-node token` prints a token made to be used;
  `--plain-lan` keeps the old way. It tells the tissue from the rest and not one node from
  another, and is as strong as the token (report, 23.63). **A tissue of nodes of 4.16 and
  of this version does not form across machines without `--plain-lan`.**
- `scripts/measure-coverage.py --teach-per-family` teaches a tissue that many tasks of every
  family of the development bank, not its first eighty, which were three families and a
  little of a fourth (report, 23.61, 23.62).
- `hecate-node check --cells <file>` says where each cell of a file of cells would be put
  before any is started: on the accelerator or the processor, with how many answers at
  once, each placed on what the cells before it are given, and what is left (report,
  23.59).

### Fixed

- Where the tissue chooses between answers, a cell nobody has checked no longer weighs a
  half beside cells that have a record: on probation it weighs nothing, as it already
  counted for nothing where a disagreement is settled (the vision's point 10; report,
  23.58).
- With three cells at a second look, the one that answered again and still said something
  else is no longer counted as having come over to the cell the tissue took.
- A cell with a record that does not answer a request no longer puts the cells without one
  on probation there: who is on probation is decided among the cells that proposed (the
  vision's point 10; both found by a blind review from outside, report 23.57).

## [4.16.0] - 2026-11-28

Release decision: [ADR 0292](docs/adr/0292-release-decision-v104-a-minor-for-a-count-that-misled-and-an-accelerator-of-any-maker.md).

The vision's point 10 was asked with the clock out and **refuted for one cell** on 4.15.0:
the tissue without its small cell with an adapter was right on 130 tasks of 160 for the
whole tissue's 120 (p = 0.03), through a count of the node's own (report, 23.53). With the
count mended, on a bank never asked, the tissue with and without that cell is right on the
same 128 of 160 (23.56). The node no longer knows one maker's card (23.51, 23.55).

### Added

- The tissue's reply says where the request's time went, a stage (`tissue.timeline_ms`:
  recruited, cells answered, asked again, examined, judged, settled), in milliseconds since
  it arrived.

### Fixed

- A machine with one card and several cells: every model was put on the card, because the
  engine's figure of what is free there does not hold what the cells before took. The node
  counts what it gave to its own running cells and takes the card to have no more free than
  its whole memory less that. Not in any release: it came with the change that asks the
  engine for its devices, and was found by a run that took 2.7 times as long (report,
  23.55).
- Where the caller says what is right and two cells come to agree on something else, the
  coming-over of one to the other is no longer counted as evidence for the cell that kept
  its answer. Found by the point-10 test: the tissue without its small cell with an adapter
  was right on 130 tasks of 160 where the whole tissue was on 120 (p = 0.03), though that
  cell proposed on none, and the fewer such counts between the two general cells, the more
  the tissue had right (report, 23.53; what is asked next, 23.54).
- A streamed answer short enough to be whole before any piece of it was read reached the
  caller with no HTTP head and no words, only the closing event: 9 of 60 on 4.15.1 with one
  cell and one to three tokens, 0 of 120 with the change (report, 23.52).

### Changed

- The node asks the engine which devices it can use (`--list-devices`) instead of asking one
  maker's tool: a machine whose accelerator is not an NVIDIA card no longer runs every model
  on the processor, and an engine built for the processor alone is given none whatever card
  is there. An engine that does not answer leaves the earlier way. Not run on a Mac or on a
  card of another maker (report, 23.51).
- `scripts/board-day.sh` keeps an arrangement with the board as a result only if the board's
  cell proposed in it and is still listed at the end, counts the board by its node and not
  by the first word of its model's name, and reuses a run only if this binary made it; the
  rows of a run carry the node of each cell that proposed (`proposed_by`).
- `up` tries the doors it will open (`--ingress`, `--listen`) before it loads a model: a door
  that is taken was found out after the engine had read the whole model.
- A model file named by the operator that fits nowhere is served with one answer at a time,
  not four, and the node says so.
- `ask` refuses an option it does not know instead of asking it as a word of the question,
  and says there is nothing to ask at a terminal with no question instead of waiting;
  `check` reports an engine that starts and ends with an error.
- The node keeps its connection to its own engine instead of opening one for every question
  to every cell.
- The memory file is written once within 250 ms of something being learnt, and the answer
  does not wait for it; it was written whole before answering, up to twice a request. A node
  killed inside that time loses what it learnt in it.
- A remote cell's door is read from the registry's one entry, not from a copy of the whole
  registry; the answers already received are not split again each time one more arrives; a
  request's body is read 64 KiB at a time into a buffer of the size its header says.
- Tried and taken out (report, 23.49 and 23.50): after a second look without agreement,
  taking the first answer another cell came to instead of the answer of the cell with
  the best record. On stored runs it counted 33 tasks gained and 11 lost; on a bank never
  asked it decided 14 tasks, gained 2 and lost 4. The released behaviour is unchanged.
- Measured through the binary (report, 23.48): the node's own work is under two
  milliseconds a request; a wait of 3 s for a late cell instead of 10 s does not make the
  taught tissue faster (1 662 s against 1 681 s on 160 tasks, 124 right against 127) and
  the default is kept; two thirds of the time go to the tasks the first round does not
  settle.

## [4.15.1] - 2026-11-27

Release decision: [ADR 0291](docs/adr/0291-release-decision-v104-a-patch-for-the-runner-of-programs-and-who-writes-them.md).

On a second bank never asked, with 4.15.0 as released (report, 23.44): **131 right of 160
for 120** without `--tissue-compute`; 20 answers taken by a program, 20 right; the tissue
131 for its best cell's 128. Two banks on that side, 22 tasks to 15 together, which is not
a difference (p = 0.32); the option against the tissue without it is one (27 tasks to 0).

### Who writes programs that come to something is kept in the memory file

The count of the programs each cell wrote and how many came to one of the answers given
(`--tissue-compute`) lived in the process: a node started again asked first the cell that
answers best, which is not the one that writes best (report, 23.41). It is now kept with
what was checked (`--tissue-memory`), by node and by the model it serves — a node that
comes back with another model has written nothing yet — and `/health` →
`tissue.composition.programs` says the model of each row. A memory file written before has
no such rows and is read as it was.

### A program that prints a page is not read by its end

What a program printed was cut to its last 400 characters before it was compared with the
answers given: a program that printed a page ending in one of them pointed to it. More than
400 characters is now not an answer (`it printed more than 400 characters`). No program of
the stored runs printed more than 35. What a program writes is also read while it runs, so
that a pipe that fills cannot leave it waiting for the limit. Found by an outside reviewer.

### The runner of programs: a memory limit on Windows, two at once, and `raise`

After a third outside review of the runner (it found no way out of it):

- **Windows**: the runner puts itself in a job with 512 MiB of memory and one process, as
  `RLIMIT_AS` does on Unix. A program that doubled a list until something stopped it took
  the machine's memory for five seconds; it now fails with `MemoryError`.
- **Two programs at once** on a node, the others wait their turn; a program longer than
  20 000 characters is refused before an interpreter is started; the five seconds count
  from before it is started.
- **`raise` is allowed** (there is no `try`: nothing raised is ever in a program's hands).
  Every program written for a sequence on banks 24 and 25 was refused for that word. What
  those programs do once they run has not been measured yet.
- An exception made and thrown away (`ValueError(0)` before `print(37)`) no longer counts
  as a program that computes.

## [4.15.0] - 2026-11-27

Release decision: [ADR 0290](docs/adr/0290-release-decision-v104-a-minor-for-a-program-run-where-two-cells-do-not-agree.md).

### A program is run where two cells do not agree (`--tissue-compute <python>`, off unless given)

Where two cells give different answers and a second look does not bring them together, a
cell is asked for a Python program for the question — it is shown the question, not the
answers — this node runs it, and if what it prints is one and only one of the answers the
cells gave, that answer is the tissue's (`composition: computed`; the reply says who wrote
it, what it printed and which answer that is, or why nothing came of it). Anything else
changes nothing. Who is asked is learnt: the node counts, a cell, the programs that ran and
came to one of the answers (`/health` → `tissue.composition.programs`), and a second cell
is asked when the first gave nothing that ran.

On a bank never asked, the clock out, the same binary (report, 23.42): **131 right of 160
for 115 without it**; 24 answers taken by a program, 23 right; the tissue above its best
cell alone, 131 for 127 (131 for 128 with the product's wait) — **on one bank, of questions
whose answer can be computed**. Half a generation more a task.

The first try failed and is published (23.40, 23.41): 123 for 125, one task decided of 44,
because the cell the node asked was not the cell the trial had tried and answered the
question instead of writing a program.

**It runs code a model wrote.** The runner is a list of what a program may do — arithmetic
and loops, eleven modules handed over without what they import, attributes by name — after
two outside reviewers each got out of a list of what it may not; a program that computes
nothing is refused. It is not a sandbox of the operating system: on Windows memory is not
limited, and what is left open is written in 23.42. Whether it is on is the operator's
decision, and nothing turns it on by default.

### A tissue that has been in use against one just started

With what it remembers of who comes over to whom, 4.14.0 was right on 122 tasks of a bank
never asked for 110 just started — level with its best cell (123), by following it (report,
23.38).

### Tried and taken out

A second look in which each cell is shown its own answer as its own and asked to keep it
unless it finds the wrong step: six tasks worse of 160 (23.39). Not in this release.

### Smaller things

- The duels of a request that carries its answer are counted once that answer is decided,
  not before: the reference could be read by the count that decides.
- `scripts/build-verifiable-bank.py --more-words`: the tasks about a word had run out after
  twenty banks. Older banks are built as they were.
- `scripts/measure-coverage.py` keeps, a task, what came of a program.

## [4.14.0] - 2026-11-26

Release decision: [ADR 0289](docs/adr/0289-release-decision-v104-a-minor-for-a-best-cell-not-held-for-one-answer-and-a-cell-that-comes-over.md).

### Fixed: 4.13.0 could hold its best cell as adding nothing for one answer

A cell was held when, on eight tasks or more that a better cell got wrong, it was right in
fewer than one of eight. A share of a handful of tasks turns on one answer: on the laptop's
own cells the best cell got right one of thirteen and not two, was held behind another for a
whole run, and the tissue answered a family of tasks that cell gets 18 of 20 on with 7
(report, 23.33). A cell is now held only when it is **shown** to add nothing: so few right
that, were it right on one in five, so few would be seen less than one time in twenty. None
of fourteen shows it, or one of twenty-two.

### With the clock out, two runs of one binary are the same run

Two runs of one binary differed by thirty tasks (4.13.0's own report). It was who was in
time, and the late rule carrying it over tens of tasks: asked with a wait longer than any
cell takes (`--tissue-patience-ms`), two runs gave the same answer to all 160 tasks, the
same cells proposing on each. Rules that change what the tissue decides are compared that
way from now on, with a margin written first, and then put through the product's own wait.

### What every cell got right is known for every task

The reply says how each distinct answer ended, how sure each engine was, how much it wrote,
and, of the cells that looked again, how each second conclusion ended and whether the cell
kept its first. Whoever holds the right answers can count what each cell got right, what
one of them at least got right, and what the tissue did with it, at no generation more.
Counted on 480 tasks of three banks: the tissue right on 383, its best cell alone on 392,
one of its two general cells on 433. **The tissue is not above its best cell**; it is above
it where two cells that disagree look again and agree, and below it where they do not.

### A cell that comes over to another

When two cells that disagree look again and agree, the node keeps which of them had said it
from the start and which came over (`/health` → `tissue.composition.yields`), and counts it,
with what was checked head to head, when two cells do not agree and one answer has to be
taken. On a bank never asked (report, 23.34 and 23.35): 132 right for 131, level with its
best cell (133; 135 and 135 with the product's wait). **Kept; not a gain** — one task. It is
written to the node's file, so a tissue started again does not begin from nothing; that part
was not measured.

### Smaller things

- `1,000` is a thousand and `1,234,567.5` a number, in the rule in Rust and in the kernel in
  Goose: they were read as one and as no number.
- What was seen of a pair of models is read from either side.
- On Unix a cell asked to stop stops the engine it started: the signal a service manager
  sends is heard as Ctrl-C is, and a child is asked to stop before it is stopped outright.
  Built for ARM64; **not run on Linux**.
- `scripts/board-day.sh` keeps which binary answered each arrangement, by version and
  digest. **Not run with a board.**

## [4.13.0] - 2026-11-25

Release decision: [ADR 0288](docs/adr/0288-release-decision-v104-a-minor-for-a-voice-that-is-what-a-cell-was-seen-to-do.md).

### A voice is what a cell was seen to do, not what its model is called

The holder asked that the tissue be agnostic of what its cells are. It was not: cells whose
models' names start with the same letters were one voice, one of them was asked and the
others held, and their agreement counted once. **No name is read any more.** From the tasks a
caller sends with the right answer, the node keeps what it saw of each pair of models and
decides three things with it:

- **One voice**: cells that serve the same model, and two models seen to make the same
  mistakes (of the tasks both got wrong, eight at least, the same wrong answer in half or
  more). Two cells nothing is known of are two voices and both are asked.
- **Adds nothing**: a cell is held —not left out— behind a better cell that is asked anyway
  when, where that cell was wrong on eight tasks at least, it was right in fewer than one of
  eight. A specialist of the niche asked is never held so.
- **A specialist found poor** is no longer left alone with its niche: only while no other
  cell has a record clearly better than its own.

What was seen of each pair is kept beside the records in the same file, published under
`/health` (`tissue.composition.seen_together`) and taken from the other nodes. The catalogue
gives each cell's `voice` and `seen_to_add_nothing` where it gave `family`.

Measured through the binary on a bank never asked (nine cells, 160 tasks; report, 23.26 and
23.28), 4.12.0 run twice: 130 right against 122 and 128 — **not below, and not above** — and
fewer generations a task (3,56 against 4,08 and 3,77). No pair of models of this machine was
seen to make the same mistakes; the vision cell and the cell on the neural processor were
held as adding nothing.

**What it costs.** A tissue that has been taught nothing asks every general cell of a
different model: there is nothing to tell them apart by.

### A cell seen to add nothing is not called to settle what better cells disagree on

The first measurement took half as long again, all of it on the tasks where the held cells
were called to settle a disagreement between the cells that proposed. They are not called
for that now; they still replace a cell that fails and are called when the only cell that
answered doubts. On another bank never asked (report, 23.29 and 23.30), the binary without
this line run twice: **1 402 s against 2 742 s and 1 738 s** (0,626 of their mean; predicted
at most 0,80), 3,06 generations a task against 3,62 and 3,99, and 125 right against 129 and
121: not below either.

What it does not show: that the calls bought nothing. The two runs of one binary differed
from each other by 30 tasks, more than the change differs from either.

### Smaller things in the same binary, each with a test

- A round in which a cell wrote that it does not know is not ended early on that agreement.
- An engine whose slots can be read is started again only for a slot that stops, not for
  generations left unanswered: a slow board is not taken for a deaf one.
- What the tissue learnt is written to its file by one writer at a time.

### The scripts for the board

`scripts/board-setup.sh model` compares the model copied to the board by its digest and not
only by its size. **Not run with a board.**

## [4.12.0] - 2026-11-25

Release decision: [ADR 0287](docs/adr/0287-release-decision-v104-a-minor-for-a-round-not-held-once-the-cells-in-time-have-answered.md).

### A round is not held for a late cell once every cell in time has answered

4.11.0 stopped holding a round for a cell late five waits in a row only once cells of **two
families** had answered. A tissue whose cells in time are of one family therefore went on
waiting ten seconds a task for the late one. Now one answer with something from a cell in
time is enough (`FAMILIES_BEFORE_NOT_HOLDING` is one). The cell is still asked in every
round, one round in twenty is still held for it, and the first time it is in time it is a
cell like the others.

Measured through the binary on a bank never asked (160 tasks, the tissue without its first
general cell; report, sections 23.24 and 23.25), with what would decide written first and
4.11.0 run twice: **728 s against 1 838 s and 1 798 s** (0,400 of their mean; predicted at
most 0,60) and **no task answered differently** in any of the three runs.

What it does not show, and what would undo it: the late cell of that bank changed no answer.
A late cell that is good is the case the rule risks, and the day of the second machine is
written to be that control (report, 23.18 as amended): if the tissue is below with this rule
than with 4.11.0's, the constant goes back to two.

### Tried and taken out: a second cell of the same family

When the only other family was a late cell, the tissue asked a second cell in time of the
same family (report, 23.22). Three runs of 160 tasks: the same 118 right, no task answered
differently, and on the 125 tasks where the two cells' answers differed the tissue was right
on 86 with it and 86 without (23.23). A duplicated expert; it is not in the tree.

### An engine that answers its door and returns no generation is started again

An engine written in Python went on accepting connections and listing its model and returned
no generation for a whole run. The node now counts the generations in a row its own engine
left unanswered, and at two the watch starts the engine again; nothing is counted while it is
being started. Seen once on a real engine (23.25): started again, answering six seconds
later. The count is the process's: overlapping questions are not told apart.

### The scripts for the board

`scripts/board-setup.sh stop` and `forget` say when the board did not answer instead of
saying it is done, and `scripts/board-day.sh` refuses an arrangement when the board cannot be
stopped (`HECATE_DAY_NO_BOARD=1` to go on without one). **Neither has been run with a board.**

## [4.11.0] - 2026-11-24

Release decision: [ADR 0286](docs/adr/0286-release-decision-v104-a-minor-for-a-round-not-held-for-a-late-cell.md).

### A round is not held for a cell that is late again and again

The tissue waits for its cells as long as its patience says. A cell that had not answered
when that time ran out in five waits in a row is still asked, and its answer is used whenever
it arrives before the others have finished; but once cells of **two families** have answered,
the round is no longer held for it. One round in twenty is held as before, and the first time
the cell is in time it is a cell like the others. `/health` counts it in
`tissue.composition.ledger.not_held_for_the_late`.

Measured through the binary on a bank never asked (160 tasks, nine cells; report, sections
23.20 and 23.21), with what would decide written first and the binary before it run twice:
**1 349 s against 1 828 s and 1 773 s** (0,749 of their mean; predicted at most 0,85), 124
right against 125 and 124, and against the second of those runs no task answered
differently. The time comes off the tasks where the cells disagree.

A first form of the rule — the late cell left out of the round — was measured too and **not
kept**: 0,878 of the time where at most 0,80 was predicted. Two outside models, asked blind
before any result was read, had both said that leaving a cell out was the wrong rule and
proposed the one that is kept.

What it does not do: the late cell still proposes nothing, and its generation is still paid;
and a tissue whose only second family is the late cell is not helped (report, 23.17).

The day of the second machine (report, 23.18) is run with this binary; that section is
amended, before the board is there and with its bank not asked.

### The board set up from the laptop

A second outside model read `scripts/board-setup.sh` blind. Corrected from it: on `up` only the
node goes to the background (the whole list did, and could keep the session), the cell's log is
emptied before the node starts so that a line of an earlier start is not read as this one's,
and only its user reads it; the token's files are made the user's only even when they were
there before; the name of the model file and the commit of the engine are refused when they
carry anything a name or a commit does not; the engine built is kept with its commit and what
it was built for, and said when it is not the one asked for; no `curl` on the board is no
longer read as "the laptop is not reached"; `stop` gives the node fifteen seconds to stop its
engine. Not done, and said: `stop` still stops every hecate-node and llama-server of the
board's user (the board is taken to carry one cell); the model's copy is checked by size, not
by digest, and does not resume.


And the measurement of that day with one command: `scripts/board-day.sh <user@board>
rehearse|run|read` runs the arrangements of the report's section 23.18 from the laptop —
both machines started from nothing each time, the board's cell started or left stopped, the
bank never asked put to the tissue — and reads them pair by pair. An arrangement whose result
is there is skipped. Not run with a board either.

`scripts/board-setup.sh <user@board> <step>` runs the board's half of the guide for the second
machine over ssh: what the board is (its architecture, its C library against what the binary
asks for, whether it is a Jetson, its memory, the tools to build the engine), the copy of the
binary and its first run there, the copy of the model, the build of the engine in the
background, `check`, `up` until the cell generates, its state, its logs, stopping it. The
token of the tissue travels on the standard input of ssh and is kept on the board in a file
only its user reads; the node there takes it from its environment and curl from a file, so
it is never an argument of a command. **Not run against a board**: the steps that look and
copy were rehearsed against a stand-in for ssh, the rest only read.

The script was put to an outside model, blind, before anybody ran it. What it found and is
corrected: `pgrep` matched its own command line, so the build of the engine would never have
started; a cell started over ssh kept the session's input and could hang it; the token *was*
among the arguments of the node and of curl, whatever the comment said; what is run on the
board now travels on the standard input of a shell there instead of being quoted into an
argument; an address or options that carry a command are refused; and `look` now asks whether
the board reaches the laptop before gigabytes are copied.

### Tried and not built: a second look that ends in a verdict

On the 51 tasks of a bank already seen where the tissue had taken one answer among several,
every cell was asked to check every answer and say yes or no (report, section 23.19). Taking
the answer most cells said yes to gives 33 right against the 31 of the tissue as it ran, with
44 within reach: inside the noise, **not built**. What it showed instead: of three cells, one
tells a right answer from a wrong one (yes to 31 of 52 right and to 9 of 76 wrong), one says
yes to nearly everything and one no to nearly everything — so a cell would have to be
*measured as a checker* before its verdict is given any weight, and the tissue keeps no such
record today.

The one rule that looked better there — the careful cell alone may overrule the best cell's
answer — was then fixed and put to two other banks, with what would decide written first:
four tasks gained and two lost over 71. **Not built either.**

## [4.10.1] - 2026-11-24

Release decision: [ADR 0285](docs/adr/0285-release-decision-v104-a-patch-for-the-guide-rehearsed-before-the-second-machine.md).

### The guide for the second machine, rehearsed on one

The guide was followed on one machine — a "laptop" of two cells, a "board" that was a second
node with its own models folder and a model of a third family, one token, a seed — and the
tissue asked a bank with the measuring script. Two things the day would have stopped on:

- **`hecate-node --version`** did not exist, and the guide has it as the first thing to see on
  the board: the binary answered "unknown subcommand". It prints the version and what the
  binary was built for (`hecate-node 4.10.1 (aarch64-linux)`), with a test that runs the
  binary.
- **`scripts/measure-coverage.py` carried no token**: on two machines started with one, every
  request of a run would have come back 401. `--token`, or `HECATE_TOKEN`.

Everything else went as written (the guide says what). And for the day itself:

- **What will be measured is written before the machine is there** (report, section 23.18):
  the tissue with and without the board on a bank never asked
  (`examples/bank-verifiable-test-14.json`), with what is predicted and what refutes it.
- **Which model the board carries, and why**: one of a family the laptop does not have.

## [4.10.0] - 2026-11-24

Release decision: [ADR 0284](docs/adr/0284-release-decision-v104-a-minor-for-goose-where-it-is-faster-and-a-node-that-comes-back.md).

### The vision's point 10, put to the binary

"Adding a cell cannot make the tissue worse." The tissue of nine local cells was asked a bank
never asked before, whole and without each of its seven cells that write text, each tissue
started from nothing (report, sections 23.14 and 23.17; the nine runs are in
`examples/tissue-runs/point-10-bank-13-*.json`).

- **The prediction held**: for none of the seven cells is the whole tissue below the tissue
  without it (sign test over the tasks answered differently, p < 0,05).
- **Two runs of the same whole tissue differ by eight tasks** (121 and 123 of 160). Five of the
  seven cells move the count no more than that: they have not been shown to add anything.
- **The two general cells are what the tissue stands on**: 110 without the first, 112 without
  the second (five of the nine lost are of code).
- **Two faults seen, neither corrected here.** Without its first general cell the tissue that
  is left is of one family and answered with a single answer in hand on 117 of 160 tasks. And
  the cell on the NPU never proposed in the whole tissue, which takes a third longer for
  having it (2 045 s against 1 457 s) with the same right answers.

### Before the second machine: what two outside models said would break

Two outside models were each asked, alone and without being told what the project thought,
what would go wrong the day a Jetson is switched on and the guide is followed. Both put first
that **the ARM64 binary has never been executed**, then that the model would be misplaced or
the board run out of memory, then that the guide's own order failed. Done, without a board:

- **An engine that does not come up says why.** The engine of a text cell wrote to nowhere:
  when it exited while loading — an option it does not know, no memory for the model — the
  node could only say "run it by hand". What it writes is now kept beside its record, one run
  at a time, and the last twelve lines are in the message, with the two options that usually
  cure it (`--draft none`, `--engine-slots 1`). Tried through the binary with a model file
  that is not one: the message carries the engine's `invalid magic characters … expected
  'GGUF'`.
- **The line that says an engine was started again names it** (its binary and its record,
  which carries the name of the cell). It gave a port: seen in the last run of the report's
  section 23.17, where one engine of nine was started again and nothing kept says which.
- **A Jetson is read as a Jetson first.** `nvidia-smi` was asked before the board's own file
  was looked for; a board whose `nvidia-smi` prints a number would have been taken for a card
  with memory of its own and its model placed by a figure that is not one. The file decides
  now, and **`--accelerator shared|none|auto`** on `up` and `check` says it by hand.
- **The build reads what the binary asks of the board's system**: its loader and the newest C
  library among the symbols it needs (2.30 today). With zig the build is told 2.31 — Ubuntu
  20.04 and after — and the script fails on a binary that asks for more
  (`HECATE_GLIBC_MAX` to change it).
- **The guide** ([second-node.md](docs/operations/second-node.md)): the laptop's cell is
  started before the board is asked to check it; the board's engine is built from the commit
  the laptop's was, with two jobs; the first start is with no draft model and one slot; a
  table of what to do if the binary does not start; how to see that the engine uses the GPU.

**Still true: nothing has run on ARM64 or on Linux.** This machine has nothing that executes
either, and the project runs no gates in the cloud. Reading the binary removes one way of not
starting; it is not a run.

### Goose only where it is the faster one

The holder's rule, said on 2026-11-23: parts of the program go to Goose where that is faster,
and where it is slower they do not. Each part was timed with everything it takes — the start
of a process, the load of a library, the hand-over to a thread:

| | as it was | in Goose | what is done |
| --- | --- | --- | --- |
| reading a run of the test (3 250 rows), the whole process | Python, 238 ms | 10 ms | Goose |
| merging three adapters (659 462 values) in a process of its own | Python with torch, 1 652 ms, nearly all of it loading torch | 21 ms | Goose |
| the same inside a cell that has torch loaded, having just trained | 12 ms | 21 ms | **torch**: the program is used only where torch is not loaded |
| the rules of a round inside the node | Rust, 4,6 µs a reading | 12,2 µs through the kernel's thread | **Rust**: the kernel is off unless `HECATE_GOOSE=on` |

So the kernel written in Goose, which had been on by default since 4.7.0 because it was asked
for, **is now off by default on every machine**. It stays in the binary, compared with the
rules in Rust by the tests and by `hecate-node goose`, for whoever wants to turn it on. Nothing
else was found that Goose would make faster: the node's time is spent waiting for engines, and
the cells written in Python spend theirs inside torch and OpenVINO; the one slow script of the
gates (34 s) spends it in `cargo` and `pytest`.

### More of the program in Goose: a reader of runs, and a whole round judged in one call

The holder said that hardly anything was written in Goose. Two outside auditors, asked apart,
agreed on what is worth writing in it (report §23.15): a program that stands alone and does a
whole job, and, in the node, nothing smaller than a whole round.

- **`goose/read_run.goose`, a program that stands alone** (`bash scripts/read-run.sh <run>`):
  it reads a run of the test of coverage and counts it again by itself — every arm in every
  kind of work, the best cell, the tissue against it task by task with the exact sign test,
  what some cell had, what the tissue got right that no cell did, how the tissue arrived and
  what some cell had on each path. `--check` compares its count with the summary the file
  carries; `--against` puts the tissue of one run against the tissue of another, task by task,
  which is what the test of the vision's point 10 needs. On the three stored runs it agrees
  with the summary the measuring script computed. The runs from here on are read with it.
- **`goose/merge_adapters.goose`, the merging of what the cells learnt**: the adapters of
  several cells averaged tensor by tensor into one. Compared with the merge the learning cells
  did with torch on three generated adapters of 94 tensors and 659 462 values: the same
  values, bit for bit. `scripts/federated-adapters.py` merges with it where torch is not
  loaded yet, and with torch where it is (the figures are in the entry above).
- **The kernel judges a round in one call** (`hecate_judge`): the grouping of the answers, the
  independent voices behind each group, whether one is settled and whether the cells still to
  answer could change it. It also says, for every answer of a round, which ones say their cell
  does not know (`hecate_shrugs`) and where every reply concludes (`hecate_conclusions`), and
  it now reads the punctuation of typography instead of declining a text for a curly quote.
  The node asks for the judgement of a round once where it asked for the grouping and for the
  voices several times. Compared with the rules written in Rust on 4 000 generated rounds:
  7 068 readings the kernel made, none different (4 932 it declined, a text it does not
  read). **It is still slower through its thread**: 12,2 µs a reading against 4,6 µs by the
  rules in Rust, and 16,5 µs against 14,3 µs to group six answers, where it had been 49
  against 27. The hand-over to its thread is what is left of the difference; a question
  takes seconds of generation.
- **The kernel is not taken at its word.** When it starts it is asked questions whose answers
  are known, and it is left aside for the life of the process if one comes back different
  (`/health` → `goose.state`). The comparison with the rules written in Rust on generated
  rounds is a function of the library, and **`hecate-node goose`** runs it on the machine the
  binary is on.
- **It is built for 64-bit Linux too, x86 and ARM**: its C compiles for them and had never
  been run, and `hecate-node goose` is how it is tried on such a machine.

### A cell whose engine is written in Python is started again when it falls

Read from the stored runs: the six masks the segmentation cell "failed" in the run of thirteen
cells were not answers of the model. It got the first six right and every request after that
came back with an error in hundredths of a second: its engine had stopped in the middle of the
run. On 2026-11-23 the engine of the cell on the neural processor stopped the same way, while
the tissue was being taught, and stayed stopped for the whole run. The watch `up` keeps on an
engine only watched the engine of a text cell. It now watches the handlers sidecar and the
engine of the neural processor as well — an engine that has exited, or that no longer accepts
a connection, is started again — and what such an engine writes when it fails is kept in a
file beside its record instead of going nowhere, so that the next time the reason can be read.

### The tissue says what it is doing while it does it

A tissue of several cells compares their answers whole, so nothing of the answer can be sent
before it is taken, and a caller that asked for a stream waited in silence. It now receives, as
events of the same stream with an empty `delta`, what the tissue is doing: which cells were
asked, each one as it answers and whether it had an answer, when the cells look again and when
one composes (`hecate.progress`). A client that reads only the text sees none of it;
`hecate-node ask` prints the steps beside the answer. **They are not the answer**: the text
still arrives in one piece, and `hecate.incremental` still says so.

### A node that was lost and comes back is asked again

Two outside auditors asked, before a second machine joins, for what that day will ask of the
binary: two nodes that name each other, the tissue asked at either door, one node stopped while
it answers a question of the other, and started again where it was
(`two_nodes_faults.rs`, two real nodes on one machine).

- Asked at either door, both cells propose. **Held.**
- A node stopped in the middle of answering does not take the answer with it: the one that is
  left answers by itself. **Held.**
- **A node that came back was never asked again. Found, and corrected.** A cell that fails
  three times is set aside to the end of the reserve and "comes back the first time it
  answers"; in a tissue of two nodes nobody calls the reserve, so it was never asked and never
  answered. Ninety seconds after it was started again the node that had stayed still answered
  alone, and would have for as long as it ran. Now a cell that is down and answers its health
  — which every cell reads from the others every thirty seconds — is given one more chance: it
  is asked again, and one more failure sets it aside again, so a node that is alive and whose
  engine is not costs one question and not three. The same test: red before, green after, the
  node back in the tissue within the half minute.

What two machines do to this — a network that loses and delays — is still to be seen on two
machines.

### Every cell is asked at once for what it learnt

A cell read from the others what they had learnt of the tissue one after another, and a cell
that was gone held the rest for the three seconds it was waited for (the audit's finding 11).
They are asked at once.

### More of the surface in English

Thirty-six errors and log lines of the node that were still in Spanish. The errors of the
other crates, some flags and several keys of the JSON are still to do.

### A cell on the processor leaves the accelerator's memory alone

`up` places a model on the processor when it does not fit in the share of the accelerator it
may take, and started its engine with no layer offloaded. That is not the same as nothing on
the accelerator: measured on a machine with 6 GiB of video memory, such an engine still took
164 MiB of it, and a vision cell 1 082 MiB, because its projector is loaded there whatever
the layers are. Nine local cells filled the memory the placement had left free. On a machine
whose accelerator has memory of its own, an engine placed on the processor is now told
`--device none`, and `--no-mmproj-offload` when it has a projector: 0 MiB in the same
measurement. A machine whose accelerator shares the system memory (a Jetson) and a cell placed
on the accelerator are started as before. The run of report §23.12 had been started without
this and was stopped during the teaching, before any task of its bank was asked; it is run
again with it.

### A declared specialist does not silence a better cell of its family

Read on the bank of report §23.11: a question of code went to the cell that declares itself a
specialist of code (4 of 20 alone) and the cell of the same family that gets 18 was held as
its duplicate, so the tissue had 12. A specialist that has not proven itself in its niche no
longer silences a sibling whose record is clearly better: both are asked, and they are one
voice. A proven specialist still answers alone. **Measured through the binary on a bank not
looked at** (report §23.12 written before, §23.13 the result): on the 20 tasks of code the
tissue has 13 and its best cell of code 13, where it had been six under; on the 160 tasks 131
against 132, eight tasks only the tissue had and nine only the cell. The three predictions
held. It is not above its best cell: three banks, three times level. The run was of eight live
cells and a dead one — the engine of the cell on the neural processor stopped during the
teaching and nothing started it again.

### An action cell has run

The vision's point 9 names action among the types of cell, and none had ever run: the model the
handler names (`openvla/openvla-7b`) needs libraries older than the project's. It was run on
2026-11-23 in a Python environment of its own, apart from the project's, on the processor
(report §26). Asked as a tissue at the door of a cell that only writes text, with a picture and
wanting an action, the tissue handed the question to the action cell alone and returned its
seven numbers, ten seconds an action; a question in text stayed with the text cell. Every type
the vision names has now run as a cell. **Nothing says the action is right**: there is no bank
of actions, no robot and no simulator. No code of the project changed for it.

## [4.9.0] - 2026-11-23

### The tissue waits for its better cell: measured on a bank not looked at

Nine local cells, 160 tasks in text of a new bank (`bank-verifiable-test-11.json`), with what
was predicted written before (report §23.10, §23.11). **No answer in text is the vision cell's
alone** (seven were), and **the tissue has 133 of 160 against the 130 of its best cell** (it had
122 against 129): eight tasks only the tissue has, five only the best cell, which the test
cannot tell apart. It is a tissue that no longer does worse than its best cell on text, not one
above it. In code it is six under the best cell of code: the declared specialist of code speaks
for its family and is the weaker of that family's two cells. Not changed in this release.

### A named model leaves room on the machine

A model the operator names is served beyond the cell's share of the memory, and that meant
"whatever is free": six engines with named models took the video memory of one machine to
94 %. That machine restarted without warning five times in three days, with hardware and
graphics-driver errors in its system log, each time under that load; the engine stall of
report §23.7 is most likely that. A named model now goes to the accelerator only if it leaves a
gigabyte of it free, and is started only if it leaves four of the system memory free. **The
second cell of a machine may now run on the processor where it ran on the accelerator.**

### A cell of the tissue starts no worker of the tensor pipeline; what an outside auditor corrected

**The vision's point 3.** Every node started, beside its door, the worker of the design of
earlier phases — one model split in layers across machines — on a port of its own. A node now
starts it only when it is told something of a pipeline (`--layers`, `--data-plane`, `--route`
or `--transport`); a cell started with `up` or with a plain `serve` is a cell and nothing else.
A test with a real node: its door answers and nothing listens for tensors.

**The vision's points 2 and 4: a cell gives way to whoever is using its machine.** A cell gave
way only when its own model was asked at its own door; somebody compiling or editing video on
the machine was not seen. The guardian of the host could not be the answer: it reads the load
of the whole machine, the cell's own engine included, and a cell that works would give way to
itself. A cell now reads, every two seconds, the share of the processor taken by processes
**other than the tissue's own** (its nodes and its engines); above 0,30 twice in a row, the
tissue is given one answer at a time, as when the owner asks the cell itself
(`--yield-to-host <share|off>`; `/health` → `host`). Seen on a real node: 0,14 with the machine
at rest and not giving way; 0,56 with eight other processes working and giving way; back
half a minute after they stop. What is not read is the accelerator: somebody using only that is
not seen.

**The tissue holds on for the cell with the better record.** Read in the answers of the test
on the nine local cells: the tissue waited for the others a few times what the *first* cell to
answer took, and at least ten seconds. A vision cell that is right on one question in five
answered a question in text in a second; the two cells that are right on four in five were busy
and took longer; ten seconds later the tissue returned the vision cell's answer, alone — seven
times, six of them wrong. The patience rewarded the fastest cell, and the fastest was the
worst. An answer no longer starts that wait while a cell with a clearly better record (ten
points) has not answered; the tissue holds on for it three times the least wait and then goes
on with what it has. A test with a cell that is always right and slow and one that is always
wrong and at once: it failed before and passes now. **What it does on real cells has not been
measured**, and it cannot be on the bank that showed it.

**The help and the log lines an operator sees are in English.** The whole of `--help`, which now
says which commands and options belong to the single-expert path and to the tensor pipeline of
earlier phases, and thirty-one log lines of the start-up and of the path of a request. What is
still in Spanish: the notes a reply carries (`routing_note`), some errors of the command line,
and the keys `referencia`, `es_revision` and `confianza`, which tests and other programs read.

**The code of the older design: set out for the holder to decide** (ADR 0282, proposed). The
pieces no request to the tissue reaches are not three loose modules but one older design, a
model split in layers across machines: what it is, what the tissue takes from it, and the three
options — keep, retire, set apart. Nothing is decided and nothing was removed.

**Corrections to how the test of 4.8.0 and 4.8.1 is to be read** (report §23.8), from an outside
audit of them: the comparison of the tissue of thirteen cells with the one of nine **is not a
test of the vision's point 10** — two tissues in two runs, one with a cell that failed — and
point 10 is still untested; "level with the best cell" said too much — in no kind is the tissue
above its best cell and in three it is a few tasks under; the figure 0,867 counts kinds of work
covered, partly by remote services, and is not a larger AI. The auditor calls the Goose kernel,
on by default and slower, a drift: whether it stays on is the holder's decision.

## [4.8.1] - 2026-11-22

### An engine that stops generating is started again, and the test on the nine local cells

**The watch on the engine.** With nine cells on one machine two engines stopped generating at
the same instant: each still answered its health check and returned nothing, and every question
to those cells waited two minutes and failed for as long as the node ran. `up` now watches the
slots of the engine it started; an engine that exits, stops answering, or keeps a slot on one
task for two minutes without a token further is started again with what it ran with
(`--engine-watch off` turns it off). What hangs an engine was not found; a caller that leaves
while it generates does not.

**The test of the tissue on the nine local cells** (report §23.7,
`examples/tissue-runs/coverage-9-local-cells.json`). The same 250 tasks, no remote cell: the
tissue does the six kinds of work, **0,870** of it counted by kinds against 0,261 of its best
cell, each kind level with the cell that does it best. **On text it is not better than its best
cell** — 108 against 114 in reasoning, 14 against 16 in code — while some cell had the right
answer in 137 and 19: it caught nothing of what its cells know between them. The vision's point
10, from the two runs: the tissue of thirteen cells is above the one of nine on text, level on
pictures, vectors and facts, and **below on masks**, where the segmentation cell failed six of
twelve in the larger run.

What the two runs say together: the tissue is superior to its cells **by sum** — it does what no
cell alone does — and nothing shows it superior **by interstice**. The rule that takes an answer
when cells disagree is the next work, on another bank.

## [4.8.0] - 2026-11-22

### The test of the tissue, run

Thirteen cells of thirteen models and six types, started with one command; 250 tasks of six
kinds of work never asked before, each asked of every cell alone and of the tissue as `hecate`
(report §23.6, `examples/tissue-runs/coverage-13-cells.json`). What was written beforehand held:
every cell alone leaves kinds of work undone (the best does 0,333 of the work counted by kinds),
**the tissue does all six (0,867)**, each level with the cell that does that kind best — 137 of
140 in reasoning against 140, 20 of 20 in code, the 30 pictures, the 6 masks and the 6 vectors
of the only cell that can do each, 32 of the 33 facts one small cell had learnt.

And what it did not show: **in no kind did the tissue get right a task its best cell got
wrong** — it is superiority by sum, not by interstice; on text its answers were those of a
remote model 151 times of 160; and **the same test on the nine local cells has no result**: two
engines sharing the accelerator stopped generating seven minutes in, the run was stopped, and
nothing in the node notices an engine that answers its health check and generates nothing.

### After the technical audit of 2026-11-22

The holder asked for an audit of alignment, of efficiency, of recent technology and of what can
be written in Goose, and for its findings to be applied. The audit is
[`docs/audit/technical-audit-2026-11-22.md`](docs/audit/technical-audit-2026-11-22.md). What
changed in the binary because of it:

**Where the time went** (the tissue paid for generations nobody read, and waited):

- A cell the tissue stops waiting for is told to stop, by the id it was asked under. It used to
  go on generating to the end. `tissue.released` counts them.
- The rounds after the first, and the reconciliation, wait for a slow cell a few times what the
  first cell took, as the first round already did.
- A cell that has not answered counts as a new voice only if its family has not spoken.
- On a disagreement nothing settles, one cell of each family not yet heard is asked first, and
  the rest only if that did not settle it. They were all asked at once.
- In a reconciliation one cell of each family looks again, not every cell.
- A proposal for the tissue no longer waits for the quality judge, whose score the tissue never
  read.

**Alignment with the vision:**

- *Point 5.* Asked for no model, **any** node answers as a tissue. A node started with `serve`
  had the tissue off and sent `hecate` to the single-expert router; only `up` turned it on.
  `--tissue off` is the old behaviour.
- *Point 10.* A cell nobody has checked, added to a tissue whose cells have a record, proposes
  and is examined like any other, and does not count as a voice that settles a disagreement
  until it has a record. It could make a wrong majority of two families by siding with a wrong
  answer.
- *Point 7.* `--link lora`: a question between two cells crosses in datagrams of 255 bytes, each
  acknowledged. A test with two real nodes; the medium is a local socket.
- *Point 3.* A cell is no longer asked to declare `--layers` of a pipeline it does not run.
- The layer that reads a request answers its errors in English.

**Goose.** The grouping of the answers of a question is written in Goose
(`crates/core/hecate-goose`), checked against the rule in Rust on 7 806 generated pairs. Its C
is kept in the tree; it is built in on 64-bit Windows. Grouping six answers takes 27
microseconds by the rule in Rust and 49 through the kernel, whose own work is a fraction of a
microsecond: a Goose program is called from one thread, and handing it the work costs more than
the work. `HECATE_GOOSE=off` turns it off.

**A defect of 4.7.0, found and closed.** 4.7.0 kept the connections to engines under TLS and
read a reply in chunks "until the peer closes"; on a kept connection the peer does not close.
Every cell that is a remote service answering in chunks stopped answering: its replies arrived
whole and the node waited for its deadline. The tests of 4.7.0 used a service that declares a
length. It was seen the first time the thirteen cells were asked together; a reply in chunks now
ends at its last chunk, with a test of a service that answers in chunks and keeps the
connection. Against the three real services, sixteen questions each then cost one or two
handshakes.

**Measured and left as it was.** The engine's flags for threads, polling and priority, with two
engines sharing this machine's processor: nothing that can be told from the noise between
rounds (the table is in the audit). `up` passes what it passed.

**Not done, and why:** the guardian of the host stays off under `up` — it reads the load of the
whole host, its own engine included, and would make a cell give way to itself; the worker of the
tensor pipeline still starts in every node; the help of `serve` and most logs are still in
Spanish; a tissue answer is not streamed; `--review`, `--evaluate-quality`, `--skill-aggregate`,
`jev`, `swarm_route` and the epsilon exploration wait for the holder's word.

## [4.7.0] - 2026-11-21

### Between cells: one handshake, a gossip a TLS peer hears, a door in modules

More of the audit of 2026-11-19, none of it measured for speed: what is stated is what the tests
show.

- **A connection under TLS is kept.** The door served one request on a TLS connection and closed
  it, and every request between two cells that speak TLS, and every question to a cell that is a
  service far away, paid a handshake. The door now serves request after request on a TLS
  connection as it did on a plain one; the client of the peers and the client of the engines keep
  their TLS connections and ask once more, on a new one, when a kept one had been closed. In
  `/health`: `peer_connections` and `engine_connections` (handshakes made, requests that needed
  none). Twenty forwards to a TLS peer: at most four handshakes, where there were twenty; three
  questions to a service under TLS: one.
- **A peer that serves TLS hears the gossip.** An announcement went to one peer after another, as
  plain HTTP: a peer behind TLS answered that it speaks TLS and never took it, and one peer that
  did not answer held the round. It now goes to every chosen peer at once through the client of
  the peers. `/health` says how many announcements were sent and how many were taken (`gossip`).
- **A model that takes long to load holds nobody.** The handlers sidecar guarded everything with
  one lock: while a model loaded, `/health` and the requests of the other types waited. Each type
  has its own; `/health` says `cargando`.
- **The door is no longer one file.** `ingress.rs` held 7 586 lines; forwarding, gossip, review,
  vitals, the HTTP of the door, the chat door and the records of the peers are modules of their
  own and it holds 4 383. `serve()` was 1 022 lines and is 575. Code moved as it was.

Examined and left as it was: `Explorador`, the epsilon exploration of `expert_profile`. Routing
already explores by sampling the record of each peer, and the tissue learns only from answers
that are checked, for which every cell is asked anyway; nothing was found for it to decide.

### An answer can be cut where the caller says

From the audit of 2026-11-19: a request to the engine carried no `stop`. The chat door now reads
the standard's `stop` (one text or a list); it travels with the request between cells and reaches
the engine, local or remote. A caller that wants one line no longer pays for everything the model
goes on to write. Without it nothing changes.

### Code no request reached is being connected: a conversation keeps its cell

The audit of 2026-11-19 listed modules no request reached, and the holder's word is that there
is to be no dead code. The first one connected is `session_hash`: a request may say which
conversation it belongs to (`session`, the `user` of the chat door), and a family of several
equal cells then answers that conversation with the same cell, the one `SessionRouter` gives it,
so that the cell finds the conversation already in its engine. Taking a cell away moves only the
conversations it had. Without a conversation nothing changes.

The second is `isotonic`. `--tissue-calibration <file>` gives a node a curve, fitted on checked
answers, from a cell's raw confidence to its probability of being wrong. A cell asked alone then
doubts an answer the curve holds more likely wrong than right, however sure it sounds, and the
cells that were held are asked. Without a curve nothing changes.

Connected since, each with its test: `expert_catalog` (the tissue's catalogue lists its cells as
experts, by niche); `hybrid_policy` (the doubt of a cell uses the cascade's own rule; the reply
says the tokens of every answer asked for; the catalogue names the least costly cell among the
best); `CellFailover` (a cell that failed three times in a row is asked last until it answers);
`fallback_policy` (in a disagreement the best cell is left for another only with head-to-head
evidence); `dimension_posteriors` (each cell's worth by dimension of the question, in the
catalogue); `latency_predictor`, `silicon_blocks`, `operator_split` and `backend_selector`
(`hecate-node profile --models-dir` says what each model would do on the machine before it is
loaded, and which engine the machine would be given); `moe_sharding` (the plan of a MoE over
nodes is audited).

And the transports. `--link <wifi|bluetooth|mobile>` opens the door of a cell over that kind of
link too, and `--prefer-link <kind>` asks through it the peers that listen there: a question
between two cells crosses cut into the pieces the link carries —fourteen bytes at a time over
Bluetooth— and comes back whole. Three tests with two real nodes. The medium is a local socket,
not a radio, and `/health` says so.

And the cell bus. Its board —the last state of every cell and the hypotheses announced— was one a
process. A node now publishes its board in `/health` and takes what its peers publish, the newer
state of a cell over the older: what one door's bus knows of a cell is known at the others. A
test with two real nodes.

### The record of a cell is kept by kind of question

Read from two published runs (banks 8 and 9, nothing new asked): the best single cell answered
167 and 164 of 200, the best cell of each kind of question summed 172 and 173, some cell 190 and
190, and the tissue 165 and 163 — below the best cell of the kind in ordering, sequences and
number theory. One cell of the pool was the best at ordering, sequences and strings, another at
tracing code, number theory and units of time, and the tissue kept one figure a cell.

It now keeps the record by kind as well. A question has a general kind when it uses two of the
words that describe one (arithmetic, sequence, number theory, strings, ordering, code, time,
story); a checked answer counts for the cell on that kind; and a cell checked enough on a kind is
weighed, on a question of that kind, by its record there. No question is kept: what is recorded
is how often a cell was right on a kind. A test with two cells, each right on one kind and wrong
on the other: the tissue believes each where it is strong. **What it does with real cells has not
been measured.**

## [4.6.0] - 2026-11-21

### The cells exchange adapters by themselves

The vision's point 13 without a script in the middle. `hecate-node up --learn <its own file>`
starts beside the cell a process that trains an adapter on that file and on nothing else; the
node serves the adapter of the cell's last round and fetches its peers'; the process averages
them, and `up` starts the engine again with the result, round after round, each cell waiting for
its peers to publish the round it is in. Two cells started with one command, twenty rounds: each
knows 22 of the 24 facts of the other, which it was never given, and 22 of its own (report
§24.7).

## [4.5.0] - 2026-11-21

### The API answers its errors in English

The messages a caller of a node gets back when something is wrong —a missing prompt, a body that
is not JSON, a token that does not match, a peer that could not be reached— were in Spanish in a
product published in English. They are in English, with the tests that quote them.

### A node's own AI while the tissue uses the node: measured, and the cell gives way

The vision's point 4 had never been measured. With four callers of the tissue, an answer of a
node's own model took 12,7 times as long: the engine divides the accelerator evenly among the
answers it is generating. Keeping a slot of the engine apart changed nothing. A cell now gives
the tissue one answer at a time while its own model is being asked at its own door, and
everything the rest of the time (`--tissue-slots <n>` fixes the number): 3,9 times instead of
12,7, with the tissue answering a third as much while the node is in use. It is still over the
three written beforehand, on one machine with two cells on one accelerator (report §25).

### Two outside auditors read the protocol and the day's work before the test is run

`deepseek-flash` and `kimi-k3.1-pro`, given the vision's sixteen points, agree: a test of coverage
is not the test of superiority and both must be reported side by side; nothing that can be
measured is inferred; the margin is called a margin; what answered is published with what was
answered; the cells reached over a network are marked. They name the lexical rule that tells a
niche as the one most likely to be wrong, and their check is adopted. Report §23.4.

### Writing an adapter into the weights: tried, measured, not adopted

A cell that carries an adapter generates 180 tokens a second on the accelerator where the same
model generates 224, and 31 against 57 on the processor. Writing the adapter into the weights
with the engine's own tool made the cell slower (141 and 21), because those weights are left
unquantized; quantizing them again made it forget what it learnt (13 of 48 facts, from 46).
`up --adapter` is unchanged (report §24.5).

### Not knowing is not a vote

Seen with thirteen cells: asked a fact only one cell had learnt, the others answered "it is not
specified in the question" and "Unknown"; two model families agreeing on not knowing counted as
two voices behind one answer and outvoted the cell that knew. A cell that says it does not know
now stands aside: it is recorded as wrong when the answer is known, and has no voice in what the
tissue returns, unless every cell says the same.

### A specialist says what its niche covers, and the tissue knows a question of it by those words

A list of keywords knows three kinds of question and cannot know a niche somebody made up.
`--niche-covers "<words>"` lets a specialist say what its niche covers; the cell publishes it and
its peers learn it. A question that uses two of those words is of that niche, at no cost and the
same every time; the catalogue then records how the specialist does on it. Tried with thirteen
cells and the cell that carries the adapter of the facts the tissue learnt
(`specialist:plant`, "the access codes of depots, the pressures of valves and the stops of
routes"): taught with twelve checked facts, the tissue answered twelve others right, twelve of
twelve, by that cell alone in eleven. Before, the same questions went to the code specialist or
to every generalist, and came back wrong.

### A specialist answers alone only once its answers in its niche were checked

Seen with thirteen cells: "what is the access code of depot …" was taken for a question about
code by its words and given to the code specialist alone, which answered `12345`. A niche that is
declared is a claim, and the kind of a question can be mistaken. A specialist of the niche is
still always asked; it is left alone with the question only when enough of its answers to that
kind of question were checked against a reference (`Cell::proven`). Until then one cell of every
other model family proposes beside it.

### Every cell of a machine, with one command

`hecate-node up --cells <file>` starts every cell a file names, one after the other, as one
tissue: text models, a vision model, a model on the neural processor, models behind the handlers,
and cells whose model is reached over a network. Each gets its name, a door and a worker port of
its own and the address of the first; what is typed after `--cells <file>` goes to all of them;
`Ctrl-C` stops them all. Nothing about a service is written in the program: its address, the name
of its model and the name of the variable that holds its key are in the file
(`docs/operations/cells-file.md`). Tried on this machine with thirteen cells: nine local, of six
types, and four reached over a network.

### The test of the tissue is aimed at what the tissue is for

The protocol of report §23.2 put the tissue against each cell on tasks of one kind. The holder
said on 2026-11-21 that it was aimed at the wrong thing, and it is withdrawn before any of it was
run. §23.3 replaces it: six kinds of work (reasoning, code, pictures, masks, vectors, facts only
the tissue learnt), nine cells of six types, every cell alone on everything and the tissue asked
as one AI. What can fail is that the tissue has a hole: a kind of work in which it does not get
what the cell that does it best gets alone.

### A remote model that thinks before it answers is given the room it needs

The tissue is agnostic to the type of model (the vision's points 1 and 9). `kimi-k2.6`, asked for
512 tokens, spent all of them thinking on one question in three and returned nothing; the cell
counted as failed. A remote cell whose model said nothing after using its room is now asked once
more with four times the room, and is given it from then on. Seen with the service itself: 16 of
16 development tasks answered where 10 were before.

### A cell on the neural processor

The vision's point 2. `hecate-node check` says when the machine has a neural processor the
engine of a text cell does not use. `scripts/npu-cell.py` is a small engine that does: it loads a
model in OpenVINO form on the NPU, the integrated GPU or the CPU and answers in the chat dialect,
so that a node takes it as any remote engine. On this machine `phi-3.5-mini` on Intel AI Boost
loaded in 30 seconds the first time and 5 afterwards, and answered through a node as a cell of its
own in 4,5 seconds. `hecate-node up --cell npu --model <dir>` starts that cell with one command
(`--device GPU.0` or `CPU` for another device).

### The tissue publishes a catalogue of its cells and what was measured of each

The vision's point 12. `GET /v1/tissue/catalogue` and `hecate-node tissue --catalogue`: every cell
a node reaches, whatever its model and type, with its family, its role, what it reads, how many
of its checked answers were right overall and by kind of question, and for every kind the cell
that has been right most often. It is read from answers that were checked against a reference and
from nothing a cell says of itself.

### Federated adapters on a real model

The vision's point 13. `scripts/federated-adapters.py`: every cell trains a low-rank adapter over
`Qwen2.5-0.5B-Instruct` on its own data and no other file, the adapters are averaged by a step
that reads no data, round after round, and the result is written in the form the engine loads.
`hecate-node up --adapter <file>` starts a cell with it. Measured through four cells started with
`up` (report §24): with no adapter a cell knows none of the 48 invented facts; a cell that learnt
alone knows 20 of its 24 and none of the other's; the cell with the merged adapter knows 13 of one
cell's and 6 of the other's: the prediction of at least 12 of each was not held. Merging more
often —the same forty passes as twenty rounds of two— the merged cell knows **22 of 24 of each
cell's facts**, more than the cell that learnt them alone, having been given the data of neither.

### What two nodes say to each other crosses the network packed

The vision's point 15. A question, an answer and —when cells look again— every cell's working are
text, and between two nodes that text is now deflated: a node publishes in its `/health` that it
unpacks, a peer that read it packs any body over 512 bytes that comes out smaller, and the reply
comes back the same way. A node that never said it unpacks is sent everything as before, and one
that refuses a packed body is sent it whole and forgotten. `/health` counts what was packed and
the bytes before and after (`between_nodes`). In the test with two real nodes a question of 3 198
bytes crosses in less than a third.

### The claim that the tissue is above each of its cells, put to a test that can fail

Report §23 gathers what has been measured so far —in no run was the tissue shown above its best
cell, and in two it was shown below— and fixes, before anything is asked, the protocol of a test
of the claim: 400 unseen tasks, every cell alone twice, the tissue as the product starts it and
asking every cell, three pools (local, remote, mixed), a paired interval and an exact sign test
for the tissue against each cell, words fixed beforehand (*above*, *below*, *not told apart*), and
a published file of cases behind every figure. `scripts/tissue-against-cells.py` reads a run that
way.

A remote cell whose service fixes the temperature of its model is still a cell: the refusal is
learnt and the request goes again without it. The tissue's reply says what each distinct answer
was (`answers`) and what each cell concluded when it looked again (`looked_again`). The tests of
the ingress live in their own file: `ingress.rs` goes from 9 827 lines to 7 311.

### Is the record worth deferring to: asked through the binary

Two doors over the same cells, one that had first been asked 80 checked tasks and one that knew
nothing of its cells, on an unseen bank (report §22): 163 of 200 against 155, 16 gained and 8
lost, p = 0,15 — not refuted and not shown. The same warm-up that had put `qwen2.5-3b` five checks
ahead in §21 left the two strongest cells level this time: 80 checks cannot tell them apart. The
tissue that chooses is level with its best cell (163 against 164). In the 61 questions it had to
choose, some cell had the right answer in 57 and the tissue took it in 31.

The function that composes the tissue's answer is split into named parts (`synthesize`,
`reconcile`, `nobody_answers`, `least_busy`); what it does is unchanged.

## [4.4.1] - 2026-11-20

### Cells that disagree look again, and a working without its last line keeps its voice

`--tissue reconcile`: when the cells disagree and nothing settles it, each is shown what all of
them concluded and works the question out once more; if they then agree, that is the answer. A
long working that never wrote its final `Answer:` line now concludes on its last line, instead of
being compared whole with the other cells' answers and matching none. Measured on an unseen bank
through the binary (report §21): reconciling answered 165 of 200 against 149 without it (30 gained,
14 lost, p = 0,023), at 38 % more generations; of 27 disagreements reconciled, 19 were right. Every
earlier measurement had started its cells with the old Spanish instruction of `serve` and not as
`up` starts a cell; started as the product, `llama-3.2-3b` alone goes from 131 to 167, above the
tissue that chooses by record (149) and level with the one that reconciles: the tissue still
defers to a cell that is no longer its strongest, and that is the next defect to fix.

A cell started with `up` now reconciles by default. `hecate-node check` says when the machine is
running on its battery: the system then holds the processor back, and a measurement taken that way
ran a cell at 1,3 tokens a second where it gives 29 on mains.

### Weighing a disagreement by each cell's own sureness: tried, measured, withdrawn

Read over kept answers, taking the cell surer of its answer than it usually is settled a
disagreement between two cells better than deferring to the better record (147 against 135 per
200). Through the binary, on an unseen bank and four cells, it did nothing: 146 against 151 asking
every cell, 133 against 132 asking only what is needed (23 tasks gained and 27 lost in all). The
change was withdrawn, as its own pre-declared rule required. What the run found instead: when the
tissue has to choose between disagreeing voices it is right about half the time with either rule
(report §20).

## [4.4.0] - 2026-11-20

### A cell decodes speculatively when a small model of its series is beside it

The vision's point 15. `hecate-node up` looks for the smallest model of the same series as the
cell's (`qwen2.5-0.5b` for `qwen2.5-3b`) and starts the engine with it as a draft when it fits;
`--draft none` turns it off. Measured at the engine on 40 worked tasks: 75,6 tokens a second
against 68,9 for one caller and 204,3 against 170,1 for four, with eight drafted tokens in ten
accepted and as many right answers. The draft on the processor, with the model on the
accelerator, was slower than no draft (44,5), so the draft goes where the model goes.

### The tissue activates only the cells a question needs

The vision's point 12. A question in the niche of a specialist goes to that specialist, and the
generalists wait behind it; any other question goes to one cell of each model family, because two
cells of one family were trained alike and their agreement is one opinion said twice. The cells
held back are the first called when the cell that answered doubts, when the active cells cannot
settle it, or when one fails. A request that carries the right answer still examines every cell.
`--tissue-activate all` asks every cell that qualifies, as before; the reply counts `held_back`.
With `--tissue-classify cell` the tissue's fastest cell says what kind of question it is, among
the niches its specialists declare, for one generation; the reply says who decided (`niche_by`).
Measured on 200 tasks of an unseen bank over a varied pool (report §18): holding cells saved 16 %
of the generations and answered 130 against 138 (p = 0,24); a 0,5B cell agreed with the kind of
task less often than the keywords, so the keywords stay the default. The measurement found the
real bottleneck: the tissue decides by the role a cell declares and by three coarse kinds, not by
what each model was measured to do well — the code specialist was the weakest of three at code,
and the cell best at operations on strings was not asked for them.

### The holder's vision, in sixteen points, and R82 restored

`docs/vision.md` §1 is now the holder's vision, approved by him point by point on 2026-11-20:
HECATE adds local AIs together into a larger AI, the tissue, asked from any node while every node
keeps answering locally; it activates only the experts and models each question needs, learns with
federated adapters, and is superior by construction (R82: sum and interstice; how much of it shows
is measured). The milestones derive from those points. ADR 0274 records it, restores R82 as
ADR 0111 wrote it, and withdraws the rewording of ADR 0273, which had turned the objective into
"beat the best cell" without the holder's consent.

### The project is measured by what the binary does

An audit of rounds 86 to 103 found that eighteen rounds had moved the capacity figure by 0,05 and put
2 % of the lines they added into `crates/`. The holder asked for the project to be re-centred on its
objective ([ADR 0273](docs/adr/0273-the-project-is-measured-by-what-the-binary-does.md)). No version
is published by this entry: tagging is the holder's decision.

**Method.** R41 (hardware behind capacity ≥ 80 %, a figure the repository had measured as
unreachable) and R38 (+2,00 or no minor) are retired. R82 is rewritten: the superiority of the tissue
is a hypothesis, and a negative result is published as one. The push runs `scripts/gate.sh` (does
the product work?); `scripts/verify.sh` (do the documents tell the truth?) runs before a release
tag. Eight runnable milestones replace the capacity figure.

**The tissue can be asked.** Any node serves the standard chat API (`POST /v1/chat/completions`,
`GET /v1/models`, server-sent events); `"model": "hecate"` asks the tissue. `hecate-node ask` and
`hecate-node tissue` do it from a terminal.

**The tissue exists in the binary.** Roles (`specialist:<niche>`, `multipotential`, `reserve`) are
declared with `--role`, travel in every announcement and decide who is asked: a specialist answers
inside its niche, a reserve cell waits until a cell fails or the active ones cannot settle an
answer. Nothing caps the number of cells. Every recruited cell proposes; coinciding answers are one
answer; a group with two independent voices —one per model family— is taken as it is; otherwise the
tissue defers to the cell that has been right most often, or lets it compose with every candidate's
working in front of it. The reply says who proposed, how the answers grouped, how many voices stand
behind each and what it cost.

**Cells that do not write text.** A segmentation cell and a concept cell, each a real model
behind the handlers sidecar, answer through any node. The tissue is asked for the kind of answer
wanted (`"modalities": ["mask"]`, `hecate-node ask --want vector`) and finds the cell that
produces it; a cell declares what it answers by the type of its model. The picture a request
carries reaches the cell, and the mask or the vector comes back beside the sentence, under
`hecate.output` ([how](docs/operations/handler-cells.md),
[what was measured](docs/benchmarks/tissue-through-the-binary.md)). Getting there repaired four
defects no unit test saw: the adapter never sent the picture, the answer was dropped for its
description, the sidecar started as its own command crashed instead of answering `503`, and a
seeded peer lost its address to an mDNS announcement. The action cell has not been run.

**One command for any kind of cell.** `hecate-node up --cell segmentation|concept|action` starts
the sidecar and serves, as `up` does for a model file. A request that wants a mask or a vector goes
through recruitment whatever the node's mode, and stopping a cell stops its engine with the
processes it started.

**A busy tissue spreads its load.** Asked a question, a tissue put it to every cell that
qualified, so five cells served as many requests as one. With `--tissue-spread-after <n>`, beyond
`n` requests in hand each new one goes to one cell, in turn; the others replace it if it fails.
A request that carries the right answer still examines every cell. The reply and `/health` say
when it happened. Throughput on real engines has not been measured yet.

**One name for a node and one for its model.** A seed described a peer in the operator's words
—name, model, role, what it reads— and each was a second copy of something the peer knows about
itself: a model spelt another way was a model nobody served, a name that was not the peer's own a
second cell in every list. A seed is now an address (`--ingress-seed http://host:8080`). The cell
is asked who it is, until it answers, and what it says replaces what was written. A cell behind a
token says nothing to a cell that does not hold it.

**What the tissue knows travels between its cells.** What a tissue had learnt of its cells lived
in the one node that was asked the checked questions; asked through any other door, the same
tissue knew nothing. Every cell now reads, every 30 s, what the cells it can reach have learnt, and
keeps the record that holds more checked answers. Counts are never added, so a record that goes
round a tissue does not grow. It is the first state of the tissue that crosses the network; the
five-layer bus of `cableado.rs` still does not.

**Tokens as they are written.** The chat door spoke server-sent events and delivered the answer
in one piece: the time to the first token was the time to the whole answer. When one cell of the
node generates the answer, each piece is now sent when the engine writes it, from the engine's
socket to the caller's, and `hecate.incremental` says `true`. A tissue of several cells compares
whole answers before returning one, and says `false`. `hecate-node ask --stream` prints an answer that way from a terminal.

**A tissue does not answer at the speed of its slowest cell.** It waited for every cell it had
asked before looking at what they said, so one board ten times slower than the rest set the pace
of every answer. It now stops waiting when two model families have given the same answer and the
cells still to answer could not outnumber them even together; the reply says how many it did not
wait for, and they are counted as paid. A request that carries the right answer waits for all.
When two doors merge what they learnt, records with as many checked answers are ordered too, so
they end with the same one. Both came from an outside review of what two real machines would
break (DeepSeek, 2026-11-19).

**A peer that just answered is not asked whether it is alive.** Before every forward the node
opened a connection to the peer's `/health`, and then another for the request. Under sustained
load on one machine (`scripts/measure-load.py`, 20 000 forwarded requests from 32 callers, mock
engines) that gave 27 400 requests a minute, four `503` and a 95th percentile of 0,15 s. A peer
heard from in the last five seconds is now forwarded to directly: 166 000 a minute, no failure,
0,02 s.

**Cells keep the connection between them.** Every request from one cell to another opened a
connection and closed it; twenty thousand of them left 27 000 sockets waiting to be released,
which is how a machine runs out of ports. A cell now asks to keep the connection and the other
serves request after request on it: the same 22 000 forwarded requests arrive on 22 connections,
at 177 000 a minute. A kept connection with nothing on it does not hold one of the node's 32
turns, and one the peer closed in the meantime costs a new connection and nothing else.

**An engine that generates several answers at once, and says how many.** Measuring it showed
that the engine `up` started was already choosing four slots by itself and dividing among them
the context it was given: a cell started with 4 096 tokens of context gave each request 1 024,
and nobody had decided that. `up` now says the number (`--engine-slots`, four by default) and
gives each slot the whole context. With a real model and eight callers
(`scripts/measure-load.py --work`): one slot 70 requests a minute, four 150, eight 220.

**A cell shows it generates before it joins.** An engine that answers its health check has
loaded a model; it has not shown that it generates, nor how fast. `up` now makes one short
generation, says the speed, and says so when the cell is slow, which is how a board whose model
fell back to the processor is noticed on the day it is started and not a week later. Two machines
that run under the same name are told so instead of being merged into one cell.

**What the tissue is worth, measured.** Three results, each declared before it was run. A
replication on a fourth bank **refuted** that a tissue of three small cells beats its best cell
(142 of 200 against 146). A tissue of two small local cells with a remote model held in reserve
answers **192 of 200** where its best local cell answers 136, asking the remote model on 107 of
the 200 and six tasks below that model alone. And under eight callers, a tissue that asks every
cell serves what its slowest cell serves (41 requests a minute); one that is busy and gives each
question to the least busy cell serves 132 to 163. The outputs of every run are in
`examples/tissue-runs/`.

**A model is fitted with its context.** `up` judged whether a model fitted by the size of its
file. Two models of the same 2 GB took 2,6 and 3,9 GB with four engine slots, and the second left
no room on the accelerator for the next cell. `up` now reads the model's shape from the header of
its file, counts the context of every slot, and gives a cell the slots that fit inside its share
of the memory. Two 3-billion-parameter cells then share a 6 GB accelerator; a machine that runs
one cell alone is told to raise `--memory-share`.

**A machine is asked whether it is ready before a cell is started on it.** `up` does a dozen
things in a row and stops at the first that fails: on a board, the first day, that is a dozen
starts. `hecate-node check` takes the options of `up`, starts nothing and says a line for each
thing a cell needs: the accelerator, the engine, the model that would be served and how, the
doors, and whether the cells it is told about answer and say who they are. Each failure says
what to do.

**A cell killed under load costs time, not answers.** Two real cells, eight callers, 64
questions, one cell and its engine killed nine seconds in: 64 answers, all right, no failure seen
by a caller; the slowest took 10,8 s.

**A cell doubts when it is less sure than it usually is.** The fixed threshold of
`--tissue-doubt` fired once in 400 worked answers: each model uses its own stretch of the
confidence range. The tissue now keeps each cell's last confidences and treats as doubtful an
answer under the cell's own least sure 30 % (`--tissue-doubt-share`); in the kept answers those
were wrong twice as often as the rest, for both models. On a bank that had not been looked
at, with a strong cell in reserve, a busy tissue that does this answered 163 of 200 against 144
left alone (p = 0,0005), asking the remote cell on 17 % of the questions; all four predictions
written beforehand held. With only one other small cell to ask it gained nothing, so a second
opinion is now asked for only when two more voices are left. `/health` publishes what is low
for each cell.

**A cell that goes silent is not waited for a minute.** Through a relay that delays every byte
between two real cells, cuts 8 % of the replies and silences 4 % (`scripts/bad-network.py`), no
question was lost; what a bad network cost was time, because a silent cell does not fail and the
tissue waited for it. The others are now waited for three times as long as the first that
answered took, a cell asked alone three times its own usual pace, and then another is asked.
The slowest answer fell from 28,9 to 10,0 seconds.

**A review whose result is used.** The review of earlier rounds asked a second cell after
answering and threw away what it said. Now a cell that was asked alone and whose engine gives a
low confidence to what it wrote (`--tissue-doubt`, the median of the bank by default) is not left
alone: the cells that were held are asked before the tissue answers, and what they say enters the
answer by the same rules as any proposal. The old review stays behind `--review` and is not the
way forward.

**Pictures from the terminal, and a visual bank.** `hecate-node ask --image photo.png "…"` shows
a picture to the tissue. `scripts/measure-cells.py vision` generates pictures whose answer is one
computed word and compares a tissue of vision cells with its best cell: with two real vision
models of two families the tissue equals the best, 30 of 36, deferring on every disagreement to
the cell it had learnt to trust.

**The tissue learns its cells.** A request that carries the right answer (`referencia`) teaches the
tissue which of its cells to trust, per niche and overall. It is the only source of a cell's
competence. With `--tissue-memory <file>` what was learnt is kept between runs
(`hecate-node up` keeps it under `~/.hecate/`); without it a node that restarts knows nothing of
its cells again.

**Cells that are not text, and cells that are not here.** A cell declares what it reads besides
text (`--modality vision`); the chat door accepts images, and a question about one is put only to
the cells that read them. A real vision model answered six pictures asked of a text cell. A model
served by an HTTPS API is a cell (`--backend remote`, the key read from an environment variable):
built and tested against a fake service, not called against a real one.

**The cells work the question out when asked to.** `reasoning_effort` on the chat door, `--think`
on `hecate-node ask`: the message is the conclusion and the working is kept apart. It doubled the
score of every cell measured.

**One command starts a cell.** `hecate-node up` reads the machine, chooses the model that fits in
the share of memory the cell may take, starts the engine and serves; a cell given the address of one
other joins its tissue.

**A node on a network.** One token of the tissue, asked on every route and presented to every peer.
Idle sockets no longer hold a node; a dead peer costs seconds instead of a minute and is set aside; a
refusal no longer wins a race between cells; the mDNS announcement names the machine's addresses; a
node listening on every interface tells its peers where to call; the judge's sidecar is looked for
where the node runs; the ARM64 binary builds from this tree
([`docs/operations/second-node.md`](docs/operations/second-node.md)).

**Measured through the binary.** `scripts/measure-tissue.py` asks the running nodes, with real
engines, and `scripts/build-verifiable-bank.py` generates banks whose answers are computed. The bank
of 140 tasks cannot tell a tissue from a cell: 60 of its tasks have no checkable answer and its
comparison accepts containment in both directions. Results, including the ones that are not
favourable: [`docs/benchmarks/tissue-through-the-binary.md`](docs/benchmarks/tissue-through-the-binary.md).

**Fixed on the way.** Layer 5 (review) spent a generation on another cell and discarded the reply; it
is opt-in (`--review`). The weights of the consensus were read by model from a table written by node,
so every weight was the default. A request body may be one mebibyte.

**Not done.** Nothing has run on a second machine. Of the types that are not text, only vision has
answered a task; action, segmentation and concept cells have not. The "bus" of `cableado.rs` still never leaves the process, and the node's judge still scores
without a reference outside its own bank.

## [4.3.21] - 2026-11-19

### Five instruments stopped lying, and the capacity went down 0,01 published

Prompt 103 did not add capability; it made the formula honest. Capacity **70,4393 → 70,4265** exact,
which publishes as **70,44 → 70,43**: a **−0,0128 `puntos_de_capacidad`** drop, published because it
is true ([ADR 0272](docs/adr/0272-release-decision-v103-a-patch-because-the-capacity-went-down-0-01.md)).
R38 asks for +2,00, so the release is a **patch**.

**The formula now reads the round from the tree** ([ADR 0265](docs/adr/0265-the-formula-reads-the-round-from-the-tree.md)).
`RONDA_ACTUAL = 94` is gone; the round comes from `examples/ronda-vigente.json`, written by a
declared generator from `Cargo.toml` and the release-decision ADR that names that version. All 25
items now read `stale`, because the previous reading measured against a stopped clock.

**No axis enters the formula by omission** ([ADR 0267](docs/adr/0267-an-axis-declares-whether-it-enters-the-formula.md)).
An artifact that does not declare `entra_en_la_formula` contributes **0** and turns step 192 red
naming the file; `versatilidad`, retired by its own control in round 101, now says `false` in the
artifact the formula reads instead of only in its ADR.

**A figure is charged with the current instrument or not charged** ([ADR 0266](docs/adr/0266-a-figure-is-charged-with-the-current-instrument-or-not-charged.md)).
`calibracion` and `robustez_en_dificil` (0,08 of weight) were charged with a judge R84/R96 retired;
they now read the round-102 remeasurement, which carries an interval and a `no_separable` verdict.
That verdict is a verdict, not a zero.

**The machine item counts machines, not documents** ([ADR 0268](docs/adr/0268-a-machine-is-a-tuple-not-a-file.md)).
`nodos_fisicos` identifies a machine by the `(hostname, machine)` tuple of a real `uname -a`, so
copying a line into a second file no longer buys 1,6667 points with no board; and its `fuente` stops
naming `laptop-formateado.md`, which has never existed. The count stays **1 of 3**.

**The document a new agent reads is checked against the tree** ([ADR 0269](docs/adr/0269-the-agent-document-is-checked-against-the-tree.md)).
`.github/copilot-instructions.md` declared `4.3.6`, `68,92 %` and R179 while the tree was at
`4.3.20`, 70,43 and R215. Step 196 now compares every figure with `metrics.json`,
`real-progress.md`, `verify.sh` and the axis artifacts, naming both on any mismatch.

**A superseded artifact says why** ([ADR 0270](docs/adr/0270-a-superseded-artifact-says-why.md)).
The `(sin motivo escrito)` sentinel is red; five artifacts now carry their reason.

### The confidence contract: the engine does return it

The probe measured, on `llama-server` 0.7.0-dev, that the field **arrives filled**: two prompts give
**0,738676** and **0,531803**, and the same prompt without the flag gives **`null`**, not a zero.
That is a **precondition**, not the axis: `capacidad_solo_tejido` needs 83 of 140 and has 11, so
**the 3,00 are not claimed** and the route is filed for round 104
([ADR 0271](docs/adr/0271-the-confidence-route-for-round-104.md)). **3 generations** spent of the
40 declared; 37 returned with their reason.

### The gate

**197 steps**, local: **197 / 192 / 190 / 185**. Seven new rules, **R211 to R217**, each one shown
red on the defect it targets before being left green. `docs/verify.md` documents all 197.

## [4.3.20] - 2026-11-18

### Three architectures answer the same tasks

Prompt 103-bis asked whether a pool of different types, architectures and brands is more intelligent
than one family with variants. **It was measured, and on this bank it is not**: capacity **70,44** at
the open and at the close, **0,48** under R38's 70,92.

**The pool went from seven dense models to twelve cells** (`examples/pool-v103.json`): 8 types, 7
architectures, 8 brands, 3 mixtures of experts, 1 remote. Four are verified and eight are declared
with a dated route; none is out of scope. A validator refuses a type nobody declared, a cell whose
type has no handler, and a declared cell without its route.

**The three MoE do not reach the ceiling** (ADR 0263). 420 generations, 0 errors: `llama-3.2-3b`
**59** of 140, `qwen1.5-moe-a2.7b` **53**, `granite-3.0-3b-a800m` **52**, `olmoe-1b-7b` **42**. And
they do not bring different answers: two pairs cross the 0,80 of overlap declared beforehand, both a
MoE with the dense model that holds the ceiling, and **67** of 140 tasks are answered right by at
least one of six cells.

**Ordering the consultation by diversity lost.** Against a design sealed before any accuracy was
computed, the rule of today gets **61** and diversity with fusion by support **52**: **−9** tasks,
interval **[−16, −3]**. A shuffled control says the order does not matter. Verdict `artefacto`; the
order exists in the runtime and is **not wired**. Heterogeneity is declared not demonstrated with
this rule, not useless.

**What entered `main` with the consolidation**: the engine's log-probability as an optional
`confianza`, a review layer that scores first and really sends, a peer reached over TLS or refused
with a reason, a versioned text contract, and a tie between reviewers that rotates on the request.
Under the real judge the branch that carried it was **1466 green and 3 red**, not the 1468 and 1 it
had published from a tree without one.

**Adapters**: the OpenAI-compatible backend carries a key or sends nothing; a `py_torch` sidecar puts
one HTTP frontier in front of a handler per type of model. Both are tested against fake engines.
**No segmentation, action, concept, vision-language or remote cell has answered a task.**

**Rules R204 to R210**, each with its gate step and each shown red (7 of 7). The gate is **190**
steps: 190 / 185 / 183 / 178.

Predictions: P3 holds, P8 in its first half, P4, P5, P6 and P7 are falsified, P1 and P2 were observed
before the seal. Release: **patch** (ADR 0264).

## [4.3.19] - 2026-11-17

### The review fires on everything and the two retired-judge items are the same number twice

Round 102 asked whether **0,08 of weight** charged against a judge the project declared dead still
measured anything, and whether a coordination layer that fires on every request coordinates. **Both
were measured, neither moved the capacity**, and the round says so instead of dressing a measurement
up as a gain: **70,44** at the open and at the close, **0,48** under R38's 70,92.

**The two items reproduce and do not generalise** (ADR 0261). Under the live judge `calibracion`
lands at **0,6483** [0,6192, 0,6783] against 0,6701 and `robustez_en_dificil` at **0,5441**
[0,4712, 0,6098] against 0,5255, both **`no_separable`**, sum **−0,0032**. But the isotonic fit's
holdout ECE is **0,3928** [0,3451, 0,4393] against a sealed maximum of **0,15**: the calibration does
not generalise, so **neither item is rewired** and the date is written. Zero generations spent.

**The review layer fires on 840 of 840 and sends zero requests.** Today's rate is **1,000** because
`CONFIANZA_DESCONOCIDA = 0,5` is compared against `UMBRAL_REVISION = 0,7`, a constant against a
threshold; reading the node's own note gives **0,756**, and the log-probability confidence **0,4655**.
Waste **449/840 = 53,45 %**. And the threshold's percentile **depends on the cell that answers**:
**94,29** in `smollm2-135m`, **60,00** in `llama-3.2-3b`, **75,60** over the set — an absolute cannot
serve a heterogeneous pool (R200).

**Five rules, each demonstrated red.** R199 a layer that always fires declares its rate · R200 an
absolute threshold is justified against the distribution that receives it · R201 an AUC publishes its
interval, positive rate and threshold declared beforehand · R202 a branch integrates whole or not at
all · R203 what is retired by its control does not return without a new control. The gate grows to
**181 steps** — **181 / 176 / 174 / 169**, the fourth derived — and unique flags to **82**.

**`codebis-101` is published and not merged.** Sixteen tests, **8** of which reproduce defects the
current code has not closed; merging it breaks the gate and merging only the green ones leaves the
other eight on a branch nobody will read. Each red carries a ticket (`BIS-01`..`BIS-08`) and an owner.

**The collectable ceiling is republished at 20,56** — 29,56 − 4,00 by construction − 3,00 coherence −
2,00 the retired axis — with the retired axis's weight **not redistributed** (R121) and the three
classes of zero named (R190). **The release is a patch** and the decision to tag it is the holder's
(R171).

## [4.3.18] - 2026-11-18

### The tissue loses both categories, the confidence that could fix it costs nothing, and the round pays zero

Round 101 asked two questions and both answers are uncomfortable. **The versatility axis is retired
by its own control** (ADR 0257): the tissue loses `matematicas` 0,5190 → 0,3160 against 0,7157 and
`razonamiento` 0,3153 → 0,2995 against 0,5057, with both drops wider than the instrument's own
resolution (0,1995 and 0,2003), and the shuffled control lands at **−0,1904** where the real signal
sits at **−0,3029**. Round 88 had published −0,0912 and −0,1265, both inside that resolution: the axis
had never measured anything. `entra_en_la_formula: false` retires it and its weight is not
redistributed (R121).

**The mean log-probability is the confidence the contract needs** (ADR 0259), and it costs **zero
generations**: `examples/emergence-raw-v2.json` already stores `confianza = exp(mean logprob)` for 840
rows. AUC **0,8021** [0,7683, 0,8361] over 205 resolved answers (0,2440), and at 10 % coverage the
accuracy is **0,7262** — a **2,98×** lift. The answer's length **anti-predicts** it at **0,3822**,
which matters because `MockEvaluator` was 0,9076 `R²` on length and the whole round-62 correction
existed to kill exactly that. The item is **not** paid: an AUC measures the ordering and `calibracion`
reads an ECE, so the 1,3196 stays where it was and is named as round 102's.

**A hung judge sidecar no longer holds a Tokio thread** (ADR 0258): an unbounded `read_exact` inside a
`std::sync::Mutex` with no deadline became a **30 s** deadline, `spawn_blocking` went from **0 to 3**,
the same answer is scored **once** instead of three times, and the reviewer is chosen by declared skill
instead of alphabetical order. The judge's median cost is **0,0096 ms** against a resolution of
**0,0145 ms**.

**The aggregate saturates at four requests in flight.** 34,36 → 85,80 → **140,25** → 109,77 tok/s,
with `p95` going 1 367,75 → **3 496,62** ms between levels 4 and 8 — **2 128,9 ms** against a declared
resolution of **368,307 ms**, and the only one of the three comparisons the round asserts (the other
two sit inside the rig's own noise). Round 100 published four single samples and could not state a
factor at all.

**Two of the four two-node defects are closed** (ADR 0260). A doc comment promised that the
replicated-read counter *«se combina con el identificador del nodo y con la marca de tiempo del
proceso»* and the code combined nothing: every process emitted `hedge-1-0`. The judge's sidecar path
was compiled in as `.venv/Scripts/python.exe` in **three** copies, so on any Linux node the good judge
would have fallen to Jaccard silently. Both fixed with tests. A hardcoded `http://` against a TLS peer
and a versionless protocol stay open, and they are why the second machine is not connected.

### The figures

| what | value |
| --- | ---: |
| capacity at the open and at the close | **70,44** (Δ **0,00**) |
| R38's threshold for `v4.4.0` | 70,92 — missing **0,48** |
| release | **patch**, not minor |
| collectable ceiling | 22,56 → **20,56** |
| predictions | **2 cumplidas, 5 falsadas** of 7 |
| gate steps | **176** (171 / 169 / 164, the fourth derived) |
| new rules | **R194–R198**, 5 of 5 demonstrated red |

### Why the delta is three different zeroes

The retired axis already read `entra_en_la_formula: false`, so it could not fall further; the
confidence is measured and **not wired**, because wiring it in the round that measures it is
self-certification (R169); and no item counts closed defects. **A round can be useful and pay
nothing**, and the 0,48 R38 needs is not in this round's artefacts — it is in a `uname -a` and in a
wire that does not exist yet.

## [4.3.17] - 2026-11-16

### The cell squeezes its own silicon, and the silicon is measured before it is believed

**Capacity 69,27 → 70,44 (+1,17)** and **there is no minor**: R38 asks for **+2,00** of *system* and
the round is **0,83 short** of the threshold and **0,48 short** of the objective
([ADR 0242](docs/adr/0242-release-decision-v99-silicio.md)).

**For the first time in this project the engine uses the card.** `llama.cpp` was built with
`GGML_CUDA=ON` and `CMAKE_CUDA_ARCHITECTURES=120`, and the binary now answers what it could not:

```text
Available devices:
  CUDA0: NVIDIA RTX PRO 500 Blackwell Generation Laptop GPU (6085 MiB, 5050 MiB free)
```

The A/B is **interleaved, five runs per arm, same model, same 140 tasks, `temperature = 0`**:
**18,2267 tok/s on CPU against 192,4766 on the card, a factor of 10,4945**. The `throughput` item
needed **2,4176×** to saturate; it saturated, and it paid its full **1,1728 points**.

- **P1 holds, P2 holds, P3 holds, P4 is falsified as wireable, P6 is half falsified.**
- **The composition cannot be paid, and the rule that forbids it is right.** `corroborada+marcador`
  would take capacity to **71,2192** — it would pay R38 with 0,30 to spare — and it does it by
  **destroying 7 of the 11** tasks the cells already got right. A capacity bought by destroying seven
  correct answers is not capacity (R172).
- **The only strategy that preserves every hit is not wireable**: `confianza+marcador`, 20 of 22, zero
  destroyed, capacity **72,5853**, and `CompletionResponse` does not carry a confidence. It is a round,
  not a ticket.
- **`latencia_p50` did not move, and could not**: it was already saturated at 1,0000 against its
  1 430 ms target. One speedup, one item — the round said so before measuring and it was right.

**The NPU is present, detectable and not measurable.** `Intel(R) AI Boost` answers
`Get-PnpDevice -Class ComputeAccelerator`, and there is no OpenVINO, no vendor API and **no detection
path anywhere in the tree**: the only writer of `npu_tops` marks it `Declared` by construction. R188
is written with its exception named instead of deleting `BackendKind::Mlc` — leaving a branch
unreachable and an assertion red is not a rule, it is a deletion.

**Five new rules, and the gate goes from 161 steps to 165** (160 without Rust, 158 without Python, 153
with neither): R184 a declared backend is named as declared · R185 a verdict carries its instrument ·
R186 the gate's four numbers travel together · R187 the frame's bytes are declared · R188 a `Declared`
capability does not route.

**The round also found six of its own tickets lying**: they were `closed` while citing an artefact that
does not exist, three of them inventing a script that was never written. The book of works is **split
in two** because it declared 176 tickets against a ceiling of 90
([ADR 0243](docs/adr/0243-the-book-is-split.md)): **the silicon half is the book the gate reads**
(11 phases, 88 tickets, four closed) and the language half is carried at `siguiente_fase: 2`, unread by
nobody because `check-constancia.py --libro` runs on it in the preflight.

## [4.3.16] - 2026-11-16

### El cerco se hizo bien y la pieza no estaba

**Capacidad 69,27 → 69,27 (+0,00)** y **no hay minor**: R38 exige +2,00 de **sistema** y el delta de
sistema sigue en **−2,38** ([ADR 0237](docs/adr/0237-release-decision.md)).

La ronda atacó el defecto que dejó abierta la 97 —el coste de la composición se medía en 22 tareas y
se aplicaba a las 140— y lo **corrigió**: el alcance es **22/140 = 0,1571** y el factor ya no se
extrapola ([ADR 0236](docs/adr/0236-the-state-of-the-manifestation.md), R176). Lo que la corrección
**no** compró es el cruce, y eso se publica con su tabla:

- **P1 falsada.** Donde se esperaba 47,80 ± 1,5 tok la lectura que gobierna da **54,028**. La
  diferencia no es el mecanismo: la cifra del enunciado restaba 298 *palabras* de 5 521,6 *tokens*.
  El umbral con 18 de 22 es **51,03** y se llega a **54,028**: faltan **3 tokens**.
- **P4 falsada.** ×3,9463 sobre la ablación: gana por escribir más y no se cablea (R164).
- **P5 falsada.** **15 de 22** contra un umbral de **19**, porque la composición solo gana con una base
  elegida por una `confianza` declarada que **el contrato no transporta** ([ADR 0232](docs/adr/0232-the-base-the-binary-cannot-choose.md)).

**P2, P3, P6 y P7 sí se cumplieron**, y P2 no es pequeña: **0 aciertos destruidos**, contra los 3 de
la ronda 97. El mecanismo dejó de perder lo que sus células acertaban; lo que no hizo fue ganar lo
suficiente para pagar sus tokens.

**Las cuatro rutas, sin adjetivos.** Software medido **69,27**. Mejor base cableable **70,0492**, 0,87
corta. Techo del software **71,5603**, que cruza R38 y **queda 1,0430 por debajo del hardware**:
**ganar el minor no gana la comparación**. Hardware **72,6033**, 360 USD, decisión del titular.

**0 de 240 generaciones ejecutadas, y las 240 devueltas** con su causa (R166): la calibración y la
medida en el binario necesitan un backend de inferencia que no está escuchando, y los `.pt` del
repositorio son el **NCM**, no los modelos del pool.

## [4.3.15] - 2026-11-15

### La composición convierte, y se lo cobra en tokens

**Capacidad 69,27 → 69,27 (+0,00)** y **no hay minor**: R38 exige +2,00 de **sistema** y el delta de
sistema con los umbrales de la `v4.1.0` sigue en **−2,38** ([ADR 0228](docs/adr/0228-release-decision.md)).
El delta de definición es +6,91 y no cuenta: renegociar umbrales no es una mejora del binario.

La ronda abrió con un disparo que se lee sin adjetivos —*«que componer deje de destruir los aciertos que
sus células ya tienen; si no ocurre, la ruta de software se cierra con su tabla»*— y **ocurrió a medias,
que es la verdad publicable**.

- **La composición convierte: 9 de las 11 del router son suyas** (`p = 0,0327`). Cinco rondas dieron
  cero; ésta no. `preservacion_sin_descarte` toma la base entera y de las demás solo la frase que ella
  no dice, y sobre las 22 discordantes llega a **17 de 22 = 0,7727 → +1,6364 puntos → 70,9064**, que es
  exactamente lo que la errata del traspaso 96 anunciaba para 17 ([ADR 0224](docs/adr/0224-route-a-closes-falsado.md)).
- **Y pierde 3**: `preserva_los_aciertos` **0,7273**. La predicción P2 pedía ≥ 0,90 y quedó **falsada**.
- **Y los tokens se multiplican por 4,93.** Como `tokens_por_tarea` tiene estado `15/tok`, eso resta
  **−0,9094 puntos** en la misma fórmula: neto **+0,7270 → 69,9970**, por debajo de 70,92. La P4 pedía
  ≤ +15 % y quedó **falsada**. **Convertir paga; pagarlo arrastrando tres células se lo cobra a sí
  mismo.** No se cablea (R164, R143).
- **El pool no es homogéneo**: **7 celdas, 7 modelos distintos, 0 recuantizados**, `modelos_distintos` **3**
  entre las consultadas y `familias_distintas` **2**. Su techo viaja al lado: **22/140 = 15,7 %**.
  La séptima célula (`qwen2.5-coder-1.5b`) resuelve **47/140** y solo **2 de las 71** que nadie resuelve,
  donde el azar predice **23,8** (`p = 1,0000`): **no aporta ni una tarea nueva**
  ([ADR 0225](docs/adr/0225-the-pool-was-the-ceiling.md)).
- **El techo del software es 71,5603**: cruza el release por **+0,6403** y queda **1,0430 por debajo**
  de los dos nodos, **y no se alcanza**. Incluso un tejido perfecto paga menos que el hardware
  ([ADR 0226](docs/adr/0226-the-decision-with-a-date.md)).
- **Σ resoluciones = 1,2727 < 2,00 = R38** ([ADR 0227](docs/adr/0227-the-four-axes-each-with-its-verdict.md)).
  Frente a la 88 baja (el eje pasó de `n = 8` a `n = 22` y dos ejes se retiraron por sus controles) y
  frente a la 96 **sube** (versatilidad se leía `1/5` cuando su fórmula es `ganadas / 2`): las dos
  direcciones se publican con la causa que las produjo.
- **Un lote de traducción entero**, con el multiconjunto de números idéntico: **329 → 329** (178→178,
  151→151), leído del original en `git`, no de una copia ([ADR 0219](docs/adr/0219-publishing-in-english.md)).

**Dos defectos propios, encontrados y publicados.** El sello de las siete predicciones **sí** cubría
`medido`/`veredicto`/`donde` al contrario de lo que decía su docstring —comprobado ejecutando: tal cual
`909256ed…`, sin los tres campos `ef44b2a7…`, con la P1 rellena `2dc3f0a4…`—, así que rellenarlos
después de medir rompía el sello; el veredicto va a un artefacto aparte que **cita** el sello y **R72
pasa a leerlo** (R159: existía y no lo leía nadie). Y **los cuatro números de la puerta no los gobernaba
nadie**: `docs/verify.md` y `.github/copilot-instructions.md` decían **151 / 146 / 144 / 139** en ocho
sitios mientras la puerta ya tenía **152 / 147 / 145 / 140**. Seis reglas nuevas en `check_metrics.py`,
con los dos derivados leídos de `verify.sh`, y `sync_metrics.py` corrigió los dos documentos en una
pasada. **No se añadió ningún paso a la puerta.**

**Generaciones: 282 ejecutadas de 460 declaradas**, las dos desviaciones con su causa.

## [4.3.14] - 2026-11-14

### El tejido no gana, el cuello era la agregación, y se dice con su tabla

**Capacidad 69,27 → 69,27 (+0,00)** y **no hay minor**: R38 exige +2,00 de **sistema** y el delta de
sistema con los umbrales de la `v4.1.0` sigue en **−2,38** ([ADR 0222](docs/adr/0222-release-decision.md)).
El delta de definición es +6,91 y no cuenta: renegociar umbrales no es una mejora del binario.

La ronda abrió con un disparo que se lee sin adjetivos —*«que el tejido gane al router en al menos 60
de 140 tareas, o que se publique con tabla que no puede»*— y **pasó lo segundo**.

- **0 de 5 · ninguna estrategia de agregación bate al router.** `seleccion` +0, `consenso_numerico`
  +0, `consenso_textual` +0, `union_corroborada` **−11**, `fusion_conclusion` **−7** (y
  **+214,5 %** de tokens). La que compone y la que selecciona empatan; las dos que componen de verdad
  **pierden**. **Nada se cablea**: no hay neto positivo que cablear
  ([ADR 0221](docs/adr/0221-el-cuello-era-la-agregacion.md), R164).
- **El cuello llevaba tres rondas mal nombrado.** La 94 dijo *el banco* (8 tareas), la 95 dijo *no el
  banco* (140 tareas, 11-11, `p = 1,0`), y la 96 mide **el mecanismo**. Las dos primeras eran ciertas
  sobre la muestra; sólo la tercera es una **causa**, porque es la única que una ronda puede arreglar
  con código. **140 de 140** respuestas del tejido son literalmente la de **una sola célula**; **0
  síntesis**.
- **El margen del «ítem del minor» estaba en estado, no en puntos:** son **0,0492**, no 3,9836, y el
  ítem **no puede pagar un minor ni siendo perfecto** (techo 0,0656). Cinco rondas nombrándolo como la
  palanca. **R168**, paso 146 ([ADR 0217](docs/adr/0217-el-margen-con-unidad.md)).
- **Las dos condiciones, en la misma tabla (R171):** la compra de los dos nodos cruza el release
  (**72,6033 ≥ 70,92**, holgura 1,6833) y **no** cruza la condición A del ADR 0061
  (**72,6033 < 80,00**, faltan 7,3967). **La condición que bloqueaba la compra no era la del
  release**, y nadie las había puesto juntas. **La decisión se eleva al titular**, no la toma la ronda
  ([ADR 0220](docs/adr/0220-dos-condiciones.md), paso 149).
- **La traducción tiene precio medido:** **896 de 911** documentos con prosa española, **937 949**
  palabras, **469,0 h**. La fase declaró **12**. Un factor de **39** no es un plan que se torció: es
  un plan que nadie dimensionó. Se traduce `docs/vision.md` (194 números antes y después, multiconjunto
  idéntico) y los otros cinco lotes cierran `propuesta_con_ADR` con su precio
  ([ADR 0219](docs/adr/0219-publishing-in-english.md), **R170**, paso 148).
- **Y el rojo encontró un defecto en el propio check de R170:** una frase en español **sin tildes**
  pasaba verde, porque sólo se miraban tildes — justo el estado en que queda una traducción a medias.
  Ahora se buscan además 24 giros de dos palabras que el inglés no produce.
- **Σ pasos mínimos = 0,6727 < 2,00 = R38.** Un paso mínimo en cada eje no paga un minor.
- **Generaciones:** **0 de 460 declaradas**, y se devuelven. Los datos ya estaban en disco: gastar 420
  generaciones en re-medir lo ya medido habría sido comprar dos veces la misma respuesta.
- **La puerta:** 149 pasos · **149 / 144 / 142 / 137**. Sube, no baja.

## [4.3.13] - 2026-11-13

### El eje de capacidad se mide por fin sobre el banco entero, y el tejido empata

**Capacidad 68,52 → 69,27 (+0,75)**, y **no hay minor**: R38 exige +2,00 de **sistema** y el delta de
sistema con los umbrales de la `v4.1.0` es **−2,38** ([ADR 0216](docs/adr/0216-release-decision.md)).
El delta de **definición** es +6,91 y **no cuenta**: renegociar umbrales no es una mejora del binario.

- **+0,75 · el eje de capacidad se midió sobre las 140 tareas del banco sellado**, no sobre 8. Cuatro
  rondas publicaron «3 de 8 discordantes, `p = 0,7266`, no medible» y llamaron al cuello «el banco».
  Las dos cosas eran falsas y la medición costó **0 generaciones**: `emergence-raw-v2.json` ya traía
  las 840 filas. Sobre 140 el reparto es **11 contra 11**: estado **0,5000**, `p = 1,0`. **El tejido
  empata con la mejor célula** y pierde en **las 7 categorías**, entre −0,0466 y −0,1162
  ([ADR 0213](docs/adr/0213-el-eje-se-cobra-con-el-banco-entero.md)).
- **−0,219340 · el formato `f3-codigo-sin-prosa` sobre las 140.** Sube la calidad del banco +0,0523 y
  el acierto +12,86 puntos, y multiplica los tokens por **2,51** (39,44 → 98,85). **No se cablea**
  (R164). La cota superior de la ronda 94 (−0,158999) se quedó corta.
- **Tres predicciones falsadas por el signo:** P2 (−154,19 %, el formato **multiplica** los tokens en
  vez de cortarlos), P4 (+175,50 tokens cuando pedía ≤ +15) y P5 (−0,219340 y Δ 0,00). La única
  cumplida, P3, sube la nota **+0,1490**.
- **Dos reglas nuevas.** **R164**: una palanca con neto no positivo no se cablea, y el bloqueo lo
  sujeta un test (paso 143). **R167**: el eje se cobra con la cobertura del **banco entero**, y el
  control falla si la fórmula vuelve al artefacto de 8 tareas (paso 145). La puerta pasa de **143 a
  145** pasos: **145 / 140 / 138 / 133**.
- **Los dos ítems nombrados para el minor tienen la fuente retirada** ([ADR 0214](docs/adr/0214-las-condiciones-del-minor.md)):
  `tokens_por_tarea` (margen 1,8590) y `calidad_del_banco` (1,9672) suman 3,8262 y **ninguno se
  cobra** — su artefacto mide con un juez retirado. Sus condiciones se publican `propuesta_con_ADR`.
- **Por primera vez el software supera al hardware en margen:** `tareas_compuestas_resueltas` tiene
  **3,9836** frente a **3,3333** de `nodos_fisicos`, a **0 USD**. El hardware sigue bloqueado al 0 % y
  la recomendación es **no comprar** (108,00 USD/punto, condición A en 3 de 4)
  ([ADR 0215](docs/adr/0215-el-hardware-no-se-compra.md)).
- **El techo baja por primera vez en cuatro rondas:** 31,39 → **30,73** (alcanzable 20,4002). De los
  0,66, **0,09 son corregir un desfase** de `techo-v94.md` y 0,57 son medición completa.
- **R150 también leía un fichero escrito a mano** (`palancas-v92.json`) y la puerta validaba las
  palancas de la ronda 92 mientras la 95 publicaba otras cuatro. R159 aplicada a sí misma.
- **Generaciones:** 260 de 400 ejecutadas. La fase 3 devolvió sus 140 enteras y las fases 6–9 costaron
  0.

## [4.3.12] - 2026-11-13

### Una ronda que baja la cifra porque tres instrumentos dejaban de mentir

**Capacidad 69,07 → 68,52 (−0,55).** No es un empeoramiento del producto: son **tres medidas
infladas** que llevaban rondas dentro de la fórmula. Un sistema que publica subidas mientras mide de
más no está progresando, está aprendiendo a contar.

- **−0,0718 · una función con dos argumentos no miraba ninguno.** `throughput_en_tokens_por_segundo(a, b)`
  devolvía `17,2919` —una constante del artefacto de la ronda 92— pasara lo que pasara: `T(0,5534;
  28,60)` y `T(0,9; 40,0)` daban **el mismo número**. La conversión honesta da **15,8272**.
- **−0,3834 · la fórmula cobraba un contrato que el producto ya no ejecutaba.** Seis ítems
  (**12,7986 puntos**) leían `calidad-banco-v92` mientras el producto lleva dos rondas con el contrato
  v94. El contrato nuevo escribe **39,44 tokens por tarea** donde el viejo declaraba 28,60: **compra
  longitud, no calidad**.
- **−0,0948 · el ítem del minor estaba sobrevalorado 7 veces.** `tareas_compuestas_resueltas` se
  cobraba con un comparador que compara **la última cifra**, y el tejido **parafrasea**: en la tarea
  `X-002` la respuesta resuelve la tarea y los tres comparadores léxicos la suspenden. Con el
  instrumento semántico que el banco ya traía, el tejido resuelve **1 de 61**, no 7.

### El ítem que iba a pagar el minor no podía pagarlo ni siendo perfecto

`tareas_compuestas_resueltas` llevaba tres rondas nombrado como la palanca del minor, con **+3,89**
de margen publicado. Su condición `0,029 → 0,53` se escribió con el margen que hacía falta, no con una
rampa. Derivada de la rampa con el instrumento válido: **`0,004098 → 0,016393`**, y su **techo
absoluto son 0,0656 puntos** de los +2,00 que R38 pide. El sustituto es `calidad_del_banco` (margen
**1,9672**), y tampoco basta solo.

### Cuatro reglas nuevas, las cuatro con comprobación que sabe fallar

- **R159 · Un artefacto que existe y no se lee no ha medido nada.** Se cazó a sí misma: su bandera ya
  era la de R136, así que la regla nueva **no se ejecutaba** y el recuento no subía. La cazó el
  contador de reglas (139 → 140 pasos y **110 reglas**, sin subir).
- **R160 · Una función cuyos argumentos no cambian su salida no es un instrumento.**
- **R161 · Una sola cifra en el documento canónico.**
- **R162 · La condición de un ítem se escribe con la rampa medida, no con el margen.** Demostrada
  **en rojo** con `0,53`: verde → rojo → verde.

### Lo que se midió y no se cableó

El formato razonado-breve sube la nota de `codigo` **+0,1563** y el acierto **0,40 → 0,85**, y **no se
cablea**: el neto del sistema es **−0,0021 puntos**, porque un punto de nota cuesta dos de eficiencia.
La meta de 15 tokens por tarea contra una media de 39,44 no admite respuestas largas.

### `creatividad` no es difícil, es ilegible

Su techo es **0,6000** y el umbral **0,70**: **ni la referencia literal acierta**. No es el modelo
(`«Kitty Noir»` es un nombre válido para un gato negro) ni el juez (con la misma referencia
`matematicas` acierta **20 de 20**). Es el enunciado, y la etiqueta la pone una persona (R125).

### La puerta

**141 pasos** (136 con `SKIP_RUST=1`, 134 con `SKIP_PYTHON=1`, 129 con las dos) y **112 reglas en
verde**. El cuarto número se **deriva**: escrito a mano se quedó en 107 cuando eran 108.

## [4.3.11] - 2026-11-19

### El contrato de generacion, con sus tres parametros declarados y gobernando

El contrato vivia repartido: la instruccion en un fichero, el tope de tokens en una constante del
arnes y la plantilla de completion en ningun sitio. **El segundo parametro truncaba**: con el tope por
defecto (**64**) el **85,71 %** de las respuestas del banco salia cortada, y nadie lo habia declarado.

- **Los tres parametros viven en un artefacto sellado**: `examples/contrato-definitivo-v93.json`
  declara instruccion (con su huella), **tope 512** y plantilla `completion-crudo`, con un
  `sha256_conjunto` que se puede recalcular (R154).
- **El arnes obedece al contrato**: el medidor asigna `arnes.MAX_TOKENS = tope`, asi que el artefacto
  manda sobre la constante del arnes (R155). Sin eso el contrato seria un documento.
- **Truncamiento 85,71 % → 0,00 %** y el efecto aislado del tope, medido sobre las mismas 35 tareas:
  nota **0,6535 → 0,6758** (+0,0223), tokens **29,26 → 46,11**.

### El `throughput` recupera su unidad: 0,013835 → 0,432297

El item dividia tokens entre una magnitud que no era tiempo. Se separo la unidad y el margen se cobro:
**+0,8369** puntos, la palanca mas barata de la ronda (**0 generaciones**).

### Un banco compuesto que se midio y salio negativo

**234 generaciones**, **39 piezas × 6 celdas**, sellado antes de medir (R72, R156). El resultado es
negativo y se publica: menos truncamiento (21,7 % → 11,1 %), **mas** composicion (20 → 23) y **menos**
acierto (8 → 6). El comparador por contencion da **0 en los dos volcados**, asi que la cifra publicada
mide menos de lo que su nombre dice, **en los dos por igual**.

### La cifra, y por que el release es un parche

Capacidad **68,23 → 69,07** (**+0,84** frente al release anterior, **+0,15** frente a la base de R38
de 68,92). R38 exige **+2,00 = 70,92**, asi que **no hay minor** ([ADR 0203](docs/adr/0203-release-decision.md)).
Es la **primera vez desde la ronda 87** que la cifra queda por encima de la base.

- **Techo 30,93**, y **20,5952** alcanzable: `cobertura_coste` 4,00 (invertida), `nodos_fisicos` 3,33
  (hardware) y `coherencia` 3,00 (retirada) suman **10,3333** que no se pueden cobrar.
- **La condicion A del hardware sigue en 3 de 4** y **no se compra**: 108 USD por punto, y comprar dos
  nodos llega a 72,40, que **no** alcanza el 80 % que la condicion 1 exige (R148).
- **La condicion escrita del item nombrado no es creible**: `0,029 → 0,53` exige resolver **32,3 de 61**
  tareas compuestas y hoy se resuelven **7**. La rampa mide **+0,3443** como maximo (ronda 94).

## [4.3.10] - 2026-11-12

### La divergencia del contrato de generacion, cerrada — y lo que costo

El banco de medicion mandaba `«Responde de forma breve y directa.»` y el binario no mandaba nada:
**62,12 tokens frente a 20,21**, un factor de 3,07. Durante cinco rondas, todo item que depende de la
longitud describio un sistema que el operador no podia ejecutar.

- **Cableada en el producto** (R149): `examples/instruccion-sistema.txt` es el sitio unico, el binario
  lo lee con `include_str!`, `--instruccion-sistema` y `--sin-instruccion` permiten las dos
  configuraciones con el mismo binario, y `/health` publica el texto y su `sha256`.
- **Demostrada** (R151): `crates/core/hecate-node/tests/instruccion_generacion.rs`, 5 tests que
  arrancan el binario, capturan el cuerpo de la peticion al motor y comprueban tambien el negativo.
- **Re-medidos juntos** (R152): 283 generaciones sobre las 140 tareas del banco canonico.

### Capacidad: 63,46 -> **68,23** (+4,77). R38 NO se cumple (-0,69 frente a la base 68,92)

| item | antes | ahora | delta |
| --- | ---: | ---: | ---: |
| `latencia_p50` | 0,13418 | 1,00000 | **+5,195** |
| `tokens_por_tarea` | 0,241468 | 0,52448 | **+0,849** |
| `calidad_del_banco` | 0,564500 | 0,504900 | **-0,238** |
| `acierto_del_banco` | 0,644900 | 0,350000 | **-0,590** |
| `throughput` | 0,235000 | 0,013835 | **-0,442** |

**Acortar cuesta calidad**: -0,0596 de nota y -0,0643 de acierto sobre 140 tareas. Con 20 la caida era
0,0041 y no se veia: un banco de 20 no tiene potencia para ver 0,06 (R126).

**El `throughput` no se reproduce**: `api-latency.json` publicaba 9,4 t/s desde la ronda 13; medido
aqui, 0,5534 t/s. Un factor de 17. R153 impide desde esta ronda que el item se lea de otra maquina.

### Cinco reglas nuevas, todas bloqueantes

R149 (contrato unico) - R150 (palanca no cableada con precio) - R151 (adopcion con test de extremo a
extremo) - R152 (los items de un contrato se re-miden juntos) - R153 (el throughput con el protocolo
de la latencia). La puerta pasa de 127 a **132** pasos.

### Siete predicciones: dos cumplidas y cinco falsadas

P3 (latencia 1,0000) y P7 (traspaso 0/0) se cumplen. P1 (tokens <= 20), P2 (cumplimiento >= 85 %),
P4 (throughput >= 0,47), P5 (calidad 0,46 +/- 0,05) y P6 (capacidad >= 70,92) se falsan, y cada una
dice que parte del modelo mental era falsa.

### Lo que no se movio

`capacidad_solo_tejido` (0,375, `p = 0,7266`, no medible) y `tareas_compuestas_resueltas` (0,0287, 244
generaciones) conservan su valor y su contrato viejo, declarado en `examples/capacity-contratos-v92.json`.
Los cuatro ejes no los mueve el contrato. `cobertura_coste` y `coherencia` siguen fuera de la formula.

### Hardware: no se compra

Condicion A en **3 de 4**; la que falta es la capacidad (68,23 < 80). 19,43 puntos de margen
alcanzable sin gastar un euro frente a 3,33 por una segunda maquina.

## [4.3.9] - 2026-11-11

> **El instrumento dejo de mentir y la cifra bajo 6,39.** La capacidad pasa de **69,85** a **63,46**.
> No es un retroceso del sistema: es lo que cuesta que el numero signifique algo. **No hay minor**:
> R38 pide `+2,00` sobre 68,92 y el delta es **-5,46**; el umbral **no se mueve**
> ([ADR 0191](docs/adr/0191-release-decision.md)).

> **Las tres correcciones son la misma clase.** `cobertura_coste` sale de la formula porque su curva
> es estrictamente decreciente en `k` mientras las resueltas suben —estado **0,860460** con `k = 1` y
> 37 resueltas, **0,174266** con `k = 6` y 45—: **premiaba consultar menos** (-2,6856,
> [ADR 0189](docs/adr/0189-cobertura-coste-correction.md)). Y `latencia_p50` y `tokens_por_tarea`
> se cobran con la medicion nueva, porque leian un artefacto de la `v3.9.0` que el proyecto habia
> declarado retirado: el producto tarda **10 657,3 ms** y escribe **62,12 tokens**, no los 2 859 ms y
> 20,20 que suponia la formula (-3,6992, [ADR 0190](docs/adr/0190-retired-instruments-charged.md)).

> **La premisa de la ronda era falsa y se dice.** El enunciado suponia que el producto emitia 20,21
> tokens y que el instrumento media 4,54x mas trabajo. Medido: **el producto emite 62,12 tokens**; el
> 20,21 venia de `measure-emergence.py:204`, que **si** manda la instruccion de brevedad. No era un
> instrumento midiendo otro trabajo: era el producto escribiendo de mas porque nadie le pedia brevedad.

> **La palanca existe, esta medida y NO se cobra.** Pedir brevedad lleva la respuesta de **47,26** a
> **10,25** tokens (-83,5 %), baja la latencia medida de **2 957,2** a **779,2 ms** (delta 2 178 ms =
> **21x** la delta minima, R139) y cuesta **-2,03** de nota: neto **+4,115** puntos. El **98 %** de las
> respuestas obedece la instruccion. **No se cobra porque `ingress.rs` todavia no la envia** (R8): el
> binario sigue escribiendo 62,12 tokens.

> **Cuatro predicciones de siete se falsan**, cada una con su tabla (R108): P2 (la nota cae a 0,4592,
> no a >= 0,5065), P3 (el item da 0,1342, no >= 0,55), P5 (la honestidad cuesta **-6,38**, no
> -1,07 +/- 0,30) y P6 (la capacidad **-5,46**, no +2,00). P1, P4 y P7 cumplen.

> **Y cuatro defectos de instrumento encontrados**, los cuatro de la misma clase —un control cuya
> condicion de fallo es inalcanzable—: el cociente circular `ms_por_token`, el juez leyendo `keywords`
> de un volcado que no los lleva (invertia el signo de la correccion), la ley de latencia sin ordenada
> en el origen, y una fila `k = 7` que repetia la de `k = 6` y **casi dejaba el eje invertido dentro**
> de la formula.

### Corregido

- **`cobertura_coste` fuera de la formula** (R144): su curva completa demuestra la inversion. El peso
  no se redistribuye (R121). **-2,6856**.
- **`latencia_p50` y `tokens_por_tarea` con la medicion del producto** (R136): 10 657,3 ms y 62,12
  tokens. **-3,6992**.
- **El juez de verbosidad lee el banco canonico**: `puntua-verbosidad-v91.py` tomaba los `keywords`
  de un volcado que no los guarda, y `ref.get("keywords") or []` convertia el campo ausente en lista
  vacia **sin fallar**. Con el banco completo la correccion del formato largo al corto **baja**
  (-0,0596) en vez de subir (+0,0179).
- **La ley de latencia**, medida en vez de estimada: `p50 = 521,2 + 84,58 x tokens`, con dos puntos
  medidos en el mismo proceso.

### Anadido

- **R142 a R148** (siete reglas nuevas), como pasos **121 a 127** de `scripts/verify.sh`. Las siete se
  probaron **a la inversa**: 7 de 7 en rojo. `verify.sh` pasa de **120 a 127** pasos (122 sin Rust,
  120 sin Python, **115** con los dos).
- `examples/latencia-v91.json`, `examples/verbosidad-v91.json`, `examples/curva-calidad-tokens-v91.json`,
  `examples/curva-eje-v91.json`, `examples/ejes-cortos-v91.json`, `examples/capacidad-correcciones-v91.json`.
- `docs/operations/techo-v91.md` y `docs/operations/hardware-decision-v91.md`, que sustituyen a los de
  la ronda 90 con `superado_por`.

### Cambiado

- **El techo se recalcula** (R147): **+7,72, hacia arriba**, porque el suelo bajo. Un techo que crece
  porque la cifra de partida empeora no es una oportunidad: es deuda.
- **El hardware se re-decide** (R148): **esperar**, y a **23,45** puntos de la condicion 1 (capacidad
  56,55 frente a 80) en vez de a 17,06. La ronda **alejo** el hardware, y lo hizo a proposito.

### Sin cambios, y se declara

- **R38 sigue en `+2,00`.** Un umbral que se mueve para que un release quepa no es un umbral.
- **`capacidad_solo_tejido` sigue en 0,3750**: con respuestas cortas da **1,0000** con `p = 0,125`, que
  sigue sin ser medible (R126).
- **Las 21 etiquetas humanas siguen en 0 de 21** (R125): la etiqueta la pone una persona o el hueco
  sigue.

## [4.3.8] - 2026-11-10

> **La ronda 90 sube 0,93 por un solo concepto y mide 3,02 que no cobra.** No es una contradicción: es lo que cuesta
> tener una cifra defendible. La capacidad pasa de **68,92** a **69,85** y **no alcanza R38**, que
> pide `+2,00`: esto es un **parche**, no un minor, y el umbral **no se mueve**
> ([ADR 0181](docs/adr/0181-techo-estructural.md), [ADR 0182](docs/adr/0182-release-decision.md)).
>
> **Lo que sube es una sola cosa, y su 100 % es coste.** `cobertura_coste` pasa de **0,441031** a
> **0,671403** al recablearlo con **dos** células y con el denominador que **reproduce**: el `router`
> publicado era `13,0678`, de la ronda 82, y re-medido da **13,3790**. Con el que reproduce la cifra
> **baja** 0,016, y por eso es defendible. Las resueltas del banco **no cambian** (43 → 43) y los
> tokens bajan 2 674: el tejido no resuelve más, resuelve igual gastando menos.
>
> **Y lo que se midió con instrumento correcto no se cobra.** Tres ítems estaban medidos con
> instrumentos que los inflaban y al medirlos bien dieron menos: `calidad_del_banco` 0,5645 → **0,5265**,
> `latencia_p50` 0,5002 → **0,1472**, `tokens_por_tarea` 0,743 → **0,4921**. P1, P2 y P3 quedan
> **falsadas** y las tres bajadas se publican (R11). **Adoptarlas costaría −3,02 puntos y no se
> adoptan**: `examples/policies-ab-v39.json` no se ha tocado, así que la fórmula sigue leyendo los
> valores viejos. El precio queda escrito en `V90-1`, con su cifra, en vez de cobrado sin ablación.
> Por eso el **+0,93 de la ronda es uno solo** —`cobertura_coste`, +0,9215— y no un balance de subidas
> y bajadas: **7 de los 25 ítems (peso 0,25) siguen leyendo un instrumento retirado**, y eso se
> declara en vez de maquillarse.

### Añadido

- **`python/hecate/runtime/consulta_adaptativa.py`** — el tamaño de la consulta lo decide una función
  (`tamano_de_consulta`), no la constante `CONSULTADAS = 3`. Umbral **0,87**, techo **2**.
  El umbral no se eligió por ser el máximo del total: se eligió por ser **el único que es máximo en
  los dos bancos ciegos a la vez** (A: 0,87–1,00; B: 0,85–0,87), partidos por paridad del
  `sha256` del identificador y **sellados antes de medir**.
- **`scripts/measure-consulta-adaptativa-v90.py`** — tabla por `k`, barrido del umbral, **ablación**
  y atribución por peldaños. Cero generaciones: lee el volcado de 840 respuestas.
  Antes de construir la tabla **reproduce el pool de seis** (60 / 53 / 33 854) y se para si no cuadra.
- **`scripts/build-pool-v90.py`** — el pool con roles: dos `activa`, tres `reserva`, una `retirada`.
  R82 prohíbe recortar el sistema para subir la cifra: retirar cuatro células no es una mejora, es
  una resta.
- **`scripts/build-eje-cobertura-v90.py`** y **`build-eje-capacidad-v90.py`** — los ejes medidos a
  **cuatro** tamaños de consulta, con **control negativo propio a cada tamaño**: el de la ronda 86 se
  midió con `k = 3` y copiarlo sería un control que existe y no gobierna.
- **`examples/eje-cobertura-v90.json`** — estado **0,671403**, curva completa y `el_denominador` con
  los dos valores y el efecto de haber usado el que no reproducía.
- **`examples/pool-v90.json`**, **`examples/consulta-adaptativa-v90.json`**,
  **`examples/capacidad-remedida-v90.json`** (estudio, `entra_en_la_formula: false`).
- **Cuatro abiertos nuevos en el backlog** (`V90-1`–`V90-4`), cada uno con su cifra, su dueño y su
  criterio de cierre. El backlog queda en **8 de 15**, 0 huérfanos.

### Reglas nuevas de la puerta (R135–R141)

La puerta pasa de **113 a 120 pasos**, y los cuatro números viajan juntos (**120 / 115 / 113 / 108**). El cuarto se **deriva** (120 − 5 − 7): escrito a mano decía 107 y el hook ejecutó 108, tumbando el push de la fase 6.

- **R135** · el tablero se ordena por margen × antigüedad, y la cabecera tiene fuente vieja.
- **R136** · ningún ítem se alimenta de un instrumento retirado sin un ADR que lo declare.
- **R137** · la antigüedad de cada fuente se **calcula**, no se escribe a mano.
- **R138** · re-medir con otro instrumento declara los dos (`delta_del_instrumento` y
  `delta_del_sistema`).
- **R139** · la latencia se publica con **cinco** corridas, mediana, rango y **Δ mínima detectable**.
- **R140** · el tamaño de la consulta lo decide una función, y hay una ablación que la puede falsar.
- **R141** · la decisión de hardware lleva cifra y una recomendación explícita.

### Corregido

- **`_decidir_si_es_medible` escondía una bajada de 6 858 ms.** La condición `diferencia >= delta`
  declaraba `no medible` un empeoramiento de 6 858 ms y dejaba el `p50` en 2 859. R139.4 prohíbe
  afirmar una **mejora** por debajo del ruido; aplicado a una caída grande **esconde la bajada**, que
  es lo que R11 prohíbe. Ahora usa `abs()` y publica `direccion`.
- **R139 prometía cuatro comprobaciones y ejecutaba tres**: la cuarta (la aritmética) no corría, y por
  eso el defecto anterior pasó en verde. La autoprueba pasa de **9 a 11** negativos detectados.
- **`check-rules.py` estaba anclado a la ronda 89**: `LEDGER`, `presupuesto-generacion-v88.md` y
  `cadencia-v89.md`. Durante toda la ronda 90 la puerta validaba el libro del año anterior. Ahora
  deriva la ronda vigente del propio libro de obra.
- **R124 sumaba ejes no aditivos**: `2 × 5 × 43` daba 1 770 donde el documento dice 430. Ahora lee una
  fila `total` declarada.
- **R136 acusaba a los vecinos** por una regex codiciosa; **R137 contaba 21 de 25 ítems**;
  **R138 acusaba un artefacto que usa otro nombre de campo**; **R135 codificaba la afirmación del
  prompt** en vez de la causa (ADR 0179). Las cuatro las encontró la puerta, no el diff.
- **El libro de obra apuntaba a `docs/operations/`** tres artefactos que viven en `scripts/` y
  `examples/`. Lo cazó R129 en el paso 107 del push, que es exactamente para lo que existe.

### Medido, y no cobrado

- **`capacidad_solo_tejido` sigue en 0,375.** Con `sintesis_por_tipo` daría **0,500** (+0,750), pero el
  delta es **exactamente un paso** de la resolución (1/8), `p` sube de 0,7266 a **1,0** y falta la
  ablación que R106 exige. Un número que sube mientras su evidencia desaparece no es una mejora.
- **`calidad_del_banco` mide con un instrumento retirado.** La fórmula lee **0,5645** (juez de 1
  componente) y la ronda midió **0,5265**. Cobrarlo cuesta **−0,154** y cambiar la base a mitad rompe
  la comparabilidad: queda como `V90-1`.
- **`cobertura_coste` premia consultar menos.** Su curva es **monótona decreciente** en `k` (0,8605 en
  `k = 1` frente a 0,1743 en `k = 6`). Corregirlo exige reabrir el ADR 0118: queda como `V90-3`.
- **El tejido pierde las cuatro categorías por nota** (−4,66 a −7,52 puntos, 20 tareas cada una). No
  contradice que el pool de 2 resuelva **más** tareas: nota media y recuento de resueltas son dos
  conceptos, y cada ítem lee el suyo.

### Decidido

- **Esperar, no comprar todavía.** La condición A del
  [ADR 0061](docs/adr/0061-hardware-deferred.md) exige **cuatro** cosas a la vez y hay **dos**:
  `interfaces_de_primera` **1,000** (pedía 0,60) y cascada **20,8 tok / 0,6002** (pedía ≤ 25,0 con
  nota ≥ 0,60) sí; **capacidad 62,94 %** con los umbrales de `v4.1.0` frente a **80 %** no —y está
  **1,80 puntos más lejos** que cuando se escribió el ADR— y **motor 8 de 14** tampoco. El overhead
  medido en esta ronda (**35,94 ms** sobre una inferencia de **324 ms**, el 11 %) es un dato bueno y
  **no es una de esas cuatro condiciones**: presentarlo como «la condición que lo aplazaba» era el
  defecto, y está corregido en el ADR 0061 §«Consecuencias» de este mismo apartado.
  La cuenta queda hecha para la **condición B**, que decide el titular: **~$360 → +3,33 puntos**
  (`nodos_fisicos` 0,333 → 1,000), y deja `C3`/`C4` cerrados.
- **R38 no se mueve.** Sigue en **+2,00** desde 68,92. Seis atajos se consideran y se descartan uno por
  uno en `docs/operations/r38-v90.md`, y el más tentador —bajar el umbral— es el más destructivo.

### Lo que sigue sin medirse, y es legal

`medido: false` es un estado legal; repetirlo con la misma excusa no lo es (R124).

| hueco | estado | quién lo cierra |
| --- | --- | --- |
| 21 etiquetas humanas | `0 de 21` | una persona (R125) |
| calibración del juez (20 % de R84) | sin referencia humana | una persona |
| segunda célula de 3B | no medida | ADR 0171 |
| matriz A/B/C/D degenerada | 1 `Specialist` | R76 |
| arm64 real | nunca compilado | las dos placas |
| vía C | no medida | dos máquinas |

## [4.3.7] - 2026-11-09

> **La ronda implementa la quinta capacidad del intersticio y descubre que no basta.** La capacidad se
> queda en **68,92** y se dice en la primera línea: **Δ 0,00**, y R38 pide `+2,00`, así que esto es un
> parche y no un minor. Se implementó **corrección mutua** —la única de las cinco capacidades que no
> existía—, se midió sobre volcados reales con **cero generaciones nuevas** en tres de las seis fases,
> y el resultado se publica **aunque es negativo**: `fragil` por la ablación que decide (37 → 37),
> `resueltas_con_2_o_mas_celulas` **3 de 37**, y P4 falsada (**1 de 4** bancos, **0 de 4** con el test
> propio del método).

### Añadido

- **`python/hecate/runtime/verificador.py`** — corrección mutua. No promedia: **descarta** la
  candidata que las demás corrigen. Tres condiciones obligatorias, y la tercera se **midió** y cambió
  el diseño: exigir unanimidad hacía que con tres células ninguna pudiera pasar nunca y la única
  salida fuera el fallback.
- **`verificador_matematicas.py`** — cuenta, rango y reparto, con evaluación por descenso recursivo
  (sin `eval`).
- **`verificador_razonamiento.py`** — conclusión, universal contra negativo y circularidad, comparando
  por **raíz** de palabra.
- **`verificacion_cruzada`**, séptima estrategia de `agregacion.py`.
- **37 tests** en `tests/python/test_verificador_v89.py`, con el control del oráculo (0 lecturas de la
  referencia) y el de R95 (`celulas_usadas == 1` nunca compone), probados **a la inversa**.
- `docs/operations/verificador-protocolo-v89.md`, `docs/benchmarks/verificacion-v89.md`,
  `docs/benchmarks/pool-v89.md`, `docs/benchmarks/banco-compuesto-v89.md`,
  `docs/benchmarks/manifestacion-v89.md`, `docs/benchmarks/ganancia-por-categoria-v89.md`.
- ADR **0168–0173**.

### Medido

- **Verificación contra consenso y selección**, sobre 100 tareas reales: **37 / 35 / 37**. La
  verificación empata con la selección y gana 2 al consenso.
- **Ablaciones (R106)**: quitar el verificador deja **37 donde había 37** → `fragil`. La ablación de
  una sola célula baja a 35 y **no se usa para declarar efecto**: mide el pool, no el método.
- **El pool, célula a célula** (140 tareas × 6 células): el pool de **2** resuelve **63** y el de
  **6**, **60**. Cuatro células arrastran; `smollm2-135m` da **8/140** con **10 618 tokens**.
- **`qwen2.5-coder-1.5b`**, que estaba en disco sin entrar en el arnés, se midió con **140
  generaciones**: 53/140 sola, pero **Δ −3** en el pool de 2 → **queda fuera con la cifra**.
- **Los cuatro bancos compuestos** (219 tareas, **0 generaciones nuevas**): la verificación bate al
  consenso en los cuatro (15 vs 10) y **confirma en 0 de 4** con su test de signos.
- **El ítem** sube de `0,028689` a **`0,032787`**; sigue confirmando **1 de 4** y la condición de
  `0,53` sigue siendo imposible con una o dos confirmaciones (ADR 0165, confirmado en ADR 0172).

### Corregido

- **`verify.sh` paso 4 se callaba al fallar.** `set +e` **no desactiva `trap ERR`**: en cuanto `pytest`
  devolvía 1 —que es lo que el paso quiere *leer*— el trap hacía `exit 1` antes del diagnóstico. Costó
  **tres** corridas de 16-27 minutos (fases 0, 1 y 3). Arreglado con `trap - ERR` y vuelto a poner
  después; **probado a la inversa** en `scripts/autoprueba-trap-err.py`.
- **`check-rules.py` moría con la salida de `git grep` en UTF-8**: decodificaba con cp1252 y lanzaba
  `UnicodeDecodeError` en vez de contestar. Ahora fuerza `encoding="utf-8", errors="replace"`.
- **El comparador de aciertos solo entendía referencias numéricas**: 60 de 100 tareas son de texto y
  salían **cero resueltas en las tres políticas**. El empate perfecto era del comparador.
- **El patrón de reparto no leía cifras en letras**: «cinco cajas de treinta» pasaba el control por no
  poder leerla.
- **`se_contradice` no partía por conjunciones** y comparaba palabras exactas: dos cuantificadores en
  la misma oración se descartaban por construcción, y «nodos» contra «nodo» no se veía.

### No cambia

- **R38 sigue en `+2,00`.** No se mueve ningún umbral: ganancia por categoría ≥3 con ≥+6 (**1 de 3**),
  correcta 0,70, κ ≥ 0,40, R71 intacta.
- **La coherencia sigue fuera de la fórmula** (R121): su artefacto nuevo cambia de **denominador** y no
  se compara con el retirado.
- **Las 21 etiquetas humanas siguen vacías** (R125). Es un hueco declarado con dueño y criterio, no un
  cero.

## [4.3.6] - 2026-11-16

> **La ronda no sube la cifra: hace que el proceso no pueda mentir y mide lo que llevaba tres rondas
> prometiendo.** La capacidad se queda en **68,92** y se dice en la primera línea. Se ejecutan **360
> generaciones** (240 de composición + 120 de creatividad) que las dos rondas anteriores habían
> diferido con la misma excusa, y el resultado se publica **aunque es negativo**: P2 falsada (`0`
> victorias, `9` derrotas), P3 falsada (versatilidad `0,0000`) y R115 sin llegar (`0` de 3
> categorías). La única predicción cumplida, P4, se publica con su letra pequeña.

### Añadido

- **Seis reglas nuevas** (R122–R127), pasos **100 a 105** del gate: la puerta corre en un **worktree
  sobre el commit** (R122), un concepto tiene **una** cifra (R123), el presupuesto de generación se
  declara **y se ejecuta** (R124), la etiqueta humana **no la pone el sistema** (R125), cada eje
  declara su **resolución** (R126) y el push va **por fase con preflight por commit** (R127).
- **`scripts/preflight.sh`**: seis comandos en **7,7–10,5 s** frente al límite de 90 s, con los
  milisegundos de cada uno y el rojo en **8 976 ms** cuando `ruff` está roto.
- **`scripts/gate-worktree.sh`**: `--check`, `--push`, `--autoprueba`, `--limpiar`. Deriva el worktree
  de `git rev-parse --git-common-dir` y crea la junction `data/` porque un worktree enlazado **no
  hereda nada**.
- **`scripts/push-lock.sh`**: candado atómico con `mkdir`, `--simular` y retirada del huérfano solo
  tras 10 s sin proceso vivo.
- **`scripts/check-fase.py`**: cada ticket `cerrado` de una fase tiene su artefacto, comprobado con
  `test -e` sobre la ruta real.
- **`scripts/measure-banco-sellado.py`**: adaptador único para todos los bancos sellados; prueba **las
  dos** construcciones de sello (ADR 0144 y ADR 0141) y publica cuál reproduce.
- **`scripts/auditar-juez.py`**: matriz 3×3, acuerdo observado, `pₑ` y **κ**; se niega a calcular con
  etiquetas ausentes.
- **`docs/operations/resolucion-ejes-v88.md`** y **`docs/benchmarks/manifestacion-v88.md`**: la
  resolución de cada eje y la resta que ordena la ronda, **Σ = 1,79 < 2,00 = R38**.

### Cambiado

- **`verify.sh` resuelve `commondir`**: un worktree enlazado no tiene `$gitdir/objects` y la puerta se
  negaba a correr exactamente donde R122 la manda.
- **`verify.sh` ya no imprime `pass` en la rama «hueco declarado»**: `regla_con_hueco()` distingue un
  hueco declarado de una comprobación superada.
- **Contador de ejecutados y saltados** que falla si el worktree salta tests que el árbol principal
  no salta. Antes el worktree corría `874 passed, 4 skipped` frente a `878` y decía verde.
- **`regla_127` cuenta `| **Fase`** y no `| **`: veía **8 fases donde hay 6**.
- **`measure-emergence.py`** captura `RuntimeError` por tarea (un timeout perdía 20 filas) y acota
  `ms` a `TIMEOUT_S*1000*2` con `ms_acotado: true` (una fila publicó 19 358 080 ms).

### Corregido

- **Catorce defectos del proceso nuevo**, todos encontrados **ejecutándolo**. Los tres primeros
  habrían dejado la puerta verde sin verificar nada: la puerta no corría en el worktree, el acta
  entera en verde de la Fase 0 salía roja con sus 8 tickets, y el candado de push borraba un candado
  **vivo**. El gate **se callaba al fallar** (`cat` del log abortaba con `set -e`) y costaba 27
  minutos repetidos leer una línea.

### Notas

- **No se emite `v4.4.0`**: R38 exige `+2,00` y hay `0,00`. Emitir un minor «porque el proceso
  mejoró» es la trampa de la ronda 87 con otra ropa.
- **Los huecos siguen declarados**: 21 etiquetas humanas del juez (`examples/juez-etiquetas-v88.json`,
  R125), la calibración del juez, el segundo banco de creatividad y la segunda célula de la familia
  3B.

## [4.3.5] - 2026-11-09

> **La ronda no busca capacidad: busca que el instrumento deje de mentir y que el banco tenga piezas.**
> La cifra **baja** de 70,47 a **68,92** en dos actos y los dos se publican. El eje de `coherencia`
> llevaba aportando **1,125 puntos** con su propio control negativo en `efecto real (negativo)` —la
> señal es peor que el azar— porque la fórmula leía `estado` y nunca `entra_en_la_formula`. Y el eje
> de capacidad valía 0,4444 medido con el juez que leía el último número; con el juez que lee la
> respuesta final vale **0,3750**. Ningún ticket ha empeorado el binario: lo que cambió es **qué se
> cuenta y con qué se mide**.

### Cambiado

- **`compute-capacity.py` lee `entra_en_la_formula`** (R121). Un eje cuyo control lo retira aporta
  **0** y su fuente lo dice con esas palabras. El peso **no se redistribuye**: repartirlo subiría la
  cifra por haber quitado un sumando. Un flag ausente cuenta como `true` y lo declara; el desenlace
  manda sobre el flag si los dos discrepan.
- **Tolerancia del paso 26: 1,0 → 0,05**, con control negativo del propio paso. Con 1,0 el gate
  pasaba mientras `real-progress.md` decía 70,38 y el cálculo daba 70,47.
- **Tres ejes se recablean a `eje-*-v87.json`**, re-medidos con el juez corregido. `cobertura_coste`
  **no** se recablea: su artefacto `v86` es el único que lleva el recableado del numerador a
  `sintesis_por_tipo` (R113), y el genérico lo desharía en silencio.
- **`measure-ejes-v82.py` y `build-ejes-v82.py` aceptan `--salida`**, para re-medir sin reescribir un
  artefacto fechado.

### Añadido

- **Dos bancos componibles** (R116): `banco-matematicas-v87.json` y `banco-razonamiento-v87.json`,
  20 tareas cada uno, 3 piezas por tarea con su partición escrita a mano, **0 no componibles** al
  auditar. Sellados antes de medir.
- **`scripts/check-banco-componible.py`** (R116): audita la estructura y declara **lo que no**
  comprueba —que una célula sola no resuelva la tarea es medición, no auditoría—.
- **`scripts/measure-banco-creatividad.py`** (R119): adaptador fino sobre `measure-emergence.py` que
  verifica el sello antes de medir.
- **Seis pasos nuevos** en el gate, 94 a 99 (R116 a R121). Contadores **99 / 93 / 91 / 80**.
- **Cuatro tests nuevos** de R121 en `tests/python/test_capacity.py`, entre ellos el que comprueba
  que el mismo `estado: 1.0` **sí** suma con el flag a `true`: sin él, el test del flag se satisface
  devolviendo siempre cero.

### Corregido

- **Un test inestable que no era del test.** `un_anuncio_de_gossip_hace_que_el_router_conozca_al_par`
  esperaba `502` y recibió **`200`** con el JSON de un par falso **ajeno**. El puerto `65000` está
  dentro del rango efímero de Windows (**49152–65535**), así que otro test que hace `bind(0)` puede
  recibirlo: el reenvío "a un puerto cerrado" acertaba el par de otro test. Arreglado **sin marcar
  nada** (R9): un helper retiene el puerto y cierra sin hablar HTTP. Determinista, 0,23 s y **cinco
  corridas seguidas en verde** (ADR 0152).
- **El sello del banco de creatividad ahora se recalcula.** La construcción del ADR 0141 usa JSON
  compacto (`separators=(",", ":")`); con los separadores por defecto de `json.dumps` el sha256 no
  reproducía `f5801659…`, así que el sello publicado no era comprobable. Es el mismo defecto que el
  ADR 0150 con otra ropa: una afirmación sin el comando que la comprueba.
- **ADR 0150**: errata del ADR 0141, cuya condición decía «el script existe y el banco está sellado —
  las dos cosas ciertas hoy». El banco sí; el script no existía.

### Declarado, no medido

Cuatro huecos llevan `medido: false` con su motivo y una `propuesta_con_ADR` de cinco campos, en vez
de un número inventado: la auditoría externa del juez (21 etiquetas humanas a ciegas), la medición de
composición (240 generaciones) y la de creatividad (120). El cuarto, la versatilidad, sigue bloqueado
por hardware.

## [4.3.4] - 2026-11-09

> **Los tres defectos que `4.3.3` dejó declarados están ahora medidos, y dos de las tres mediciones
> dicen que la premisa era generosa.** El juez leía el último número: cierto, pero en referencias
> que de verdad son un número **no recupera ninguna** de las 18 respuestas con el dato fuera de
> posición. El defecto real era otro —la rama numérica entraba en referencias de **código**— y es el
> que arregló el cambio. Cinco categorías daban cero: **ninguno de los seis métodos** las mueve,
> porque el banco no trae los pasos. Y la proyección de +0,12 era optimista: se midió **+0,0821**, y
> el desvío **es exactamente** el acierto que el juez corregido retira.

### Añadido

- **`respuesta_final()` y `referencia_es_numero()`** en el juez de corrección (R111). La conclusión se
  lee por **marcador**, luego por **número afirmado** (`es`, `da`, `=`) y luego descartando los
  **mencionados** (`línea 42`, fechas). La rama numérica sólo entra si la referencia es un número con
  hasta dos palabras de etiqueta: `calculator 12` sí, `for i in range 10` no.
- **`plano_con_signos()`**: los patrones se buscan **conservando la puntuación**. Sin eso, `=` y `*`
  desaparecen y `4 * 5 = 20` se lee como `es 4` — medido, empeoraba 5 tareas de matemáticas.
- **`scripts/measure-juez-final-v86.py`**, **`measure-fragmentos-v86.py`**,
  **`build-eje-cobertura-v86.py`**, **`build-banco-creatividad-v86.py`**.
- **`examples/{juez-final,fragmentos,eje-cobertura,banco-creatividad}-v86.json`**.
- **Cinco comprobaciones** en `check-rules.py` y cinco pasos en `verify.sh` (**88 → 93**):
  `--solo-juez-final`, `--solo-pasos`, `--solo-proyeccion-v86`, `--solo-banco-creatividad`,
  `--solo-ganancia-categoria`.
- **ADR 0138 a 0143** y siete documentos de medición.

### Corregido

- **Un falso positivo del instrumento retirado.** `c05/qwen2.5-0.5b` puntuaba **1,00** porque el
  último número de su texto (32) coincidía con el `32` de `i32` en la referencia. Ahora se puntúa por
  palabras clave: **0,60**. El juez corregido es **más estricto**: el banco pasa de 98 a 97.
- **La contención ya no se aplica a referencias numéricas.** Como prueba de subcadena, `12` aparece
  dentro de `12.5`: daba 1,0 a `12.5 6.25 3.125` frente a una referencia `12`.
- **Dos bugs propios en el detector**, corregidos al ejecutar los tests: `normalizar()` partía `1,5`
  en dos números, y el fallback anulaba la degradación de números mencionados.

### Sin cambios, y se dice

- **La capacidad sube 0,09 puntos** (70,38 → 70,47). **R38 exige +2,00: no se cumple.** `v4.3.4`.
- **La síntesis pierde un acierto** con el juez corregido (+6 → **+5**), y sigue viva en los dos
  bancos (+2 y +3). Un acierto de seis era artefacto del último número.
- **La ganancia sigue en 2 categorías** (`depuracion` +3, `codigo` +2). R115 pedía ≥3 y **no se
  cumple**; el umbral no se mueve.
- **`creatividad` no se mide**: el banco está construido y sellado, y la medición exige 120
  generaciones que la ronda no corre.

## [4.3.3] - 2026-11-09

> **La ronda 85 mide la única palanca que actúa donde no hay acuerdo, y la mide de verdad.** La
> síntesis de fragmentos gana **+6 tareas de 140** sobre la ablación (`p = 0,0352`, potencia
> `0,989`), y el efecto vive en **los dos bancos ciegos** (+3 y +3). Lo que **no** hace es mover la
> capacidad: `cobertura_coste` no se recablea en la misma ronda en que se mide la palanca, porque
> medir y calificar a la vez es el defecto que R38 existe para impedir. **Δ = 0,00** frente a
> `v4.3.2`, así que el release es `4.3.3` y no `4.4.0`.

### Añadido

- **Síntesis de fragmentos con la conclusión al final.** `agregacion.fusion_conclusion` ordena los
  fragmentos por apoyo y deja el **más corroborado al final**, que es donde la ruta de corrección
  lee la conclusión. `sintesis_por_tipo` lo aplica **sólo** donde la referencia tiene varias piezas
  y delega en `seleccion` donde la referencia es un valor. La lista `TIPOS_INDIVISIBLES` vive en el
  módulo, no en el medidor, para que no se ajuste a la medición
  ([ADR 0136](docs/adr/0136-synthesis-by-type.md), R105).
- **`scripts/measure-fragmentos-v85.py`** con **cuatro controles**: ablación, restricción,
  permutación y estabilidad por banco. Escribe `examples/fragmentos-v85.json`.
- **Tres comprobaciones nuevas** en `check-rules.py` y tres pasos en `verify.sh` (**85 → 88**):
  `--solo-sintesis-tipo` (R105), `--solo-ablacion` (R106), `--solo-dos-bancos` (R107).
- **ADR 0137** con las **tres cifras** del delta de capacidad (−1,26 contra `v4.1.0`, +6,90 de
  definición, −4,03 contra `v4.3.0`), cada una con su pregunta y su regla.

### Corregido

- **Un fragmento concatenado en el orden de aparición empeora 82 de 140 tareas.** La causa medida no
  es la concatenación: es que el juez compara la **última** cifra. Exigir apoyo 2 para que un
  fragmento entre empeora **aún más** (119 de 140): el filtro no es lo que compone, el **orden** lo es.
- **La coherencia no sube y se declara.** `sintesis_por_tipo` da **0,3262** frente a **0,3333** de la
  selección. Contar como supervivientes todas las células que aportan un fragmento de apoyo 1 habría
  dado **1,0 regalada** — el error de la ronda 80.

### Sin cambios, y se dice

- **`cobertura_coste` sigue en 0,4205** y la **capacidad en 70,38**. La proyección con el eje
  recableado es +0,12 puntos, y se verifica en la ronda 86 (T21), no aquí.
- **`versatilidad` sigue en 0,0000**: el segundo `Specialist` está bloqueado por hardware (R85).

## [4.3.2] - 2026-11-08

> **La cifra que el `4.3.1` publicó como «coherencia peor que el azar» era un artefacto del
> instrumento.** Se retracta la lectura, no la cifra ni la premisa del tejido. La errata completa,
> con la cita del código y la aritmética, está en
> [`docs/benchmarks/errata-coherencia-v83.md`](docs/benchmarks/errata-coherencia-v83.md).

### Corregido

- **Coherencia · `usadas / consultadas` → `supervivientes / consultadas`.** El cociente anterior
  contaba las respuestas **idénticas a la elegida**, y como la elegida es siempre una de las
  consultadas tenía **suelo `1/3` por construcción** y **subía cuando el pool era más redundante**.
  Su control negativo no barajaba ese estadístico: lo sustituía por `randint(0, 3)`, de media 1,5.
  La comparación publicada no era entre el tejido y el azar, sino **entre dos definiciones**
  ([ADR 0125](docs/adr/0125-coherence-vs-random.md), R93).
- **La agregación ya compone.** `elegir_del_tejido` **elige** una respuesta de las tres consultadas y
  descarta las otras dos; medido, `supervivientes = 1` en todas las políticas. El nuevo módulo
  `python/hecate/runtime/agregacion.py` añade consenso numérico, consenso textual y unión corroborada,
  **sin llamar a ningún modelo**: la coherencia pasa de **0,3333 a 0,5500** en el banco ciego 1 con
  **los mismos aciertos y los mismos tokens** (R95).
- **La errata sustituye la cifra en el informe afectado**, que ahora apunta a ella en vez de citar
  `0,3750` frente a `0,5208` como vigente (R98).

### Añadido

- **ADR 0125 a 0129** — R93 (coherencia con supervivientes), R94 (`Specialist` con modelo distinto),
  R95 (agregación que compone), R96 (juez de corrección), R97 (diagnóstico antes de atacar).
- **Cinco comprobaciones nuevas** en `check-rules.py` y seis pasos en `verify.sh` (**79 → 85**):
  `--solo-coherencia-supervivientes`, `--solo-specialist-distinto`, `--solo-agregacion-compone`,
  `--solo-juez-correccion`, `--solo-diagnostico-antes` y `--solo-errata`.
- **`docs/operations/diagnostico-coherencia-v83.md`** con la causa raíz declarada y **tres de los
  cuatro bugs del enunciado falsados con su medición**.

### Lo que se falsó, y por qué se dice

| bug declarado | veredicto |
| --- | --- |
| la política de selección prioriza el coste bajo | **falsado**: no hay función de coste en la ruta medida |
| los dos `Specialist` son el mismo modelo | **falsado**: `llama-3.2-3b` y `qwen2.5-3b`, con nichos distintos |
| el juez mide acuerdo y no corrección | **falsado**: **100 %** de verificación factual, **0 %** de coseno en 140 tareas |
| la agregación elige y no compone | **confirmado**: 1 contribución superviviente de 3 consultadas |

**La cobertura no sube.** `consenso_numerico` da 5,4952 frente a 5,4952 de la selección en el banco 1
—idéntico— y el tejido sigue en **0,42× y 0,52× la cobertura del router**. Componer corrobora el error
igual que el acierto: subir la cobertura exige **síntesis**, que cuesta una generación por tarea y
queda declarada como `propuesta_con_ADR` con su coste y su condición de desbloqueo.

## [4.3.1] - 2026-11-07

> **La cifra baja porque el instrumento es mas honesto.** La ronda 82 mete los cuatro ejes de
> manifestacion en la formula de capacidad con **0,15 de peso**, medidos sobre **dos bancos ciegos
> disjuntos y sellados antes de medir**. El efecto es **negativo** y se publica: **74,41 % -> 70,38 %
> (-4,03)**. R38 exige +2,00 y hay -4,03, asi que el release es `v4.3.1` y no `v4.4.0`
> ([ADR 0120](docs/adr/0120-r38-reformulated.md)).

### Lo que ha cambiado

| | `v4.3.0` | `v4.3.1` |
| --- | ---: | ---: |
| items en la formula de capacidad | 22 | **25** |
| los cuatro ejes de manifestacion | **fuera** | **0,15 de peso** |
| bancos de medida | no ciegos | **dos, disjuntos, sellados con sha256** |
| control negativo por eje | no | **cuatro, con su desenlace** |
| capacidad | 74,41 % | **70,38 %** |

### El desglose de los cuatro ejes

| eje | peso | estado | control negativo |
| --- | ---: | ---: | --- |
| capacidad | 0,06 | **0,4444** (4/9) | `efecto real` |
| cobertura/coste | 0,04 | **0,4205** | `efecto real` |
| coherencia | 0,03 | **0,3750** | **`efecto real (negativo)`**: 0,3750 contra 0,5208 de azar |
| versatilidad | 0,02 | **0,0000** (0/2) | `fragil` |

### Anadido

- **`scripts/build-blind-banks-v82.py`** — dos bancos disjuntos (80 y 60 tareas) con `sha256` fijado
  **antes** de medir. El script se niega a correr si el sello no cuadra.
- **`scripts/measure-ejes-v82.py`** — mide los cuatro ejes sobre las 840 respuestas ya volcadas, sin
  llamar a ningun modelo, y aplica **un control negativo por eje**.
- **`scripts/build-ejes-v82.py`** — un artefacto por eje con su `formula`, sus `valores`, su `sello` y
  el desenlace de su control. Es el unico sitio donde se normaliza.
- **`docs/adr/0118` a `0123`** — R88 (cuatro ejes en la formula), R89 (ruta pedida frente a
  artefacto), R90 (R38 contra el release donde cambio), R91 (dos bancos ciegos), R92 (control
  negativo por eje) y 0123 (decision de release).
- **23 documentos de la ronda 81** que se habian consolidado sin ADR.

### Corregido

- **`tareas_resueltas` se elimina de la formula**, no se deja en 0,00. Un item con peso cero sigue
  ocupando una fila del desglose y da la impresion de que mide algo.
- **El reparto de pesos sumaba 0,17** en el primer intento y dejaba la suma en 0,98. Lo delato la
  columna `peso` al pie del desglose. Ahora suma **1,00 exacta** y un check lo exige.
- **La coherencia cambia de denominador**: era `consultadas / disponible` = 3/6, una **constante de
  diseno** que su control negativo no podia mover. Pasa a `usadas / consultadas`.

### Known issues

- **Los 60 tickets de la ronda estan cerrados o falsados**, 0 prohibidos y 0 aplazados.
- **Los bancos de la fase 3 son ciegos a medias**: sellados antes de medir (respecto a la
  seleccion) pero las respuestas ya existian (no respecto a la generacion). Declarado en el
  [ADR 0121 §7](docs/adr/0121-blind-banks-v82.md). Los de la fase 2 si son ciegos respecto a la
  generacion: `respuestas_generadas: false` en el artefacto sellado.
- **R38 no se cumple**: -4,03 contra el umbral de +2,00.
- **Los dos ataques al cuello de capacidad fallaron**: composicion por nicho dio `artefacto`
  (`solo_router = 0`) y la cascada dio `fragil` (-55 % tokens, -2 aciertos). Los dos estan en
  [`docs/benchmarks/eje-capacidad-v82-final.md`](docs/benchmarks/eje-capacidad-v82-final.md).

### La ronda 81, que llego sin release

> **Esta seccion estaba encabezada `## [4.4.0] - 2026-11-07` y se corrige aqui.** Nunca se
> publico: R38 exige +2,00 contra el release donde cambio el instrumento y no se cumplia, asi
> que el ADR 0117 se corrige con el [ADR 0120](docs/adr/0120-r38-reformulated.md) y la version
> emitida es **`v4.3.1`**, que contiene la ronda 81 y la 82. El trabajo se conserva entero;
> el numero de version que no existio, no.

> **El bus está dentro, y la cifra dice cuánto.** La ronda 80 entregó las cinco capas de comunicación,
> las midió y **dejó `ingress.rs` sin importarlas**: el eje de capacidad salió **0 solo-tejido / 22
> solo-router** con `p = 4,77e-07`, porque el tejido pagaba el coste de la coordinación sin usarla.
> Esta ronda cablea el bus, arregla el juez y mide la premisa por primera vez con el sistema que la
> premisa describe.

#### Lo que ha cambiado, y lo que no

| | `v4.3.0` | `v4.3.1` |
| --- | ---: | ---: |
| capas en el camino HTTP | **0 de 5** | **3 de 5** por petición |
| juez | 1 componente | **3 componentes** (40/40/20) |
| `Specialist` | 1 | **2** con nichos distintos |
| capacidad | 0 / **22**, `p = 4,77e-07` | **4 / 12**, `p = 0,0768` |
| cobertura contra el router | **7,87× a su favor** | **1,04×** |

**El tejido no ha ganado: ha dejado de perder de forma demostrable.** El `p` pasa de 4,77e-07 en
contra a 0,0768 sin significación. **La capacidad global no se mueve: 74,41 %.** Un instrumento mejor
no es una capacidad más, y R38 se cumple igual contra `v4.1.0` (+2,76).

#### Añadido

- **`crates/core/hecate-node/src/cableado.rs`** — el bus dentro del camino: `BusDelTejido` con las
  cinco capas, contadores por capa y `missing_layer` en `/health`. 15 tests unitarios.
- **`crates/core/hecate-node/tests/bus_cableado.rs`** — 4 tests de extremo a extremo que arrancan el
  nodo, comprueban el bus en **cero** antes de la petición y en **positivo** después.
- **`python/hecate/runtime/task_judge.py`** y `task_judge_components/` — corrección (verificación
  exacta, contención, keywords), razonamiento (estructura, cierre, consistencia) y calibración (ECE
  por tramos). Pesos 40/40/20 declarados antes de medir.
- **`scripts/measure-bus-overhead.py`** — A/B intercalado con `HECATE_BUS=0`, con Δ mínima detectable.
- **`scripts/measure-judge-v81.py`**, **`measure-specialist-v81.py`**, **`measure-capacity-v81.py`**,
  **`measure-manifestacion-v81.py`** — las cuatro mediciones de la ronda.
- **`scripts/test-negative-control-r81.py`** — 5/5 reglas nuevas saben fallar.
- **ADRs 0112–0117** y los informes de `docs/benchmarks/`.

#### Corregido

- **`state_sync` contaba solo los estados aceptados.** En un nodo sin pares no entra ninguno, así que
  la capa aparecía en cero y no se distinguía «no corre» de «no hay células». Lo encontró el test de
  extremo a extremo en su primera ejecución.
- **Una fuga de datos en la medición de capacidad.** La primera versión elegía la respuesta con la
  nota del juez sobre la tarea que estaba midiendo: `6 / 0`, nivel `manifiesta`, **falso**. Corregida
  a *Self-Consistency* puro.
- **La prueba binomial miraba la cola equivocada** (daba `p = 1,0` donde el valor es `0,0768`).
  Validada contra la cifra ya publicada de la ronda 80.

#### Cambiado

- **`verify.sh`: 69 → 74 pasos** (68 sin Rust, 66 sin Python, 55 con los dos).
- **R83–R87** en `scripts/check-rules.py` con sus cinco `--solo-*`.

## [4.3.0] - 2026-11-07

> **La pregunta cambia, y con ella la respuesta.** La ronda 79 midió **un** eje —«¿el tejido acierta
> más en la misma tarea con el mismo umbral?»— y publicó `artefacto`. Ese veredicto es correcto **para
> esa pregunta** y no es la conclusión del proyecto. R82 declara que la superioridad del tejido —suma
> más intersticio— es **consecuencia lógica** de su definición, y ordena medir **cuánto se manifiesta**
> en cuatro ejes.

### Los cuatro ejes, medidos

| eje | cifra | referencia | nivel | cuello |
| --- | --- | --- | --- | --- |
| **capacidad** | 0 solo-tejido / 22 solo-router · bancos ciegos **3/50** y **1/59** con célula en 0 | el consenso pierde; la composición gana sin significancia | `manifiesta parcial` | **juez** |
| **cobertura** | **1,2215** tareas/1 000 tok | router **9,6079** | `no manifiesta` | **coordinación** |
| **coherencia** | **0,5000** (3 de 6 células) | router **0,1667** | **`manifiesta`** | — |
| **versatilidad** | **0** categorías ganadas | se exigen 2 | `no manifiesta` | **pool** |

**Un eje manifiesta, uno parcial, dos no.** Y el que manifiesta lo hace **por aritmética**: pasar de
consultar 1 célula a 3 es 0,1667 → 0,5, y eso no lo puede producir un juez generoso.

### Lo que entra: el bus de células

`crates/core/mesh-worker-net/src/cellbus.rs` — **20 tests**. Las cinco capas de R77, con su latencia
medida en el ciclo completo (construir, serializar, parsear, aplicar):

| capa | mediana | Δ mínima | objetivo | relación |
| --- | ---: | ---: | ---: | ---: |
| state sync | 8,30 µs | 0,213 µs | 20 ms | 0,04 % |
| hypothesis broadcast | 6,80 µs | 0,153 µs | 5 ms | 0,14 % |
| shared KV (1 KiB) | 266,50 µs | 9,940 µs | 50 ms | 0,53 % |
| consensus loop | 15,40 µs | 0,473 µs | 100 ms | 0,02 % |
| self-correction | 10,40 µs | 0,087 µs | 200 ms | 0,005 % |

**5 de 5 cumplen.** R77 exige 3. **El bus no es el cuello de botella: el criterio de agregación sí.**

### El instrumento se arregló a mitad, y se publica

La primera medición dio medianas de **0,0003 ms** con rangos del **900 % y 2 375 %**. Ese instrumento
no mide: es ruido del planificador sobre 0,4 µs. Se rehízo midiendo el ciclo completo en
microsegundos, con la **Δ mínima** (`2σ/√n`) al lado. Es la lección del ADR 0097 aplicada **antes** de
publicar, no después.

### Un denominador equivocado, detectado y publicado

La primera versión del eje de cobertura dividía los tokens **de las tareas resueltas**, no los de
todas. Daba «el tejido gana» (43,80 contra 104,08) y **era falso**: premiaba fallar barato. Con el
denominador correcto el resultado se invierte a **1,2215 contra 9,6079**.

Es la segunda vez que un cociente con el denominador elegido **después** de ver el numerador da la
respuesta contraria (la primera fue el banco que crecía en la ronda 78). La defensa que funciona es
declarar el denominador en el ADR **antes** de medir.

### Lo que **no** entra, y por qué

- **El bus no se cablea en `ingress`.** Existe, tiene tests y latencia medida; el camino HTTP sigue
  siendo el router. Cablearlo cambia qué responde el binario y R8 exige un **A/B intercalado** que va
  a la ronda 81.
- **La capacidad no se mueve: 74,41 %.** Un instrumento mejor no es una capacidad más. R38 cumple con
  **+2,76** contra `v4.1.0` con los mismos umbrales.
- **El segundo `Specialist` no aparece**: no hay modelo candidato en disco (ADR 0105), y añadir una
  célula sin nicho bajaría la coherencia de 1/6 a 1/7 sin ganar una categoría.

### Seis reglas nuevas y seis pasos de puerta

R77 comunicación · R78 cuatro ejes · R79 cobertura por cómputo total · R80 coherencia con umbrales
0,3/0,5 · R81 versatilidad en categorías y formatos · R82 superioridad por construcción, que
**prohíbe «artefacto» como veredicto** y exige nivel, cuello y plan por eje.

`verify.sh`: **63 → 69 pasos** (64 sin Rust, 62 sin Python, 52 con los dos).

### Cierre

**70 de 70 tickets en estado válido**: 62 `cerrado`, 3 `falsado`, 5 `propuesta_con_ADR`, **0
prohibidos**. 126,5 h estimadas y 72,4 h reales.

## [4.2.1] - 2026-11-06

> **El veredicto es `artefacto`, y es la entrega más importante del proyecto hasta ahora.** La tesis
> central —«el organismo supera a su mejor célula»— **no se reproduce en ningún banco construido sin
> saber el resultado**. Dos bancos ciegos, sellados con `sha256` antes de medir: **3 de 50
> (`p = 0,125`)** y **1 de 59 (`p = 0,500`)**. Y el control negativo —barajar `requires`— alcanza
> **exactamente el valor real en los dos**: 3 contra 3 y 1 contra 1. Un instrumento cuyo barajado
> reproduce la señal no está midiendo la señal.
>
> **Por qué es un parche y no una versión menor:** porque esta ronda no entrega una capacidad, **retira
> una afirmación**. R38 sigue cumpliendo (**+2,76** contra `v4.1.0` con sus umbrales) y R51 también
> (68 de 68 tickets en estado válido), así que la capacidad no obliga a parche; **lo obliga el
> veredicto**, y el criterio del release lo dice sin ambigüedad.

### Lo que entra: dos bancos ciegos, y con ellos la primera replicación honesta

| banco ciego | fuente | `sha256` | reales | tejido | célula | `p` | control |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | vida cotidiana | `69c880a4…` | 50 | 3 | 0 | **0,125** | **3** |
| 2 | tecnología y deporte | `32330d9a…` | 59 | 1 | 0 | **0,500** | **1** |

Las fuentes se escribieron **antes** de construir, no contienen **ninguna** tarea de
`judge-tasks.json` —ni por texto ni por tupla de enteros— y los dos bancos **no comparten ninguna tarea
de origen**. 98 tareas por banco, 49 orígenes, 4 usos por origen, cero pares con categoría repetida.

### Lo que se descubre al mirar la genealogía

**Los siete bancos anteriores son superconjuntos unos de otros**: los 40 pares del banco de 40 están
íntegros en el de 61, los 61 del de 61 están íntegros en el de 76, y el banco de validación de 68
contiene 48 de los 49 pares del de 49. **No había ni una replicación independiente en el
repositorio.** Confirmar en un banco más grande era confirmar el anterior.

Y la potencia no era el problema: el banco de 61 tenía **0,844** de potencia para la tasa que
reportaba. Observar `≤ 1` acierto en 49 tareas con esa tasa tiene `p = 0,0187`: las dos tasas son
**estadísticamente incompatibles**, no «una con pocas tareas».

### Lo que entra en el instrumento

- **`scripts/build-blind-bank.py`** — construye y sella bancos ciegos con una regla de emparejamiento
  puramente estructural, auditable y reproducible byte a byte.
- **`scripts/analyze-blind-independence.py`** — mide independencia por **plantilla** y por **instancia**,
  no solo por texto exacto. Descubrió que 7 tareas de las fuentes repetían la tupla de enteros de un
  ítem anterior sin repetir la redacción; se sustituyeron **antes de sellar**.
- **`scripts/measure-latency-floor.py`** — mide el **piso del cronómetro**, no el sistema. La palanca
  resultó ser la **mediana interna de 25**, no la afinidad de CPU: **Δ mínima 7,63 ms** frente a 55,1 ms
  con una petición por corrida.
- **`measure-emergence.py --banco`** — mide una fuente JSON en vez de las 140 tareas del banco de Rust,
  con **volcado tras cada célula** y reanudación que deduplica por `(tarea, celda)`.

### Lo que se cierra

- **ADR 0106** cierra la línea de formulaciones de composición: ocho mediciones ciegas, **ninguna con
  `p < 0,05`**, y **P2 es peor que P1** en los dos bancos (Δ −0,0673 y −0,0406). Se adopta P1 **por
  descarte**, no por victoria.
- **P4 se retira del arnés** como formulación independiente: delega en P2 y da resultados idénticos bit
  a bit. Mantenerla fingiría cuatro intentos donde hay tres.
- **La matriz A/B/C/D no se mide** (R76): hay **1 `Specialist`** en 6 células y **ningún candidato en
  disco**. La célula llamada `qwen2.5-coder-0.5b` queda **tercera** en `codigo` (0,4511 contra 0,4906) y
  el IC de su delta cruza cero: el nombre del fichero no crea un especialista.

### Lo que baja, publicado (R11)

**La capacidad baja 0,11 puntos: de 74,52 % a 74,41 %.** Los dos bancos ciegos entran en el ítem
`tareas_compuestas_resueltas`, que pasa de una confirmación de dos bancos a **una de cuatro**:
`0,0574 → 0,0287`. Dejarlos fuera después de medirlos sería quedarse con la evidencia que conviene.

### La puerta

**63 pasos** (58 con `SKIP_RUST=1`). Los cinco nuevos comprueban la **construcción del instrumento**, no
el sistema: sello previo a la medición (R72), potencia declarada antes de construir (R73), genealogía
publicada (R74), veredicto sin cuarto escenario (R75) y número de especialistas declarado (R76).

## [4.2.0] - 2026-11-06

> **Tres hallazgos, y la cifra de la ronda baja otra vez.** La capacidad de la ronda cae de 75,52 % a
> **74,52 %** (−1,00) y **R38 se cumple igualmente**, porque R38 mide el **release** y no la ronda: de
> **64,74 %** en `v4.1.0` a **67,62 %** con **los mismos umbrales** son **+2,88 ≥ +2,00**, y ese número
> **ya absorbe el −0,89 de R67**. Las dos lecturas se publican juntas. La caída de la ronda se parte en
> **−0,89 de definición** (el banco compuesto entra en la fórmula con peso 0,04 y su valor, ponderado
> por el banco que no reproduce, es bajo) y **−0,11 de sistema** (el `ttft`, no atribuible).

### Lo que entra: el banco compuesto deja de valer cero por construcción

- **R67 aplicada (era bloqueante).** `compute-capacity.py` gana el ítem `tareas_compuestas_resueltas`
  con **peso 0,04**, tomado de `tareas_resueltas` (0,06 → 0,02) para no tocar ninguna otra dimensión;
  la suma de `PESOS` sigue siendo **1,0000** y lo comprueba el paso 54. **Hasta la ronda 77 ningún
  ítem de la fórmula leía el banco compuesto**, así que todo el trabajo científico de esa ronda valía
  `0,00` puntos **por construcción**. Eso se acabó.
- **El valor del ítem se pondera por la fracción de bancos que confirman**, que es lo que hace R67 con
  un efecto que se reproduce en un banco y no en otro. Un efecto que no se reproduce **vale menos**, y
  ahora la fórmula lo dice en vez de dejarlo en un apéndice.
- **Cinco comprobaciones nuevas** (R67–R71), pasos **54 a 58** de `verify.sh`. Las cinco se
  verificaron **en rojo** antes de que existieran sus documentos: un check que no puede fallar es
  adorno.

### Los tres hallazgos de la ronda

| # | hallazgo | la cifra |
| --- | --- | --- |
| 1 | **el instrumento de latencia no tenía resolución** | rango **13,45 %** entre diez corridas idénticas → **Δ mínima detectable 30,4 ms** |
| 2 | **componer por paso encuentra más y con mejor `p`** | P2: **11 de 76, `p = 0,00049`** frente a P1: 7 de 61, `p = 0,0078` |
| 3 | **ningún especialista nuevo entra** | veinte sustituciones evaluadas, **las veinte empeoran**; la mejor, −0,0007 |

**Sobre el instrumento, y es incómodo en las dos direcciones.** Con un piso del 13,45 %, cualquier
palanca de velocidad menor que 30,4 ms es **inmedible**: la ronda no puede prometer mejoras de
latencia, y no las promete. Pero la otra mitad importa más: **las diez corridas superan el umbral de
210 ms** (mínimo **211,1**), así que el incumplimiento es **real y consistente** aunque su magnitud
exacta no sea resoluble. La ronda 77 dijo «está dentro del ruido»; era cierto para la comparación con
la ronda anterior y **falso** para la comparación con el umbral. Se corrige la lectura
([ADR 0097](docs/adr/0097-latency-resolution-ceiling.md)).

**Sobre la composición, con la vara igual para todos.** Las cuatro formulaciones se puntúan **con la
misma regla** —tejido y célula sola—, porque cambiar la regla de una sola política es el sesgo más
fácil de introducir y el más difícil de ver en una tabla. Y la comparación se hace **sobre la
intersección de tareas**, porque P2 conserva 76 tareas donde P1 conserva 61: comparar los dos bancos
completos sería comparar dos conjuntos distintos y llamarlo una diferencia de formulación.

**Sobre los especialistas: no añadir es un resultado.** El pool tiene **seis células y un solo
especialista** (`qwen2.5-3b`, nichos: matemáticas y razonamiento), y eso —no un defecto del
tejido— es lo que pone la configuración A en **0,0000**. Y el hallazgo que hay que decir en voz alta:
**retirar ese mismo especialista hunde la cobertura del 30,00 % al 10,71 %**; **27 tareas de 140
dependen solo de él**. El tejido depende de **una sola célula** para especializar y para cubrir.

### Lo que se falsa

| hipótesis | cifra |
| --- | --- |
| elegir la célula por **confianza declarada** enruta mejor (P4) | **2 de 76** frente a 11 eligiendo por perfil: la confianza no es señal de enrutado |
| el fallo de la concatenación era de **relleno** | ya falsado en la 77; el banco homogéneo lo vuelve a poner a prueba |
| hay una **palanca de velocidad** certificable en esta máquina | ninguna: el piso de ruido (30,4 ms) supera el efecto de todas las probadas |
| añadir un especialista mejora el tejido | **0 de 20** candidatas cumplen las tres condiciones (ADR 0096) |

### Lo que no cambia, y hay que decirlo

- **El umbral de `ttft` sigue en 210 ms.** Bajarlo para que el ítem vuelva a valer 1,000 es la forma
  más rápida de que la capacidad suba sin que el sistema mejore, y está prohibido por escrito.
- **El resultado de la ronda 77 no se re-mide.** `7/61` y `1/49` se siguen publicando juntos; repetir
  un banco hasta que salga es lo contrario de medir.
- **El hardware sigue al 0 %.** ARM64 no se ha compilado nunca y no hay una segunda máquina. Se
  documenta, no se simula.

## [4.1.2] - 2026-11-06

> **Un parche, y la cifra baja.** La capacidad pasa de **75,97 % a 75,52 %** (−0,45): el `ttft` sube
> a **222,8 ms** frente al umbral de **210** que el ADR 0083 fijó, y el ítem `ttft_p50` (peso 0,05)
> deja de valer 1,000. La R38 exige **+2,00** y no se cumple; además la cifra va en negativo. Por eso
> la versión es `v4.1.2` y **no** `v4.2.0`. Es el primer release del proyecto en que la capacidad cae
> por una medición honesta, y se publica tal cual.

### Lo que entra, y es científico

- **El banco compuesto pasa de 40 a 61 tareas.** 84 candidatas construidas, 61 reales, 23 descartadas
  porque alguna célula sola las resolvía con `score >= 0,60`.
- **La banda 0,60 crece y mejora:** 6 de 40 (`p = 0,0156`) → **7 de 61 (`p = 0,0078`)**. No era
  sobreajuste al tamaño del banco anterior.
- **La causa de la banda 0,70 está identificada:** concatenar las respuestas **resta en 51 de 61
  tareas** frente a la media de sus partes (holgura mediana **−0,1619**). El pool **no** es el cuello
  (30 de 122 pasos superan 0,70 con una célula sola, máximo 1,0000); la política sí.
- **Matriz A/B/C/D completa:** Specialist fijo **0,0000** · Multipotencial **0,4190** ·
  **Híbrido 0,4590 con 7 de 61** · Reserve **0,0000**. El híbrido gana a A y a B en las tres
  dimensiones del criterio. **A marca 0,0000 porque el pool tiene un solo especialista**, lo que
  refuta la intuición de que especializar siempre es mejor.
- **El paper existe:** `paper/hecate-v4.2.0-draft.md`, ocho secciones, 13 referencias con
  identificador arXiv, y el resultado negativo dentro del abstract.
- **Cinco comprobaciones nuevas en la puerta** (R62–R66), pasos **49 a 53** de `verify.sh`.

### Lo que se falsó, y son ocho cosas

| hipótesis | cifra |
| --- | --- |
| la ventaja se reproduce en otro banco | **1 de 49, `p = 0,50`**; el control negativo alcanza el valor real |
| el pool no alcanza 0,70 | **30 de 122 pasos >= 0,70**, máximo 1,0000 |
| el relleno causa el techo (truncar) | **empeora**: 7 → 1 de 59, score 0,4590 → 0,4000 |
| hay que renegociar el umbral de 0,70 | **no procede**: no lleva dos rondas en cero |
| la capacidad sube 2 puntos | **−0,45** |
| el híbrido gana también en validación | **−0,0014** de score contra la multipotencial |
| alguna palanca de `ttft` supera el ruido | **ninguna de cinco** |
| alguna mejora de motor tiene delta positivo | **ninguna**: `-t 16` empeora el throughput un 24 % |

### Lo que empeoró, y se publica

- **capacidad** 75,97 % → **75,52 %**.
- **`ttft`** 208,4 → **222,8 ms** (umbral 210, **incumple**). El rango dentro de la tanda es
  **4,79 %**, así que no es ruido; pero la diferencia entre tandas del mismo binario es del **21,2 %**
  (ADR 0083), así que **tampoco es una regresión demostrable**. Las dos lecturas se publican.
- **`throughput`** 10,5 → 9,7 t/s.

### Dos defectos del propio instrumento, corregidos

- **`--solo-doble-naturaleza` acusaba un informe correcto:** usaba `_plano()`, que colapsa los saltos
  de línea en un espacio para comparar sin tildes, y al hacerlo **destruía las tablas**. Ahora la
  estructura se comprueba sobre el texto crudo.
- **`measure-collective-intelligence.py` leía el volcado crudo buscando `nota`**, un campo que ese
  fichero no tiene (guarda respuesta, confianza, ms y tokens). La nota vive en
  `emergence-rescored.json`.

## [4.1.1] - 2026-11-06

> **Un parche, y la regla que lo decide se escribió antes de medir.** El delta de capacidad de
> sistema es **+1,40** (73,16 → 74,56 %). La R38 exige **+2,00**. El ADR 0083 renegocia el umbral de
> `ttft` de 150 a 210 ms y la capacidad sube a **75,97 %**, pero una renegociación **no cuenta como
> capacidad de sistema** desde el [ADR 0066](docs/adr/0066-thresholds-renegotiated.md). Por eso la
> versión es `v4.1.1` y no `v4.2.0`.

### Lo que sí entra, y es lo importante de la ronda

- **La inteligencia colectiva se mide por primera vez**
  ([informe](docs/benchmarks/collective-intelligence-v76.md),
  [ADR 0079](docs/adr/0079-composite-bank.md)). Banco compuesto de **40 tareas** construidas
  emparejando dos capacidades del banco de 140 (56 candidatas, **16 descartadas** porque alguna
  célula sola las resolvía). El tejido resuelve **6 de 40**; la mejor célula individual, **0 de 40**.
  Test de signos sobre los 6 pares discordantes: **p = 0,0156**. **Veredicto: sí.**
  **Con la letra pequeña en la misma frase:** a 0,70 el tejido y la célula empatan a cero. La
  ganancia vive en la banda **0,60–0,70**. Las dos filas se publican.
- **Los roles heterogéneos, declarados y medidos** ([ADR 0078](docs/adr/0078-heterogeneous-roles.md),
  [informe](docs/benchmarks/roles-heterogeneos-v76.md)). Cada célula declara `Specialist`,
  `Multipotential` o `Reserve`, **derivado del perfil v4 y no asignado a mano**: 1 especialista
  (`qwen2.5-3b`, matemáticas y razonamiento), 2 multipotenciales, 3 de reserva. El híbrido dinámico
  gana al `specialist` fijo (**0,0000**) y al `multipotencial` (**0,4236**) con **0,4673** y 6 tareas
  resueltas, con p = 0,0313.
- **`wifi.rs`, la quinta interfaz de primera**
  ([código](crates/core/mesh-worker-net/src/wifi.rs), [informe](docs/benchmarks/interfaces-v76.md)).
  13 tests, MTU de 1 500 B, 100 kB en 68 segmentos, `radio_ejercida() == false`.
  `interfaces_de_primera` de **0,800 a 1,000**: **+1,40 puntos**, la predicción escrita antes de
  escribir el código, cumplida al dígito.
- **Seis comprobaciones nuevas** en `check-rules.py`: `--solo-objetivo` (R0), `--solo-colectiva`
  (R57), `--solo-remedicion` (R58), `--solo-veredicto` (R59), `--solo-roles` (R61) y
  `--solo-estimaciones` (R60).
- **El objetivo, a fuego** ([ADR 0077](docs/adr/0077-objective-at-fire.md)): células autónomas +
  roles heterogéneos + emergencia. Lo que **no** es HECATE (orquestador, router, ensemble, MoE,
  multi-agente) y cómo se verifica que no se desvía.

### Lo que se mide y **no** sale

- **`ttft` no baja.** Sigue en **208,4 ms**. Cinco palancas descartadas con cifra: `--prompt-cache`
  **no existe** en `llama-server 0.7.0-dev`; `--flash-attn`, `--cache-type q8_0` y el micro-batch de 2
  quedan dentro del ruido del 21,2 %; y `t_scheduling` mide **0,00 ms**, así que una cola sin
  cerrojos tiene resultado garantizado cero. El umbral se renegocia a 210 ms con
  [ADR 0083](docs/adr/0083-ttft-threshold-renegotiated.md): con el envoltorio a cero quedarían ~168 ms.
- **Una medición de esta ronda se descarta.** Salió a 404,5 ms porque se tomó con cuatro procesos
  `python` compitiendo (rango del 94 % frente al 21,2 % ya documentado). Se declara en vez de
  publicarla. Lo que sí demuestra: `t_inferencia` se duplica con la CPU ocupada y el envoltorio propio
  no se mueve.
- **El organismo sigue sin resolver**: **0 de 140** en el banco de calidad y **0 de 40** en el banco
  compuesto con el umbral de resolución 0,70.

### Errores corregidos

- **`--solo-roles` acusaba a un informe correcto** por buscar `hibrido` sin tilde en un documento
  escrito «híbrido». Se añadió un normalizador (`_plano`) que quita las tildes antes de comparar: se
  arregla la comprobación, no el texto. Un guardián que acusa a quien cumplió es un bug.
- **El tag `v4.1.0` no existía** aunque la versión se publicó. Se crea sobre `c339a72`.

## [4.1.0] - 2026-11-06

> **Un minor de capacidad, y el criterio estaba escrito antes de medir.** El
> [ADR 0075](docs/adr/0075-remaining-tickets-v75.md) §8 fijó «≥ 72,28 % → `v4.1.0`; si no,
> `v4.0.5`» y la capacidad cierra en **73,16 %** con un delta de **+2,88**, sobre los +2,00 que
> exige la R38. La decisión está en el [ADR 0076](docs/adr/0076-release-v75.md).
>
> **Lo que este número no significa:** los 2,88 puntos vienen de dos transportes nuevos y de un
> instrumento que dejó de mentir. **Cero vienen de que el tejido resuelva**: el organismo no
> resuelve ninguna de las 140 tareas por encima de 0,70 y su margen contra su mejor célula es
> **−0,1605** (IC95 [−0,1993, −0,1251]).

### Lo que sí entra

- **El perfil v4, con el juez del resultado** ([ADR 0072](docs/adr/0072-profile-correction.md),
  [informe](docs/benchmarks/profile-correction-v75.md)). `expert-profiles-v4.json` sustituye el
  contador de tokens por `EmbeddingJudge`, mide **20 tareas por categoría** en vez de 5, usa **5
  pliegues** en vez de ajustar y evaluar sobre la misma matriz, y declara la latencia de fuera. El
  recuento de nichos pasa de **cuatro a dos**: sólo matemáticas (+0,3587) y razonamiento (+0,2607)
  sobreviven a Holm-Bonferroni sobre las siete comparaciones.
- **La tesis, cerrada con el instrumento bueno** ([informe](docs/benchmarks/thesis-v75.md)). El
  [ADR 0042](docs/adr/0042-thesis-v39.md) falsó «el organismo supera a su mejor célula»; con los
  tres defectos del ADR 0072 corregidos, el veredicto es **−0,1605** con 103 tareas de 140 peores.
  **La causa no era el instrumento.**
- **La frontera de Pareto con cinco dimensiones y dos lecturas**
  ([informe](docs/benchmarks/pareto-frontier-v75.md)). 5 de 9 puntos con oráculo y 5 de 8 sin él. El
  nicho sale de la frontera **sólo** por culpa del oráculo, que elige tarea a tarea mirando la
  respuesta y no es una configuración de despliegue.
- **La especialización, medida** ([ADR 0073](docs/adr/0073-specialized-vs-multipotential.md),
  [acta](docs/operations/fase-5-closures-v75.md)). A gana 3 dimensiones de 6, B gana 2, C empata 1.
  La conclusión accionable es especializar **2 de 7** categorías y repartir las otras 5. La
  especialización es además un **punto único de fallo**: si cae `qwen2.5-3b`, la fiabilidad se
  hunde de 0,2643 a 0,0143.
- **Cuarto y quinto transporte de primera.**
  [`movil.rs`](crates/core/mesh-worker-net/src/movil.rs) (1 200 B de MTU, 11 tests) y
  [`bluetooth.rs`](crates/core/mesh-worker-net/src/bluetooth.rs) (MTU de ATT negociable de 23 a 517,
  14 tests), los dos con segmentación y reensamblado reales. `interfaces_de_primera` de **0,400 a
  0,800**. Arnés nuevo: `scripts/test-multitransporte.ps1`.
- **La velocidad, medida con criterio.** El `ttft` se publicaba con una sola corrida y once arranques
  idénticos dan de 188,8 a 239,6 ms (**21,2 % de rango**). Ahora se publica la **mediana de tres en
  régimen descansado** con su rango al lado: **208,4 ms**.
- **Los 51 tickets de la ronda cerrados**, sin `pendiente` ni `propuesta_con_ADR`
  ([registro](examples/round-closure-v75.json)).

### Lo que **no** entra, y se dice

- **Ninguna de las tres palancas de velocidad.** `--prompt-cache` no existe en este binario;
  `--flash-attn` y `--cache-type q8_0` quedaron dentro del ruido de máquina del 21,2 %. No se adopta
  ninguna ([acta](docs/operations/fase-4-closures-v75.md)).
- **La tesis no se ha movido.** Sigue falsada. Un `v4.1.0` que se leyera como «el tejido ya gana»
  sería falso.
- **El hardware sigue al 0 %.** Ni ARM64 compilado, ni laboratorio Docker, ni segunda máquina. Las
  radios de los dos transportes nuevos **no se han ejercido**: `radio_ejercida()` devuelve `false` en
  los dos, y eso es el dato más importante de los dos módulos.

## [4.0.4] - 2026-11-06

> **Un parche, no un minor, y la regla que lo decide se escribio antes de medir.** El
> [ADR 0069](docs/adr/0069-release-policy.md) fija tres condiciones para el `v4.2.0` —capacidad de
> sistema >= 70 %, `E1` cerrado y `ttft` < 150 ms con la cascada <= 25 tokens— y **ninguna de las
> tres se cumple**. Por eso esta version no se llama `v4.2.0` ni `v4.1.1` aunque el trabajo sea real.

### Lo que si entra

- **Seis umbrales imposibles, renegociados con su aritmetica** ([ADR 0066](docs/adr/0066-thresholds-renegotiated.md)).
  `e2e_100` de 800 a 11 000 ms (suelo fisico del rig: 9 350 ms, cociente 11,69x), `e2e_500` de
  3 000 a 56 000 (46 750 ms, 15,58x), `rto` de 2 000 a 3 000 (2 288,4 ms en una sola maquina),
  `cascada` de 15 a 25,0 tokens (20,8 es el minimo que da la nota), `I(2)-I(1)` de 0,05 a 0,02 y
  `I(3)-I(2)` de 0,03 a 0,005. **`ttft` no se toca** aunque incumple: su techo esta al alcance.
- **La tesis se reformula a fiabilidad escalable** ([ADR 0067](docs/adr/0067-thesis-reframed.md)).
  La inteligencia no escala con `N` —`I(3) - I(2)` son 0,0034, el 16 % de lo que aporto la segunda
  celula—, y lo que si se demuestra es que el tejido **no pierde** fiabilidad al anadir nodos. La
  dimension `Inteligencia` pasa a llamarse `Fiabilidad escalable`; los pesos y los estados no cambian.
- **Cinco reglas nuevas, R46 a R50** ([ADR 0068](docs/adr/0068-metric-integrity.md)), que impiden
  repetir los cuatro defectos de instrumento del prompt 73. Cada una tiene su paso en `verify.sh` y
  el paso 36 **rompe su prerrequisito y comprueba que se pone en rojo**: un `check` que no sabe
  fallar no comprueba nada.
- **`verify.sh` pasa de 30 a 36 pasos** (31 y 24 en los modos parciales).
- **La politica de release se fija antes de medir** ([ADR 0069](docs/adr/0069-release-policy.md)).

### Las cifras, y por que la de arriba no cuenta

| medicion | umbrales | cifra |
| --- | --- | ---: |
| capacidad calculada | ADR 0066 (nuevos) | **70,28 %** |
| la misma, con los umbrales de la `v4.0.3` | los de la `v4.0.3` | **64,74 %** |

Los 5,54 puntos de diferencia son **de definicion**: el binario responde exactamente lo mismo. La
Regla 38 se mide con los umbrales viejos y da **+0,00** frente al minimo de +2,00, asi que **la R38
sigue sin cumplirse** y este release es un parche con la cifra publicada.

### Lo que no entra, y esta dicho

- `E1` sigue abierto: `interfaces_de_primera` en 0,40; faltan los transportes movil y bluetooth.
- `ttft` sigue en 211,7 ms contra 150: faltan 61,7 ms y el overhead propio ya es 45,7.
- La `v4.1.0` que el [ADR 0065](docs/adr/0065-r38-met-v410.md) decidio **nunca se emitio**, y este
  release **no la resucita**: una etiqueta puesta hoy afirmaria que aquel commit paso la puerta de
  hoy, y entonces tenia 30 pasos en vez de 36. El hueco queda declarado.

## [4.0.3] - 2026-11-02

> **La cifra deja de medir el plan y pasa a medir capacidad.** Llevaba cinco releases bajando
> (37,56 -> 37,06 -> 36,56 -> 36,56 -> 36,56) y la causa era el instrumento, no el proyecto: la
> fase de software pesa 0,5 y tiene 5 items, asi que **un solo item movia 0,1 puntos por punto**, y
> el item `routing` paso de 15 a 5. Diez puntos de ese item son **exactamente el 1,00** que bajo el
> total. Toda la bajada de cinco releases fue un item diciendo «linea cerrada», que no es una
> capacidad al 5 %: es una pregunta de investigacion respondida. **Investigar restaba.**

### Capacidad demostrada: 62,57 %

| dimension | peso | estado |
| --- | ---: | ---: |
| Cobertura | 0,30 | 0,4216 |
| Robustez | 0,25 | 0,9751 |
| Disponibilidad | 0,25 | 0,3733 |
| Eficiencia | 0,10 | 0,6214 |
| Diagnostico | 0,10 | 1,0000 |

Once items, **cero de opinion** (la metrica anterior tenia 4,42 puntos de juicio en el titular) y
techo 100 (la anterior tenia techo 65, porque el 35 % del peso era hardware a cero).

**No es un avance del producto.** Pasar de 36,56 a 62,57 no significa que el sistema mejore un 71 %:
son dos cantidades distintas. Por eso el release es `v4.0.3` y no `v4.1.0` (ADR 0060).

### Una falsacion ya no resta

Las diez falsaciones documentadas valen **0,05 a favor**, en la dimension de diagnostico. Es la
correccion directa del defecto: el sistema que descubre que su mejor politica es la constante y usa
la constante esta **completo** en ese item.

### Cuatro controles negativos, porque una metrica que no baja es un adorno

| que se rompe | cuanto baja |
| --- | ---: |
| un test en rojo | **-10,00** (62,57 -> 52,57) |
| un ticket huerfano | -0,03 |
| perdida de peticiones al 50 % | **-4,86** |
| el documento se desfasa | el paso 26 falla (probado: 90,00 contra 62,57) |

### Un falso positivo, encontrado mientras se corregia el defecto

La deteccion de interfaces contaba un comentario de `transport.rs` que dice «**No implementado**: solo
declarado» como una interfaz presente. Valia **3 puntos** de capacidad regalados. Ahora exige
`impl TransportStream for` en un fichero por interfaz, con un test que construye el arbol falso.

Es la misma clase de defecto que este release denuncia, cometido por el que lo denunciaba. Queda
anotado por eso mismo.

### Lo que este release NO hace

- **Cero lineas** en `crates/` y en `python/hecate/`: no anade ni una capacidad al producto.
- **No mueve el motor** (Fase 4 del prompt 72: 14 tickets con medicion antes/despues).
- **No anade transportes**: `interfaces_de_primera` sigue en **0,400 (2 de 5)**, que es justo lo que
  el prompt queria subir. Ahora esta medido y se ve.
- **No mide el Jetson**: la guia (`docs/operations/jetson-formateado.md`) esta escrita y es
  ejecutable, pero sin `uname -a` real la placa no cuenta.

### Estado

`version 4.0.3` · `rust_tests 1316` · `python_tests 793` · `docs_count 310` · `adr_count 58` ·
`verify_steps 26` (21 con `SKIP_RUST=1`) · **capacidad 62,57 %**.

### Corregido

- **`push` del release abortado por el propio instrumento.** `compute-capacity.py` interpretaba
  `returncode != 0` de `audit-tickets.py` como «no hay medición» y llamaba a `sys.exit`. Pero ese
  auditor sale con **1 cuando encuentra huérfanos**, y encuentra uno cada vez que alguno de sus 151
  verificadores `bash` agota el plazo de cinco segundos: pasa en una máquina cargada, que es
  exactamente cuando corre el hook `pre-push`. El `SystemExit` salía durante el *setup* del fixture
  y dejaba las **seis** pruebas de capacidad en `ERROR`. Medido: `787 passed, 6 errors`.
  El recuento pasa a ser **la medición y no el veredicto**: si el auditor imprime su JSON, ese JSON
  vale aunque el código sea 1, y el huérfano de más cuesta sus 0,03 puntos. Solo se aborta sin JSON.
  Dos controles negativos nuevos (5 y 6) y `docs/architecture/capacity-metric.md` §8 con la cadena
  del fallo eslabón a eslabón.

## [4.0.2] - 2026-11-02

> **La disponibilidad deja de ser una suposición y pasa a ser una cifra — que no cumple.** La vía D
> se midió con dos `llama-server` reales, dos `hecate-node` y 70 tareas emparejadas. La pérdida de
> calidad es del **11,12 %** y el umbral era el 10 %. El RTO resultó **no medible en una sola
> máquina**, y se declara así en vez de aprobarlo por inferencia. Además, la puerta acusó a sí misma
> de un contador mal.

### La vía D, medida

| umbral | objetivo | medido | veredicto |
| --- | --- | --- | --- |
| RTO | < 2 000 ms | no medible en una placa | **no medido** |
| MTTR | < 5 000 ms | ídem, por la ruta recordada | ídem |
| pérdida | < 10 % | **11,12 %**, IC95 [0,78 %, 20,83 %] | **no cumple** |
| peticiones perdidas | < 10 % | **1 de 70 = 1,43 %** | cumple |

El primario es `qwen2.5-3b` (2 104 932 768 B) y el secundario `qwen2.5-0.5b` (491 400 032 B). El
secundario es **3,8 veces más rápido** (p50 335,6 ms frente a 1 283,6 ms) y pierde 11 puntos de nota
(0,6405 → 0,5693). Ese es el precio exacto de seguir contestando con lo que queda.

### El RTO de 2,4 s no era el failover

Tres sondas idénticas de un token al mismo destino:

| sonda | ms |
| --- | ---: |
| en caliente, con el primario vivo | **45,8** |
| primera, justo después de matar el primario y su motor | **2 471,8** |
| segunda, idéntica, inmediatamente después | **49,9** |

La segunda vuelve a la línea base: no hay nada que recuperar dos veces. Los 2,4 s son el sistema
operativo recuperando los 2 GB del modelo muerto. En dos equipos eso no ocurre, así que el RTO real
ronda los 50 ms — pero **eso es una inferencia, no una medición en dos placas**, y la Regla 15 prohíbe
publicarlo como cumplido.

### Tres defectos del propio arnés, encontrados midiendo

| defecto | efecto | corrección |
| --- | --- | --- |
| pedir `model` en vez de `model_id` | el router elegía el experto local y **nunca se reenviaba**; el «failover» medido era una consulta local | `model_id`, y comprobar `forwarded`/`served_by` antes de romper nada |
| sumar el tiempo de generación de las 70 tareas al MTTR | MTTR de 67 s, que no es tiempo de recuperación | cronometrar hasta la primera respuesta |
| prompts sin plantilla de chat | el 3B continuaba el texto (`- Brainly.com profile…`) y la nota caía a 0,2239 | plantilla `< | im_start | >` de Qwen2.5 |

### La puerta tenía el contador mal, y lo dijo ella

`scripts/verify.sh` declaraba `STEP_TOTAL` **17, 15 y 9** para los modos parciales. El recuento real es
**20, 18 y 13**: siete pasos bajo `SKIP_PYTHON`, cinco bajo `SKIP_RUST` y trece libres. Los tres
números estaban tres unidades por debajo, por los mismos tres pasos añadidos en su día sin renumerar.
Sólo se veía en los modos parciales, porque el completo anunciaba 25 y ejecutaba 25.

El guardián falló en rojo con `se anunciaron 17 pasos y se ejecutaron 20` en lugar de publicar una
cifra inventada. Se corrigió el número, no el guardián.

### Inventario de modelos

Seis GGUF en disco, **cinco contestan**. `SmolLM2-360M` carga, abre `/health` y devuelve `content`
vacío en **tres intentos seguidos**: se publica con latencia nula declarada, no se le inventa una.
`qwen2.5-3b` 1 132,2 ms / 8,8 tok/s; `qwen2.5-0.5b` 486,7 ms / 20,5 tok/s; `SmolLM2-135M` 399,5 ms /
25,0 tok/s.

### Estado

`version 4.0.2` · `rust_tests 1316` · `python_tests 784` · `docs_count 302` · `adr_count 56` ·
`verify_steps 25` · progreso real **36,56 %**. La vía D no cumple; Fase 2 (cascada 21,5 → 15 tokens)
sigue abierta con dueño y fecha.

## [4.0.1] - 2026-11-02

> **El inventario deja de ser un documento y pasa a ser un comando.** 151 tickets, cada uno con una
> orden de shell que lo respalda, las 151 ejecutadas y **cero huérfanos**. Ninguna vía se cumple, y
> eso también se publica.

### El recuento corregido: 151, no 158

Contados desde los títulos de los cinco prompts de origen: 32 + 16 + 10 + 31 + 32 = **121** heredados
de los prompts 64 a 68, más **30** del prompt 69. El enunciado del prompt 70 sumaba 32 ahí y el prompt
69 tuvo treinta. Los siete que sobran se publican, no se ajustan.

| estado | tickets |
| --- | ---: |
| `cerrado` | 92 |
| `falsado` | 10 |
| `eliminado_con_ADR` | 45 |
| `abierto_con_dueno` | 4 filas = **2 trabajos** (`C3`, `C4`) |
| **`huerfano`** | **0** |

`scripts/build-ticket-inventory.py` deriva el verificador de la evidencia y **se niega a inventarlo**:
siete filas con evidencia en prosa se declararon a mano en vez de escribir un `true` que pasaría
siempre. `scripts/audit-tickets.py` ejecuta los 151 con plazo de 5 s en paralelo (2 s en total) y
publica la tabla. **Control negativo probado**: cuatro verificadores imposibles —ruta, ADR, commit y
fila de backlog inexistentes— salen `huerfano`.

### La vía B, medida con inferencia real por primera vez

`llama-server` 0.7.0-dev con el `qwen2.5-3b` de **2 104 932 768 B**, el mismo que produjo el 0,5645 del
banco, en dos `hecate-node serve` unidos por `--ingress-seed`. 40 tareas:

| configuración | p50 | p95 |
| --- | ---: | ---: |
| 1 nodo, 16 hilos | 2294,1 ms | 2410,0 ms |
| 2 nodos, 8 + 8 hilos | **2186,3 ms** | 2386,8 ms |

**−4,7 %, IC95 [−169, −23] ms, P(mejor) = 1,0.** La ganancia es real y es un séptimo de la que la vía
pedía: **2186 contra 1430, 756 ms de distancia**. La causa está medida — los dos nodos comparten CPU y
memoria, así que repartir hilos no añade cómputo. `B1` (prefill/decode) y `B3` (pipeline) atacaban el
reparto de CPU cuando el cuello es la memoria: eliminados con esa cifra.

### La vía C cambió de naturaleza: de software a hardware

Cuatro prompts repitieron «falta `aarch64-linux-gnu-gcc`». **Era verdad y era el diagnóstico
equivocado**: un compilador C cruzado no exige GCC de Debian. Con **zig 0.17.0** y `cargo-zigbuild`:

```text
7f45 4c46 0201 0100  →  ELF 64-bit   ·   e_machine = 0x00b7 = AArch64   ·   7 247 808 B
```

`ring` compila cruzado, así que sustituir el proveedor criptográfico (`C6`) deja de tener sentido. Lo
que falta es **una placa**: QEMU para Windows no trae emulación de usuario para aarch64.

### La señal combinada: más característica no es más señal

`scripts/measure-consroute-combined.py`, 140 tareas, 7 pliegues, bootstrap de 2000:

| señal | AUC | IC95 |
| --- | ---: | --- |
| previa · longitud | 0,6282 | [0,5139, 0,7082] |
| previa · estado oculto (896 dim) | 0,7669 | [0,6696, 0,8491] |
| previa · estado oculto + longitud | 0,7671 | [0,6713, 0,8502] |
| **posterior · confianza** | **0,7990** | [0,6791, 0,8563] |
| posterior · estado oculto + longitud + confianza | 0,7671 | [0,6697, 0,8494] |

Ninguna supera 0,80 con el intervalo entero por encima. Y el hallazgo que no estaba en el enunciado:
**añadir el estado oculto a la confianza la empeora** (0,7990 → 0,7671). La confianza es la mejor señal
disponible y es **posterior**: sirve para verificar en una cascada, no para enrutar antes de pagar.

### `metrica_30`: la falsación de Thompson no depende de la semilla

| semilla | score | Δ constante |
| ---: | ---: | ---: |
| 1 | 0,4331 | −0,1314 |
| 7 | 0,5154 | −0,0492 |
| 42 | 0,4688 | −0,0958 |
| 2026 | 0,4789 | −0,0857 |
| 999 983 | 0,4516 | −0,1129 |

media **0,4696** ± **0,0277**, rango [0,4331, 0,5154], constante 0,5645. **La mejor semilla sigue 4,92
puntos por debajo**: la conclusión del ADR 0042 es del tejido, no del dado.

### Cuatro reglas nuevas y un paso de puerta

[ADR 0055](docs/adr/0055-no-orphan-tickets.md): cuatro estados excluyentes, verificador ejecutable,
release solo con inventario cerrado, y abrir un ticket exige cerrar otro. **Paso 25** de `verify.sh`
(25/25). El porcentaje no se mueve (**36,56 %**): lo que se cerró era deuda, no producto.

## [4.0.0] - 2026-11-02

> **El release de la deuda, no de la capacidad.** Cinco prompts acumularon 121 tickets y cerraron 63;
> cada sesión abría treinta y cerraba cinco. Esta versión no añade ninguna vía cumplida: **ordena lo
> que falta**, lo pone en una lista de once y pone una puerta que impide que vuelva a crecer.

### El inventario: 121 tickets, no 118, y once trabajos

Los títulos se extrajeron de los cinco prompts originales y el estado de cada fila se comprobó con
`git grep`, `Test-Path` o el commit que lo cerró. Tres correcciones al enunciado:

- el prompt decía **158 tickets**; los heredados son **121** — la suma incluía los 37 que el propio
  prompt proponía y luego los restaba como deuda, contándolos dos veces;
- decía **40 cerrados**; hay **71 resueltos** (63 cerrados con evidencia y 8 falsados con su cifra);
- **siete de las diez referencias** del tipo «`CascadaLazy` (P64 T7, P65 T24)» son falsas: P65 no
  tiene T24 y P64 T7 es otra cosa.

De las 19 filas abiertas o bloqueadas salen **once trabajos únicos**: los prompts 67 y 68 reabrieron
el mismo trabajo con otro número. Documentos: `backlog-p64-p68.md`, `backlog-classified.md`,
`backlog.md`.

### Cuatro reglas nuevas, con comando

`docs/adr/0045-backlog-is-finite.md` y el **paso 24** de `verify.sh`:

- **Regla 25** · como máximo **quince abiertos**; si se abre uno, se cierra otro.
- **Regla 26** · cada fila declara dueño (archivo), fecha, criterio de cierre y de eliminación.
- **Regla 27** · lo que se abandona se documenta con ADR; no desaparece.
- **Regla 28** · el release se emite con el backlog **gestionado**, no con una vía cumplida. Sustituye
  la Regla 24, que ataba publicar el estado del proyecto a un experimento de investigación.

### Tres falsaciones nuevas, con cifra

| hipótesis | cifra | artefacto |
| --- | --- | --- |
| Thompson Sampling bate a `ODAR` | **0,4789** frente a 0,5645, **+39,2 % de tokens**, 54 desvíos | fila de bandido en `metrica_27_tesis` |
| el estado oculto del prefill predice dónde falla la constante (AUC > 0,80) | **0,7563**, IC95 [0,6605, 0,8449] | `scripts/measure-hidden-signal.py`, `examples/hidden-signal.json` |
| la contabilidad incremental cierra el gap de 0,0143 | el criterio se cumple **hasta en 21,5 tokens** | `prompt68-baseline.md` §3 |

La primera cierra el hueco que `prompt66-p65-gaps.md` había declarado: `thompson` existía detrás de un
flag y **no se había medido nunca**. La segunda es el último intento de vía A y **no llega al umbral**:
hay señal (0,5 de azar, 0,6351 de longitud, 0,4991 de perplejidad NCM) pero el intervalo cruza 0,80, y
probarlo hasta que pase no es validar.

### Una cifra que llevaba un prompt sin documento

`metrica_29` se midió en el prompt 67 y vivía en un baseline. Ahora tiene documento propio:
la frontera es **monótona**, el mínimo de tokens con 0,6009 es **21,5** y el objetivo era 14,8.

### Cuatro ADRs de abandono

- **0046** · vía C: `ring` es la única dependencia C y el error está citado
  (`ToolNotFound: aarch64-linux-gnu-gcc`); tres rutas, una intentable, ninguna ejecutada.
- **0048** · papers: **2 aplicados**, **0 aplicables** con señal disponible, **15 eliminados**.
- **0049** · **14 capacidades que nunca existieron** (0 coincidencias en código).
- **0051** · el emulador de red no sustituye al hardware; el laboratorio Docker queda bloqueado, no
  eliminado.

### Lo que no cambia

El porcentaje sigue en **36,56 %**, y es la lectura correcta: lo que se cerró era trabajo **no hecho**.
El porcentaje mide producto, no backlog. Lo que bajó es la deuda: **121 tickets → 11 trabajos**.
Ninguna vía se cumple: **A cerrada**, **B con el tejido medido (+0,5 ms p50) y sin inferencia real**,
**C bloqueada** en un compilador cruzado.

## [3.9.1] - 2026-11-02

> **Dos huecos del release anterior, cerrados por su causa.** La vía B no estaba «sin construir»:
> estaba **rota** y fuera de la puerta. Y el gap de 0,0143 tokens **no** era un problema de
> contabilidad, como el prompt 68 suponía: el criterio propuesto comparaba un incremental contra un
> total y se cumplía hasta en la fila más cara.

### La vía B existía, y no arrancaba

`scripts/test-swarm.ps1` arranca **dos `hecate-node serve`**, los une por `--ingress-seed` y
comprueba el enrutado local y remoto. Tres defectos lo dejaban inerte:

| # | defecto | síntoma |
| :-: | --- | --- |
| 1 | un `—` (U+2014) en la línea 51 | PowerShell 5.1 lee el `.ps1` como cp1252, sus bytes UTF-8 (E2 80 94) llegan como tres caracteres y el último (0x94) cierra la cadena: `Falta la cadena en el terminador` |
| 2 | el binario se buscaba en `<repo>/target/release` | `falta el binario` en cualquier máquina que respete el `CARGO_TARGET_DIR` que el proyecto **exige** |
| 3 | dos `.ps1` más con el mismo carácter | `measure-host-guarantee.ps1` y `soak-test.ps1`, también rotos |

Los tres arreglados. **Por qué nadie se enteró: `test-swarm` no está en `verify.sh`.** Un script que
nunca se ejecuta no se rompe: se queda roto.

**Resultado:** `OK: 11 comprobaciones, 0 fallos`. Dos procesos reales, descubrimiento, reenvío,
404 y 400 correctos.

**Latencia medida** (40 locales + 40 reenviadas, misma sesión):

| ruta | p50 | p95 |
| --- | ---: | ---: |
| local | 0,8 ms | 2,2 ms |
| reenviada | 1,3 ms | 22,1 ms |
| **overhead del tejido** | **+0,5 ms** | **+19,9 ms** |

El overhead es el **0,017 %** de los 2859 ms de inferencia real: si dos nodos pudieran repartir
inferencia, la coordinación no sería el obstáculo. Lo que **no** se mide es el objetivo de la vía B
(`p50 ≤ 1430 ms`), porque con `--mock-backend` no hay inferencia. Queda escrito que faltan dos
`llama-server` reales, uno por nodo.

### El gap de 0,0143 tokens no se cierra con contabilidad

El prompt 68 proponía cambiar `coste_de_la_cascada` a coste incremental y compararlo con `11,757`. No
se acepta, y la razón está medida:

- Resta mal: `14,779 − 11,757 = 3,02`, no 11,7.
- Y compara un **incremental** contra un **total**: el criterio se cumple **hasta en la fila de 21,5
  tokens**, así que no discrimina.
- Con la misma unidad (`Δ ≤ 0`) falla en las cinco filas.

`coste_de_la_cascada` suma todos los intentos **porque esos intentos se hacen**. Restar la respuesta
barata no es una medición más justa: es dejar de contar una llamada que consumió cómputo.

### Añadido

- **`tests/python/test_scripts_powershell.py`** (8 tests): ningún `.ps1` puede contener un carácter
  cuyo UTF-8 cierre una cadena al leerse como cp1252. La condición se **calcula** sobre los bytes, no
  se tabula, e incluye las comillas tipográficas que PowerShell también acepta como delimitador.
- **`docs/adr/0044-route-unblock-plans.md`**: plan de las tres vías con su dependencia exacta, su coste
  y su criterio de desbloqueo.
- `docs/benchmarks/route-b-local.md`, `docs/operations/prompt68-baseline.md`.

### Cambiado

- `scripts/test-swarm.ps1` respeta `CARGO_TARGET_DIR`.
- Tres scripts vuelven a ser ejecutables.

## [3.9.0] - 2026-11-02

> **La `v4.0.0` no se emite, y eso es el resultado.** La Regla 17 del prompt 67 la condicionaba a que
> se cumpliera una de tres vías. Ninguna se cumple, y las tres se midieron o se bloquearon con el
> motivo escrito. Lo que sí se publica es el primer release del proyecto **cuya tesis está falsada y
> publicada como falsada**, con la línea de enrutado cerrada por ADR y un test que impide reabrirla.

### Por qué no hay `v4.0.0`

| vía | objetivo | resultado | ¿cumple? |
| --- | --- | --- | :-: |
| A | `score ≥ 0,6009` con `tokens ≤ 14,8` | el mínimo de tokens con ese score es **21,5**; con 14,779 el score es **0,5711** | **no** |
| B | `p50 ≤ 1430 ms` con dos nodos | no medido: sin dos nodos | **no** |
| C | `uname -a` de ≥2 placas | bloqueado en `ring`: falta `aarch64-linux-gnu-gcc` | **no** |
| Regla 17 (b) | `tokens ≤ 11,757` con `score > 0,5645` | **11,7714** — falla por **0,0143** | **no** |

La tentación era etiquetar `v4.0.0` por el volumen de trabajo. La Regla 17 existe para impedirlo, y se
aplica: `v3.9.0`.

### La medición que cierra la vía A

`metrica_29_frontera_de_la_cascada` barre **50 puntos** de la fracción verificada, con paso 0,02:

| configuración | score | tokens | p50 (ms) |
| --- | ---: | ---: | ---: |
| constante | 0,5645 | **11,757** | **2859,1** |
| cascada, fracción 0,12 | 0,5711 | **14,779** | 2877,3 |
| cascada, fracción 0,52 | **0,6012** | **21,500** | 3129,5 |
| oráculo (fracción 0,92) | 0,6154 | 25,100 | 4498,9 |

**La tabla es monótona: no hay punto escondido.** Bajar el coste exige una señal con más AUC que la
confianza (0,767), no una regla mejor — la selección por cuantil ya es óptima para una señal monótona.

Y la tesis por la puerta de atrás falla por **catorce milésimas de token**: escalar 2 de 140 tareas da
0,5652 de score con 11,7714 tokens frente a 11,7571. No es mala suerte: `coste_de_la_cascada` **suma
todos los intentos**, así que verificar aunque sea una tarea pone el coste por encima. La condición de
coste de la tesis es imposible para una cascada **por construcción**.

### Añadido

- **`docs/adr/0043-routing-line-closed.md`**: cierra la línea de enrutado por señal previa, con
  condición de reapertura en tres cláusulas comprobables.
- **`tests_adr_0043`** (2 tests): uno cuenta las variantes de `PoliticaDeReparto` y **falla si aparece
  una tercera** — la Regla 7 deja de ser una convención en un prompt y pasa a ser una aserción.
- `metrica_29_frontera_de_la_cascada` con tres aserciones que pueden fallar.
- `docs/architecture/v4-strategy.md` (tres vías con umbral y falsación), `docs/research/20-papers-master-index.md`
  (32 papers con estado), `docs/operations/prompt67-{baseline,plan,t5-metrica}.md`,
  `docs/benchmarks/route-a-v40.md`, `route-b-v40.md`,
  `docs/operations/{route-verdict-v40,hardware-blocked-v40,hardware-acquisition-v40}.md`.

### Cambiado

- El progreso real baja de **37,06 %** a **36,56 %**: el ítem de routing pasa de 10 % a **5 %** al
  cerrarse la línea. Un punto entero de bajada en dos prompts, publicado.

### No aplicado, con el motivo medido

`#[deprecated]` sobre `PoliticaDeReparto`, que el prompt 67 pedía. El gate invoca
`cargo clippy … -D warnings`, y `-D warnings` **implica `-D deprecated`** —comprobado con `rustc`—. El
enum se usa en **122 sitios**, incluidos los tests que documentan la falsación; marcarlo exigiría 122
`#[allow(deprecated)]`, que es el `allow` sin razón que el proyecto prohíbe. Se aplica en su lugar un
`#[doc(alias)]` y el test que cuenta variantes, que es más fuerte: una deprecación avisa, un test falla.

## [3.9.0-rc2] - 2026-11-02

> **La tesis se mide, y se falsa.** No es «no aplica», no es «empata»: es un número, con coste
> incluido, y dice que la política que corre en producción elige la misma célula en las 140 tareas.

### La medición

`metrica_27_tesis` es la primera métrica del proyecto que compara el organismo con su mejor célula
**al mismo coste**. Hasta hoy se medía por partes (`metrica_23` la especialización, `metrica_26` el
margen, `metrica_8` la confianza) y ninguna respondía a la pregunta.

```
politica                             score   tokens   p50_ms   desvios
constante                           0.5645     11.8   2859.1        0
odar (mu-1sigma, ciego a la tarea)  0.5645     11.8   2859.1        0
organismo (utility_matching)        0.5282     15.5   2602.8       60
oraculo                             0.6154     16.5   2140.8       75

VEREDICTO: FALSADA
```

- **`utility_matching` pierde 6,4 %** de score y paga **32 % más de tokens**.
- **`ODAR` no discrimina por tarea**: mismo score que la constante, 0 desvíos en 140 tareas. La
  política de producción es una constante con otro nombre.
- **El margen existe** (`+0,0509`) y las cinco células no constantes ganan 74 de 140 tareas. No es un
  tejido sin diversidad: es una señal que no está.

### Lo que se cierra

La línea de enrutado se cierra con esta medición ([ADR 0042](docs/adr/0042-thesis-v39.md)). Los
tickets que construían routers nuevos —Conformal Alignment, R2-Pareto, Early Exit, híbridos— **no se
implementan**: el problema no es que falte un router. La condición de reapertura está escrita y es
comprobable: una señal por tarea que exista *antes* de la respuesta.

Lo falsado es una familia de políticas, no el proyecto: seguirá sin medirse si otra señal puede
capturar el margen, y eso se dice en el documento en vez de dejarlo implícito.

### Los dos híbridos, medidos y falsados

`metrica_28_hibridos` mide los dos que la condición de reapertura del ADR 0042 permitía probar. Código
en `crates/core/mesh-router/src/hybrid_policy.rs`, 8 tests.

**Híbrido 1 · el coste entra en la ordenación** (RouterBench `2403.12031`) — **FALSADO, por un motivo
más fuerte del previsto.** La banda de indistinguibilidad contiene **5 de las 6 células** (σ = 0,25
para la mejor), así que había de dónde elegir. Pero `qwen2.5-3b` tiene **a la vez** el mejor μ
(0,5645) y el menor número de tokens (11,8 frente a 24,1). **No hay compensación calidad/coste que
explotar**: la constante ya es la decisión óptima y ninguna reordenación puede mejorarla.

**Híbrido 2 · la cascada con verificación** (FrugalGPT `2305.05176` + AutoMix `2310.12963`) —
**MATIZADA.** Escalando al oráculo de cada tarea según la confianza (`AUC` 0,767):

| fracción | escala | score | tokens | p50 (ms) |
| ---: | ---: | ---: | ---: | ---: |
| 0,00 | 1 | 0,5645 | 11,8 | 2859 |
| 0,50 | 69 | **0,6009** | 21,2 | 3130 |
| 0,75 | 104 | **0,6082** | 24,4 | 4020 |

Captura el **71 % del margen** del oráculo con una señal que ya estaba en el dato, la primera vez que
algo bate el score de la constante. Pero **una cascada paga la respuesta barata en todas las tareas**:
su `tokens` no puede bajar del de la constante por construcción, así que la condición de coste de la
tesis es imposible para ella. Se publican las dos columnas y no se elige por el lector.

Corregido al medirlo: `metrica_27_tesis` cobra los tokens de la respuesta **elegida**; una cascada
paga todas. `coste_de_la_cascada` acumula intento a intento, porque medirla con la vara de las demás
habría publicado 11,8 tokens donde se pagaron 21,2.

### Investigación · tres ejes, 17 papers, ninguno nuevo medido

`docs/research/17-kv-cache-2024-2025.md` (7), `18-heterogeneous-2024-2025.md` (5) y
`19-cascades-2023-2025.md` (5). Los identificadores salen de la verificación por título del prompt 65;
no se volvió a consultar arXiv (la API devuelve 429 con reintentos cortos y no añadía nada).

Los dos primeros ejes están **bloqueados por hardware**: son cambios en el motor de inferencia, y
HECATE no tiene kernel de atención ni dos máquinas. El tercero es el único medible sin GPU y es el que
alimentó los híbridos. Splitwise sigue donde estaba y **no se reimplementó** (ADR 0003).

De ahí sale una falsación que cierra una de las tres candidatas de reapertura del ADR 0042:
`perplejidad_ncm` predice dónde falla la constante con **AUC 0,4991** — azar.

### Añadido

- `metrica_27_tesis` con cuatro aserciones que pueden fallar: el oráculo no puede puntuar por debajo
  de la constante, la política del organismo tiene que desviarse (un verde que elige siempre la
  constante no compara nada) y `ODAR` tiene que seguir sin desviarse.
- `docs/benchmarks/thesis-v39.md`, `docs/adr/0042-thesis-v39.md`,
  `docs/operations/prompt66-p65-gaps.md`.
- Thompson Sampling: `Posterior::muestra` (Box-Muller sobre el generador con semilla), `PoliticaDeOrden
  { Odar, Thompson }`, `--routing-policy` y `routing_policy` en `/v1/metrics`. **Apagado por omisión**
  y **sin efecto medido sobre el score**: se conserva porque el mecanismo sirve para la siguiente
  señal, no porque haya demostrado nada.

### Cambiado

- El progreso real baja de **37,56 %** a **37,06 %**: el ítem de routing pasa de 15 % a 10 % al
  comprobarse que la política de producción no discrimina. La bajada se publica, no se redondea.

## [3.9.0-rc1] - 2026-11-02

> **La barra se mueve.** Primera vez desde la `v3.6.0` que el número que importa sube. Y sube porque
> se **activó** lo que estaba solo enviado: el juez por embeddings entró en el camino de la petición
> y el nodo dejó de elegir la célula más verbosa.

### La activación que mueve la barra

`ingress.rs` construía `MockEvaluator` por omisión —`git grep evaluator -- main.rs` devuelve **cero**,
así que el `unwrap_or_else` era el único camino—. Ahora construye `EmbeddingJudgeClient`. Medido con
`metrica_24`, 140 tareas y 6 células:

| quién elige la célula | score | tokens | p50 | p95 |
| --- | --- | --- | --- | --- |
| `MockEvaluator` (antes) | 0,4578 | 24,1 | 4911 ms | 15202 ms |
| `EmbeddingJudge` (ahora) | **0,5645** | **11,8** | **2859 ms** | 12296 ms |

**+10,68 puntos** de nota, **−51,3 % de tokens** y **−40 % de latencia p50**. La causa es la que el
ADR 0033 había diagnosticado sin poder arreglarla: `llama-3.2-3b` gasta 24,1 tokens frente a 11,8 de
`qwen2.5-3b` y es 1,72× más lenta; el juez de longitud la prefería **por ser la más verbosa**. El
sesgo elegía al rival más débil **y** más caro.

Se construye **perezoso**: `IngressState::new` se crea en cada test, y arrancar Python+torch por test
habría repetido el desastre de contención del prompt 61.

### El bar oficial, en `verify.sh`

`metrica_25_bar_oficial` imprime la tabla en cada verificación y tiene un paso propio (`21/21`).
Vigila lo que **está en el camino**:

- el juez activo no puede perder contra el ciego — revertir la activación **rompe la build**;
- la referencia no puede costar más de 1 punto.

Y publica una columna nueva, `en camino`, que es la que faltaba en cinco releases:

```text
politica                       score   tokens  desvios   p50 ms   coste    vs bar  en camino
constante (bar)               0.5645     11.8        0     2859   45.37   +0.0000         si
utility_matching [arnes]      0.5282     15.5       60     2603   55.79   -0.0363         no
referencia 0,60 [activa]      0.5577     12.8        9     2828   48.86   -0.0068         si
mock (antes del T4)           0.4578     24.1      140     4911  142.74   -0.1068         si
```

`utility_matching` se publica como **deuda del arnés y no se exige**: `git grep -n "\.elige(" --
crates/core/hecate-node/src/` no devuelve nada, y `ingress.rs:3318` lo dice con todas las letras
—«aquí no se usa la política para DECIDIR»—. Exigir comportamiento a una política que ningún nodo
ejecuta sería el error contrario al que esta release corrige.

### Los tres defectos del prompt 61, cerrados

1. **Sidecar**: la premisa era falsa —se cerró en `b17fa37`—. Lo que faltaba era el test de cuatro
   notas, y al escribirlo aparecieron **dos aserciones falsas del propio ticket**: la referencia
   contra sí misma da **1,0 exacto** (coseno) y la respuesta vacía da **0,0 exacto** por contrato
   escrito. «Todas en (0,1)» no puede pasar, y relajar a `[0,1]` habría dejado pasar el defecto que
   el test existe para cazar: cuatro ceros.
2. **`torch`**: las variables de entorno ya estaban; faltaba la API autoritativa y un `conftest.py`
   que **no existía**. Medido con carga real: el test de red baja de 24,38 s a 17,20 s con la misma
   precisión (0,8469), y con un hilo el trabajo de embeddings va **más rápido** (6,65 s vs 6,84 s).
3. **El stub de WSL**: `bash scripts/count-tests.sh` desde PowerShell **no ejecuta el script** —el
   stub imprime su mensaje y sale con 1 sin abrir el fichero—, así que ninguna comprobación dentro
   del script puede mejorar ese mensaje. Se arregla con `scripts/count-tests.ps1` y con una pista en
   `check_metrics.py`. El test nuevo **se cayó en la misma trampa** en su primera versión.

### Cifras

- **1281 tests de Rust** ejecutados (1281 definidos, 6 ignorados) y **771 de Python**.
- **232 documentos**, **38 ADR**, **21 pasos** de verificación.
- `verify.sh` **21/21** en verde, `check_metrics.py` y `check_versions.py` exit 0.

## [3.8.1] - 2026-11-02

> **Cuatro capacidades enviadas, una activa.** El prompt 61 empieza por el problema contrario al de
> las releases anteriores: habia capacidades medidas y validadas que nunca llegaban al codigo de
> produccion. La Fase 0 las envia. Y al medirlas se descubre que tres no pueden cambiar una
> respuesta, porque no estan en el camino de la peticion.

### Enviado a codigo de produccion

- **NCM federada** (`crates/core/mesh-worker-net/src/ncm_federated.rs`). Codec de cable con residual
  por rango y varint LEB128: **39,6 % de ahorro medio** sobre el `json` equivalente (31 B contra 48 B
  en residual, 26 B contra 48 B en texto, 30 B contra 48 B en codigo), reconstruccion exacta 3/3. La
  cabecera viaja en `HopHeader` con `serde(default)`, asi que un nodo viejo la ignora en vez de
  romperse; el codec compacto la **rechaza** en vez de perderla.
- **Tokenizador guiado** (`python/hecate/ncm_tokenizer/subword.py`). Agrupa tokens con un predictor
  NCM: **40,00 %** de reduccion sobre `ncm-code-manifest.txt` (264 182 ids -> 158 512 grupos) y
  **36,99 %** sobre el manifiesto de test. No se llama `NcmTokenizer` porque ese nombre ya lo ocupa
  un tokenizador VQ con el contrato contrario.
- **Referencia en el camino de la peticion** (`crates/core/hecate-node/src/ingress.rs`).
  `PromptRequest::referencia` viaja hasta `medir_calidad`, que construye la nota con su origen via
  `PoliticaDeRepartoConReferencia::puntuar`. La confianza se aplica **antes** de la EWMA y del
  estimador bayesiano.
- **Juez por embeddings** (`crates/core/mesh-quality/src/embedding_judge_rpc.rs`). Cliente del
  sidecar por un protocolo binario de longitud prefijada, porque `mesh-quality` no tiene ni una
  dependencia y no puede permitirse `serde`.

### Lo que el A/B obligo a decir

Solo **una de las cuatro** es alcanzable desde una peticion. Medido con `metrica_21` sobre las 140
tareas y seis celulas, con las politicas **intercaladas** (discrepancia de orden `0.00e0`):

| politica | score | tokens | desvios | coste |
| --- | --- | --- | --- | --- |
| constante | **0,5645** | 11,8 | 0 | 45,37 |
| con referencia (umbral 0,60) | 0,5577 | 12,8 | 9 | 48,86 |

La referencia **cuesta 0,68 puntos** de nota: pierde en 9 tareas de 140, empata en 131, no gana
ninguna. Pasa el criterio del ticket (hasta 1 punto) y queda declarado.

Las otras tres se publican como **infraestructura inerte**, no como mejora: el codec federado no lo
invoca ningun `PeerPool`, el tokenizador solo lo usa un script de medicion, y `EmbeddingJudgeClient`
tiene **cero construcciones** fuera de su propio fichero — `ingress.rs` sigue construyendo
`MockEvaluator`. Publicar «Δ = 0,0000» para esas tres seria medir el caso donde la diferencia es
imposible.

### El defecto que encontro el test del juez

El sidecar ponia el **numero de notas** donde la cabecera dice **longitud del cuerpo**. El cliente
leia dos bytes de un `f64` de ocho, la lectura se desalineaba y todas las notas salian `0.0`. El
sintoma fue un test de parafrasis fallando con «gano en 0 de 4». Arreglado, y el comentario en
`escribir_notas` deja escrito por que.

Y el sidecar, con `torch` tomando todos los nucleos, tumbo los tests de emulacion de red de
`mesh-worker-net`: **24 s -> 872 s** y **39/40 -> 29/40** entregas. Con un solo hilo, las mismas
notas en la mitad de tiempo (14,09 s -> 6,71 s).

### Cifras

- **1283 tests de Rust** definidos (1277 ejecutados, 6 ignorados) y **762 de Python**, con cobertura
  del 94,00 % sobre un minimo del 70 %.
- **226 documentos** y **38 ADR**. `scripts/verify.sh` en **20/20**.

## [3.8.0] - 2026-11-01

> **`utility_matching` se mide por primera vez y pierde.** La `rc1` cerró la Fase 1 del prompt 59.
> Esta versión cierra los dos tickets de validación que quedaban (A/B intercalado y stress de 1000
> tareas) y produce cuatro mediciones nuevas, tres de ellas sobre huecos que llevaban prompts
> abiertos.

### Lo medido por primera vez

- **`utility_matching` = 0,5282.** `policy-confidence-intervals-v2.md` la publicaba como «cota: entre
  0,2860 y 0,6154» porque nadie la había medido. Es **6,43 % peor** que no enrutar (constante
  0,5645) y gasta un 31 % más de tokens, a cambio de un 9 % menos de latencia mediana. Es la política
  que el ADR 0027 conserva como política del organismo.
- **El orden de las 140 tareas no era ruido.** 1000 extracciones con reemplazo, estratificadas por
  las 7 categorías reales, 200 remuestreos: el orden se reproduce **200/200** y `utility_matching` no
  gana **ni una vez**. La cobertura de 3 tareas de 140 se confirma fuera del arnés.
- **Las cuatro métricas emergentes, dentro del arnés.** `metrica_1` a `metrica_4` seguían midiendo
  con el juez viejo; la v4 se midió fuera de los tests, así que una regresión no rompía nada.
  `metrica_23` las recalcula con `EmbeddingJudge` y reproduce la v4 exactamente: cobertura 9/3/3 en
  los cortes 0,6/0,7/0,8, unión 42, mejor célula 39, 5 de 6 células quitables, ninguna célula débil.

### Lo que las NCM son y lo que no

- **Se suman al coste, no al score.** Bytes × 0,3955, tokens × 0,6301, coste 51,89 → 20,52. No eligen
  célula, así que no pueden mover una métrica del tejido.
- **El −40,31 % del tokenizador era de código, no de prosa.** Sobre el manifiesto de prosa da
  **−36,99 %** (55 362 → 34 884). Aplicar el de código al banco de tareas habría sido extrapolar de
  dominio; se añadió `--manifiesto` al script y se midió.

### Los dos criterios de detención, aplicados

- **A/B**: `utility_matching` cae un 6,43 % frente al mejor individual (límite 5 %) → **no se
  combina**.
- **Cuatro métricas**: ninguna baja. El criterio no se activa por las NCM; se activa —y se documenta—
  por `utility_matching`, que es lo que habría que revertir.

### El recuento, sin cuadrarlo a la fuerza

El prompt 60 afirma que 14 + los 5 tickets de su Fase 0 = 19/33. **Sólo 2 de esos 5 son tickets del
prompt 59** (T29 y T30). El recuento honesto es **16/33**, tres por debajo del umbral.

La release se emite por la regla que el prompt marca como bloqueante —**Fase 0 completa, 5/5**— y no
por la de 19/33, que no se alcanza. La discrepancia está publicada en
`docs/operations/volume-verdict-v38-final.md` en vez de escondida en un redondeo.

## [3.8.0-rc1] - 2026-11-01

> **La NCM es un compresor de bytes, y sólo eso.** Siete hipótesis medidas: dos aguantan y cinco se
> falsan con su cifra. Es un *release candidate* porque las Fases 2–4 del prompt 59 quedaron en 0 de
> 22; la regla de volumen sólo autoriza `v3.8.0` a partir de 19/33 y hay 11.

### Se cumple

- **NCM federada**: el residuo de rango entre nodos ahorra el **60,45 %** del tráfico (123 662 B →
  48 903 B). Reconstrucción exacta comprobada en las primeras 200 posiciones de los 16 documentos:
  16/16. La letra pequeña se publica: sin el fragmento en el receptor hacen falta **595,7 paquetes**
  para amortizar sus 2 783 281 B.
- **Tokenizador de código guiado por la predicción**: **−40,31 %** de tokens sin pérdida sobre
  `examples/ncm-code-manifest.txt` (260 446 → 155 457). Punto de equilibrio: **6,2 MB** de código.

### Se falsa, y se publica con su número

- **NCM por categoría**: +0,65 % en λ = 0,10 (umbral 10 %).
- **Residuo con xor**: +0,51 %; **con rango**: +5,88 % (umbral 20 %).
- **Perplejidad como gauge de dificultad**: r = **−0,0656**. Detecta registro (AUC 0,9354 en
  `uso_herramientas`) pero no dificultad. Su normalizador **satura**: 0 de 140 tareas baja de 1,0.
- **ComprExIT**: la precisión cae de **37,06 % a 20,29 %** en el corte de 4×. Un estado oculto de
  d = 64 en fp16 ocupa 128 B frente a 2 B de un id: para reducir 4× hay que conservar 1 de cada 256
  posiciones, no 1 de cada 16.

### Corregido

- **`count-tests.sh` se niega a contar con documentos sin versionar.** El commit `e48740c` publicó
  201 documentos cuando el árbol tenía 202: el recuento leía el índice, no el disco. Ahora falla y
  nombra el fichero.
- **`check-corpus-drift.sh`**: cuántos commits tocaron cada uno de los 16 documentos congelados.
- **El desempate del router** (`fallback_policy`): tres contadores en vez de dos, Beta de parámetros
  semienteros para el caso de empates pares, y dos implementaciones cruzadas de la misma
  probabilidad. `metrica_17` no cambia; `metrica_19` pasa de 0,1498 a 0,2442 en el umbral 0,50–0,60.

### El defecto de medición que casi publica un éxito falso

La primera versión del ticket 10 evaluó los logits de la secuencia **completa** en menos posiciones,
así que la precisión no podía bajar, y el informe publicó **41,70 %** con 4× de reducción: «la
hipótesis se cumple». Era falso. Submuestrear la evaluación no es comprimir el contexto: hay que
reejecutar el modelo con lo que queda. La cifra real es 20,29 %. El test
`test_la_precision_cae_al_cortar_el_contexto` existe para que no vuelva.

## [3.7.0] - 2026-10-31

> **La política deja de restar. No captura el margen, y se dice.** La `3.6.2` midió que el router
> rendía 0,4926 frente a 0,5918 de no enrutar. Esta versión construye la primera política que **no
> puede** rendir por debajo de la constante, mide si captura parte del +0,1240 del oráculo, y
> publica el resultado: **`%_margen_capturado = 0,0 %`**.

### Añadido

- **`PoliticaDeRepartoConFallback`** (`mesh-router/src/fallback_policy.rs`): empieza en la mejor
  célula y sólo se aparta con evidencia medida. Con la tabla vacía es la constante **al bit**
  (`assert_eq!` sobre la suma de puntuaciones, no una tolerancia), y hay un test que lo fija.
  La probabilidad de que un desvío gane usa una identidad exacta que evita integrar una Beta:
  `P(Beta(a,b) > 0,5) = P(Binomial(a+b−1, 0,5) ≤ a−1)`.
- **Gate de no-regresión del router**, puerta **19** de `verify.sh`: falla con «ROUTER REGRESIVO» si
  la política rinde más de un punto por debajo de la constante. Su detector se prueba contra el caso
  real de la `3.6.2` (0,4926 vs 0,5918), así que **el gate se ha visto fallar**.
- **`policy-confidence-intervals.md`**: bootstrap de 10 000 remuestras sobre las 140 tareas.
- **`fallback-final.md`**: los cinco experimentos y el diagnóstico de por qué ninguno captura.
- **ADR 0031**: la política primaria sigue siendo la constante y la condición de reapertura es el juez.

### Medido

| Política | score (CV) |
| --- | --- |
| Constante `llama-3.2-3b` | **0,5918** |
| Tabla binaria (Beta > 0,90) | 0,5918 — **0 desvíos** |
| Tabla Clopper–Pearson | 0,5918 — **0 desvíos** |
| Tabla delta con IC de bootstrap | 0,5918 — **0 desvíos** |
| Disparador por confianza del defecto | 0,5918 — **0 desvíos** |
| **Síntesis disparador + dimensión** | **0,5843** (−6,0 % del margen) |
| Oráculo | 0,7158 |

- **El gap es real**: IC 95 % de la diferencia emparejada `[+0,0496, +0,1504]`, `p = 0,0001`.
- **El listón no está sesgado**: la constante 0,5918 es el máximo de seis sobre esta misma muestra,
  pero su esperanza al remuestrear es 0,5917 (sesgo −0,0000). Es un líder claro, no un máximo frágil.

### Decidido

- **La política primaria sigue siendo la célula constante.** No porque el fallback reste, sino porque
  **no captura**: la mejor política que se movió restó.
- **`utility_matching` NO se marca `#[deprecated]`.** El ticket lo condicionaba a que el fallback
  capturara margen; no lo captura. Marcarlo sin sustituto dejaría al organismo sin política y con una
  advertencia que nadie puede resolver.
- **El fallback se queda como experimental**, porque hace imposible reintroducir un router que resta.

### Notas

- **Por qué no captura.** No es la clave de la tabla (deltas por dimensión de +0,02 a +0,04, con IC
  que cruza cero), ni el disparador (la confianza separa pero los rangos intercuartílicos se solapan),
  ni la elección de alternativa. El margen se concentra en **38 tareas con margen medio 0,4569** y
  **el bloqueo es el juez**: la contención de palabras clave premia respuestas largas, y una respuesta
  larga tiene más palabras clave *y* más confianza.
- **Cota superior publicada**: con la alternativa **oráculo** y un presupuesto del 40 % de desvíos, el
  techo es **47,7 %** del margen. Hay algo que capturar; falta la información para hacerlo.
- **El criterio de parada del ticket 1 era el instrumento equivocado**: los intervalos marginales de
  constante y router **solapan**, y aun así el gap es real. La comparación es emparejada por tarea y
  lo que decide es la varianza de la diferencia.

## [3.6.2] - 2026-10-31

> **Se mide el techo con el instrumento correcto, y el techo no estaba donde se creía.** La
> `3.6.0` concluyó que la especialización tenía un techo estructural del 37,5 % y que insistir en el
> enrutado era gastar recursos en una palanca muerta. Esta versión mide tres números que ningún
> release había medido y los tres corrigen esa conclusión.

### Añadido

- **`baseline-random.md`** — el rival que faltaba. `arXiv:2610.02762` mide que ningún router
  comercial supera al **azar entre dos modelos bien elegidos**. Medido en nuestro banco: siempre
  `llama-3.2-3b` **0,5918**, azar entre las dos mejores **0,5696**, router actual **0,4926**. El
  router **pierde contra las dos alternativas triviales**.
- **`confidence-auc.md`** — AUC de la autoconfianza por categoría. Agregado 0,812; **intra-tarea
  0,757** (matemáticas 0,936, razonamiento 0,779, conocimiento 0,778, código 0,669, depuración
  0,144). `creatividad` (1 acierto de 120) y `uso_herramientas` (2) se marcan **no fiables** en vez
  de promediarse.
- **`oracle-router.md`** — el techo absoluto. Oráculo **0,7158** frente a **0,5918** de la mejor
  constante: **+0,1240 de margen**. El techo **no es del banco**.
- **`confidence-router.md`** — la política por confianza simulada da **0,5521**: gana 10 puntos al
  router y pierde contra la constante y el azar. **No se implementa.**
- **`CascadaClopperPearson`** y `cota_superior_clopper_pearson` en `mesh-router`
  (`arXiv:2608.17994`): tercer decisor con su propia garantía — con probabilidad ≥ 1−α, la tasa de
  error de lo aceptado no supera α. Incluye `heredar_de` para no fingir una mejora sin datos.
- **ADR 0029** — el techo es de la política, no del banco, con la condición de reapertura.

### Corregido

- **`struct Fila` no deserializaba `confianza`.** El volcado tenía la confianza en las **840 filas**
  desde el prompt 49 y ninguna medición la había usado: el dato estaba y el instrumento no lo
  miraba. Mismo patrón que el gate de comentarios de la `3.6.0`.
- **`v3.6.0` se publicó con `check_metrics.py` en rojo** (161/160 documentos, 30/29 ADR). Corregido
  en el commit del prompt 52. Los tags se publican con el gate verde, siempre.
- **La conclusión «el techo es estructural» era un error de instrumento.** El ADR 0027 midió el
  oráculo con **requisitos** oráculo (37,5 %), no con **elección** oráculo (0,7158). Son dos cosas
  distintas y el ADR 0029 lo deja escrito.

### Decidido

- **No se sustituye el router por azar** aunque el criterio literal lo permitiera: el azar (0,5696)
  también pierde contra no enrutar, y `repartir_con_politica` sólo se usa en `cell_failover.rs`,
  donde elegir un reemplazo al azar empeoraría el failover.
- **No se implementa el router por confianza**: cumple el criterio del ticket (+10,0 puntos sobre
  `utility_matching`, justo en el límite) pero **no el del proyecto** — superar al peor candidato no
  es superar.
- **`CascadaClopperPearson` se adopta como decisor disponible, no por defecto.** Acepta 17 de 420
  muestras a α = 0,25: es la herramienta que dice cuánto se puede **demostrar**, y sobre este banco
  la respuesta es poco.

### Notas

- El **juez sigue siendo contención de palabras clave**, y eso acota todo lo anterior: una respuesta
  larga sube puntuación *y* confianza, así que parte del AUC de 0,757 y del margen de +0,1240 puede
  ser verborrea. Sustituir el juez es el requisito previo de `v3.7.0`.
- La hipótesis de que el defecto del router estaba en su reserva a la célula más barata **se probó y
  se falsificó**: cambiarla da 0,4926 idéntico, el fallback es código muerto.

## [3.6.0] - 2026-10-31

> **Se audita la causa, se encuentra el techo y se dice.** La `3.5.1` midió que la especialización
> estaba en el 15 %, por debajo del azar. Esta versión mide **por qué**, repara el defecto real y
> demuestra que el 70 % que pedía el encargo es inalcanzable con los datos que hay.

### Añadido

- **Auditoría de las tres hipótesis** (`docs/audit/routing-failure-analysis.md`): perfiles ruidosos
  (correlación 0,387, cinco pruebas por dimensión), requisitos mal predichos (`uso_herramientas` al
  **0 %**, `código` al **10 %**) y juez con varianza (descartada: 89,3 % de tareas con mejor clara).
- **El techo, medido**: con requisitos **oráculo** la especialización llega a **37,5 %** y ahí se para,
  exactamente la línea base de usar siempre la misma célula. Alcanzar el 70 % exige calidad por tarea,
  que no existe; queda registrado en el [ADR 0028](docs/adr/0028-next-phase.md) en vez de construirse
  de tapadillo.
- **`RolDeCelula`** con `Primaria`, `PrimerRespondedor` y `Respaldo`, dentro de `CelulaPerfilada` para
  que dos llamadores no puedan usar roles distintos sobre el mismo tejido. El primer respondedor entra
  sólo en tareas que no piden nada concreto: **23 respuestas finales sobre 62 consultas**.
- **`CellFailover`** en `mesh-orchestrator`, que reutiliza `repartir_con_politica` sobre el tejido sin
  las caídas en vez de reimplementar el reparto. Recupera **27 tareas** al caer `qwen2.5-3b`.
- **`quality_bench_tasks`** en el gate de métricas: deriva las tareas del banco contando las macros del
  `.rs` y las compara con lo que declara `quality.md`.
- **`docs/operations/road-to-hardware.md`**, `arm64-build.md`, `docker-lab-v2.md` y
  `two-machines-final.md`: estado real del hardware, con tres rutas reproducibles para ARM64.

### Corregido

- **El clasificador de requisitos.** El vocabulario no era el del banco: las listas decían
  `codigo, funcion, script` y los enunciados dicen «bucle for en Python», «constante en Rust», «Usa la
  calculadora». Sustituido por un vocabulario con pesos extraído de los 140 enunciados, y por
  puntuación en vez de acumulación — una tarea de depuración empieza por «Codigo Python» y antes exigía
  código **y** depuración a la vez. Cobertura 65,0 % → **98,6 %**, exactitud 58,6 % → **97,9 %**.
- **Un efecto secundario que se publica en vez de esconderse**: al reparar el clasificador, la
  puntuación media del organismo **empeoró** de 0,5833 a **0,5536** con más tokens (118,1 → 140,9). Con
  requisitos más precisos la cascada reconoce más a menudo que la célula barata no cumple y escala a las
  caras. El arreglo es correcto —detectar `uso_herramientas` el 0 % no era medir la tarea— y el
  empeoramiento está en la métrica que el ADR 0027 ya declaró insuficiente.
- **El test de tiempo intermitente**, con mediana de cinco mediciones y umbral relativo aplicado a
  **los dos** tests de tiempo. No se marca `flaky`: **10 pasadas seguidas, 10 correctas**.
- **`quality.md` decía «cien tareas»** desde el prompt 48, tres releases publicando una medición sobre un
  banco que ya tenía 140. Lo detectó la comprobación nueva del gate.
- **La primera versión del gate del banco no detectaba nada**: su regex contaba también las tareas
  comentadas. Se descubrió rompiendo el banco a propósito y viendo que la puerta pasaba.

### Medido y publicado aunque no sea halagüeño

- **La redundancia 6/6 es imposible con estas células**: **5 de 6 son esenciales**. `llama-3.2-3b`
  resuelve sola 7 tareas que ninguna otra resuelve, y ningún failover las recupera porque la respuesta
  no existe en el tejido. Exige capacidad, no política.
- **`smollm2-135m` no puede ni optar al papel de primer respondedor**: su razonamiento mide 0,00 y el
  mínimo por omisión es 0,30. Su sitio es `Respaldo`.
- **En producción la especialización sigue en 15,0 %** porque, con latencias de 1972 a 8834 ms, el 30 %
  de peso del coste decide más que la calidad. Con el coste neutralizado sube al 35,0 %. Se publican las
  dos cifras.
- **El hardware está bloqueado por entorno**: sólo `x86_64-pc-windows-gnu` instalado, sin Docker y sin
  acceso a las placas. El perfil de esta máquina sí está medido (11,07 GFLOPS, 6,48 GB/s, 6,4 GB VRAM).

## [3.5.1] - 2026-10-31

> **Se restaura la ontología del organismo, y se mide lo que se debía medir.**
>
> La `3.5.0` revirtió el ADR 0026 porque el organismo perdía **puntuación media** contra la mejor
> célula. El [ADR 0027](docs/adr/0027-category-error-and-restoration.md) deshace esa reversión, y **no
> porque el número fuera injusto**: la media aritmética no puede ver ninguna de las cuatro propiedades
> que el ADR 0026 promete. Medirlas por separado era la prueba que faltaba.

### Restaurado

- **La ontología del ADR 0026**: HECATE es un organismo pluricelular y el router es un órgano del
  tejido. La NCM sigue cerrada como compresor y no se reabre.
- **La condición de reapertura queda enmendada**: sólo se revierte si fallan **las cuatro métricas
  emergentes** y el fallo es robusto en tres configuraciones distintas de células. `mean_score` contra
  la mejor célula deja de ser tribunal y pasa a ser un dato más.

### Añadido

- **`crates/core/hecate-node/tests/four_metrics.rs`**: un instrumento, cuatro pruebas, sobre las 840
  respuestas reales ya medidas. No se vuelve a llamar a ningún modelo.
- **Métrica 1 · Cobertura — SE CUMPLE.** La unión de las seis células resuelve **78** tareas y la mejor
  célula sola **61**: **+17 tareas (12,1 %)** que sólo se resuelven gracias a que hay más de una célula.
  Ver [`coverage.md`](docs/benchmarks/coverage.md).
- **Métrica 2 · Redundancia — PARCIAL.** Cuatro de las seis células se quitan **gratis** (≤1 % de nota,
  ≥98 % de tareas resueltas). Las dos de 3 B se cubren entre sí: quitar cualquiera cuesta exactamente
  lo mismo (−19,68 %, 38 tareas), así que **ninguna célula es irreemplazable**. Ver
  [`redundancy.md`](docs/benchmarks/redundancy.md).
- **Métrica 3 · Célula débil — NO SE CUMPLE.** `smollm2-135m` no cambia nada: Δ **+0,0000**, cero tareas
  en las que sea necesaria. Resuelve 7 tareas por sí sola, pero todas las cubre otra. Ver
  [`weak-contribution.md`](docs/benchmarks/weak-contribution.md).
- **Métrica 4 · Especialización — NO SE CUMPLE, y es el hallazgo grave.** La utilidad acierta la mejor
  célula de cada tarea en **6 de 40** casos (**15,0 %**), la carencia en 8 (**20,0 %**), el azar sería
  **16,7 %** y usar siempre `llama-3.2-3b` acierta **37,5 %**. La política de especialización
  **resta 22,5 puntos** frente a una constante. Ver
  [`specialization.md`](docs/benchmarks/specialization.md).
- **El cruce de las métricas 1 y 4**, que es el diagnóstico que la media ocultaba: el tejido **puede**
  resolver 78 tareas, el enrutado aprovecha **54**, y **24 se pierden por elegir mal**. El cuello de
  botella no es el conjunto de células: es la política de reparto. Ver
  [`emergence-four-metrics.md`](docs/benchmarks/emergence-four-metrics.md).

### Documentado

- **`docs/audit/category-error.md`**: qué se midió, qué se creyó medir, por qué el número salió
  plausible, y las dos señales que lo delataban —el propio ADR 0026 avisaba del error que su cláusula
  cometía, y el signo cambiaba entre cinco y seis células—.
- **La corrección de la premisa**: el criterio `conjunto > mejor célula` es del **ADR 0026**, no del ADR
  0025. Se deja escrito porque atribuirlo al 0025 habría sido una corrección edificada sobre un hecho
  falso.

### No se revierte código

`CalibradorIsotonico`, `PoliticaDeReparto`, `UtilityMatching`, `CascadaConformal`, `CascadaCalibrada`,
`RouterSLM`, `CellHealth`, `TissueTopology`, `DimensionPosteriors` y `ExpertProfile` se quedan. Lo que
se retira es **la afirmación de reversión**, no el trabajo.

## [3.5.0] - 2026-10-31

> **La tercera y última medición del organismo, y su reversión.** Las dos razones que la `3.4.0`
> alegó para no publicar release están **cerradas**:
>
> 1. **La emergencia ya no está en el aire: está rechazada.** Medida cada célula sola, el organismo
>    calibrado hace **0,5833 contra 0,5857** de la mejor célula, con **2,75× tokens** y **1,88×**
>    latencia p50. Y el signo **se invierte** al añadir una sexta célula —con cinco ganaba por
>    0,0179—, así que la ventaja no era una propiedad del organismo: era una propiedad de la lista de
>    células. Por la regla escrita en el ADR 0026, la ontología pluricelular **se revierte** a la del
>    ADR 0025. Ver `docs/adr/0026-ter-third-and-final-measurement.md`.
> 2. **El gate cierra 18/18.** `scale.rs::veinte_nodos_…` llevaba rojo desde el prompt 46 y su
>    aserción contradecía el diseño: exigía **más de tres** modelos distintos a un selector
>    determinista. El test ahora comprueba lo que el sistema garantiza —tres modelos distintos y los
>    diecinueve pares vivos durante el calentamiento, que antes se descartaba con `let _ =`— en vez de
>    afirmar una propiedad que nunca se prometió.
>
> **Sobre los números de versión:** los prompts 47 a 49 pedían cerrar como `v3.7.0`, `v3.6.2` o
> `v3.7.1`. Ninguno existe: `Cargo.toml` estaba en **3.4.0** y el siguiente número era **3.5.0**, que
> es el que se publica. Inventar una versión intermedia habría roto la serie de tags.

### Añadido

- **`CalibradorIsotonico`, y la demostración de que hacía falta.** La confianza que devolvía
  `exp(media logprob)` **no era una probabilidad**: 0,6851 de media con **37,7 %** de aciertos reales,
  ECE **0,3080**. La cascada la comparaba con `alpha` como si lo fuera, así que el umbral vivía en una
  escala que no corresponde a ninguna frecuencia. Medido el AUC antes de implementar —es invariante a
  transformaciones monótonas, así que con AUC 0,5 ninguna calibración podría ayudar—: **0,7329**.
  Había señal y el problema era de escala. El ECE calibrado baja a **0,0598 fuera de muestra**.
  Ver `docs/benchmarks/calibration.md`.
- **`PoliticaDeReparto` y `repartir_con_politica`**: la política de reparto pasa a ser **un dato** y no
  una bifurcación copiada en cada llamador. `B + utilidad` da **0,5607 con 26,1 tokens**: mejor nota
  que la célula más barata **gastando menos**. Es la única palanca que mejora nota y coste a la vez.
- **`CascadaCalibrada` y el trait `Decisor`**: dos formas de decidir con garantías distintas —conformal
  de muestra finita frente a empírica por ECE— que no se pueden documentar con la misma frase, así que
  se distinguen en el tipo.
- **El criterio de aceptación, corregido en el código.** `criterio()` juzga ahora contra la mejor
  célula **medida** y no contra la más barata. `C` gana a la barata por **0,1567** y pierde contra la
  mejor por **0,0024**: lo primero mide el tamaño del modelo, lo segundo mide la organización.
- **Un control `Z` obligatorio** en el análisis de emergencia («usa siempre la célula de mejor perfil
  medio»), que es el rival que de verdad hay que batir.
- **La sexta célula**, `llama-3.2-3b` (2,0 GB), de otra familia y con herramientas 1,00, para que la
  cascada tuviera a dónde subir. Se midió con `--solo`, que añade sus filas al volcado sin repetir las
  700 respuestas ya medidas.

### Corregido

- **La dirección del ajuste isotónico.** La primera versión ajustaba el **error**, y PAVA produce
  funciones no decrecientes, así que fusionaba todos los bloques y publicaba una curva **invertida**
  (más confianza, más error). Se detectó porque no cuadraba con el AUC ni con la tabla por deciles, que
  cae de 0,9143 a 0,2286 de forma monótona. Se ajusta la **precisión** y se devuelve su complemento.
  Un instrumento roto también puede decir «no».
- **Una fuga de datos en la calibración.** La primera curva se ajustaba con las 700 muestras, la mitad
  de ellas de evaluación. Ahora se emiten dos artefactos: la completa, para desplegar, y la ajustada
  **solo con las tareas de calibración**, que es la que usa el análisis.
- **`quality-integration.rs`**, que seguía exigiendo 100 tareas y cinco categorías cuando el banco
  tiene 140 y siete desde el prompt 48.
- **`scale.rs`**, cuya aserción de «más de tres modelos distintos» contradecía un selector determinista.

### El ADR

- **`docs/adr/0026-ter-third-and-final-measurement.md`**: la ontología del ADR 0026 **se rechaza por
  medición** y se restaura la del ADR 0025. Lo que **no** cambia son los diez crates, el enrutado, el
  failover, el gossip, el transporte, el `ExpertProfile`, `DimensionPosteriors` ni la utilidad: lo que
  se retira es la **afirmación de emergencia**, no el código que la hacía medible.
- **Lo que no se pudo medir, y se declara:** `C` y `B + cascada calibrada` dan exactamente lo mismo
  porque con `alpha = 0,25` la cascada escala 70 de 70 y el tejido nunca llega a ejecutarse. La
  afirmación correcta es «no se ha podido medir el tejido», no «el tejido no sirve».

### Añadido en la primera medición (prompt 47)

- **`scripts/train-ncm-transformer.py`**, el entrenamiento del transformer de la NCM que nunca se
  había hecho. Descongela `NcmLayerFragment` (`SubwordNcmConfig(entrenar_fragmento=True)`, nuevo,
  con valor por omisión `False` para no invalidar las medidas anteriores) y lo entrena con objetivo
  causal sobre subpalabras. El checkpoint se elige por **menor pérdida de validación**, no por mayor
  top-1, para no elegir con la misma métrica que se publica.
- **`scripts/evaluate-ncm-transformer.py`**, que compara el modelo congelado contra el entrenado con
  el mismo instrumento y aplica la puerta `top1_sin_espacio >= 15 %` del prompt 45.
- **`hecate.ncm_tokenizer.recuperacion`**: la conversión `id -> bytes` y la relación entre top-1 y
  bytes recuperados, extraídas a un módulo porque las usan **dos** instrumentos y dos copias
  acabarían midiendo cosas distintas. Añade `porcentaje_bytes_sin`, la variante que ignora el token
  espacio.
- **`docs/research/08-ncm-transformer-objective.md`**, el objetivo elegido y los criterios de parada,
  fijados **antes** de ver la curva, con el presupuesto de tiempo medido (18,4 s/época a 32
  dimensiones).

### Añadido en la segunda medición (prompt 48)

- **La segunda medición del organismo, con cinco células heterogéneas y 140 tareas**, y su resultado:
  **C 0,4157 < A 0,4267 · B 0,4267**. Ni `C > B >= A` ni `C = A` a mitad de coste: el criterio del
  ADR 0026 **no se cumple y esta vez el conjunto rinde PEOR que la mejor célula**, que es la segunda
  causa de reapertura de ese ADR. La causa está medida tarea a tarea: la cascada escala 11 veces y
  **empeora en 5, con un delta medio de −0,0773 por escalada**; el reparto empata con A porque elige
  la misma célula en las 70 tareas. **La cascada se desactiva por omisión** y la ontología sigue en
  observación por una medición más. Ver `docs/benchmarks/emergence-v2.md` y `docs/adr/0026-bis-pluricellular-ontology-v2.md`.
- **Cinco células heterogéneas medidas**: descargados `qwen2.5-3b` (2,1 GB) y `smollm2-135m` (105 MB)
  porque en el equipo sólo había tres modelos sub-1B. El 3B gana razonamiento con **0,80** frente a
  0,40 y **pierde** código (0,68) contra un modelo ocho veces menor. Ver `docs/benchmarks/expert-profiles-v2.md`.
- **La quinta causa, que ningún prompt anterior había identificado**: el reparto sigue eligiendo una
  sola célula con cinco células heterogéneas, porque `shortfall_matching` elige *la más barata que
  cumple* y con umbral 0,40 medir 0,40 y medir 0,80 son lo mismo. El umbral colapsa la
  heterogeneidad. Ver `docs/benchmarks/shortfall-heterogeneous.md`.
- **Exploración ε-greedy** en el reparto (`Explorador`, `PoliticaDeExploracion`, `GeneradorLineal`:
  xorshift64* con semilla, sin añadir dependencias) y **plan de reparto consciente de la confianza**
  en el RouterSLM (`plan_de_reparto`, con rampa en vez de escalón). Ver `docs/benchmarks/exploration.md`
  y `docs/benchmarks/router-slm-exploration.md`.
- **El banco de calidad pasa de 100 a 140 tareas** con `Depuracion` y `UsoHerramientas`: las dos
  dimensiones del perfil que no tenían ni una tarea. La depuración exige **dos** aciertos para no
  puntuar por casualidad; el uso de herramientas exige **nombrar** la herramienta.
- **Etiquetas históricas `v0.1.0` y `v0.2.0` reconstruidas** con el criterio de que apunten al commit
  donde `Cargo.toml` cambia de versión. **`v0.5.1` no se crea**: su sección existe en el CHANGELOG
  pero ningún commit declara esa versión, y una etiqueta inventada es peor que una ausente. Ver
  `scripts/tag-historico.sh`.

- **La NCM medida como compresor frente a `zstd -19` y `gzip -9`**: sobre los mismos 10 documentos,
  **NCM 1,488 · zstd 2,324 · gzip 2,271**. La NCM comprime un **36 % menos** que `zstd` y es **12×
  más lenta comprimiendo y 500× descomprimiendo**, con pérdida cero en los tres. El tokenizador se
  entrena con 125 documentos y se mide con 10 que **no** participaron, para no publicar un ratio
  inflado por fuga de datos. **No se toca el diseño de la NCM**: es una medida, no un cambio. Ver
  `docs/benchmarks/ncm-vs-zstd.md`.
- **La medida del organismo pluricelular**, y su resultado: **no se ha podido demostrar que tres
  células decidan mejor que la mejor de ellas**. Instrumento `scripts/measure-emergence.py` (mide qué
  contesta cada célula, con qué confianza, en cuántos ms y con cuántos tokens) y análisis
  `crates/core/hecate-node/tests/emergence.rs` (aplica el juez, el reparto, la cascada, los posteriores
  y la política del tejido **con el código de producción**). Tres células × 100 tareas. Notas medidas
  con contención, la misma métrica de los tickets 2 y 6: **A 0,4287 · B 0,4337 · C 0,4337**, todas a
  822 ms de `p50`. La causa está medida y no es el mecanismo: **1 de 50 tareas admitía más de una
  célula candidata** y el reparto elige `qwen2.5-0.5b` en 49 de 50, porque en razonamiento sólo esa
  célula llega al mínimo de 0,40 que exige `Requisitos::estimar`. La cascada escaló 0/50. Ver
  `docs/benchmarks/emergence.md`.
- **`mesh_orchestrator::TissueTopology`**, la topología del tejido: qué células hay, qué skills cubre
  cada una y **quién es irremplazable**. `critical_cells()` se calcula quitando cada célula y mirando
  si alguna skill se queda sola, no contando cobertura por skill: una célula que es la única que cubre
  **dos** skills es un punto único de fallo por partida doble. `politica_para(skill)` conecta con la
  cascada conformal del ticket 6: **sin respaldo, escalar es intentar elegir una célula que no existe**,
  y la política correcta es aceptar la primera. 20 tests + 3 de integración, publicado en
  `GET /health`. Ver `docs/architecture/tissue-topology.md`.
- **`mesh_orchestrator::CellHealth`**, la salud instantánea de una célula: CPU, RAM libre, VRAM libre
  y temperatura, con `health_score()` como **mínimo de los márgenes** (no la media: una célula con CPU
  de sobra y la VRAM llena no puede servir un modelo que no cabe). Se publica en `GET /health` y
  **multiplica la calidad esperada del par**: `E[calidad] = calidad × P(servir)`. El «3×» que pedía el
  ticket es **2×** con multiplicación lineal, y está escrito así a propósito en vez de adaptar la
  fórmula al enunciado. 25 tests + 3 de integración. Ver `docs/architecture/cell-health.md`.
- **`mesh_worker_net::KvCacheType`**, el tipo de caché KV con el que se arrancó el motor de una célula:
  `Auto`, `F16`, `Q8_0`, `Q4_0`. El nodo **declara** (no pasa) lo que el operador puso en
  `--cache-type-k`, con `contexto_efectivo()` para que el plano de control sepa cuánto contexto cabe.
  `q8_0` deja **1,88×** el contexto de `f16` y `q4_0` **3,56×**. 11 tests. Ver
  `docs/architecture/backend-flags.md`.
- **Argumento `--kv-cache-type <auto|f16|q8_0|q4_0>`** en `hecate-node serve`.

- **`mesh_router::conformal_cascade`**, la cascada que sube de célula sólo cuando la barata no está
  segura. El umbral se calibra con **split-conformal** y corrección de muestra finita
  (`min(1, ceil((n+1)(1-alpha)/n))`), no con un percentil elegido a ojo. **La premisa del encargo
  estaba invertida**: pedía el percentil 90 para `alpha = 0.1`, que habría rechazado el 90 % de las
  respuestas correctas; el cuantil correcto es el percentil `alpha`. 24 tests, incluido el que fija la
  dirección. Ver `docs/benchmarks/conformal-cascade.md`.
- **`scripts/measure-conformal-cascade.py`**: mide la cascada contra «siempre el fuerte» y «siempre el
  barato» con **dos modelos reales** y confianza `exp(media logprob)` —una señal que el motor da de
  verdad, verificada antes de usarla—, calibrando con la mitad par de las tareas y evaluando con la
  impar. Resultado: la cascada escala el 20 % de las veces y acierta **exactamente** la mezcla
  ponderada ($0{,}8 \times 46\% + 0{,}2 \times 36\% = 44\%$), así que **el mecanismo es correcto y la
  célula cara de este par es peor que la barata** (36 % frente a 46 %). Se cierra PARTIAL en la parte
  de propiedad emergente: no hay, en este hardware, un par barato/caro con diferencia de calidad que
  la cascada pueda aprovechar.
- **`hecate.runtime.context_compressor`**, el compresor que deja el contexto de un tejido dentro del
  presupuesto de la célula que lo recibe. Núcleo: una proyección lineal `vocabulario x dimensiones`
  (356 160 parámetros, el **0,10 %** de un modelo de 0,5 B en Q4) entrenada por descenso de gradiente
  con pérdida contrastiva, **combinada** con cobertura IDF exacta. Medido sobre los documentos de
  prueba del split fijado por hash de ruta: con el **10 % del contexto se conserva el 100 % del
  recall**, y el azar necesita el 100 % para lo mismo. 27 tests. Ver
  `docs/benchmarks/context-compression.md`.
- **`scripts/measure-context-compression.py`**: instrumento con **dos controles** obligatorios —azar
  y paráfrasis— sin los cuales un recall del 100 % al 2 % del contexto se lee como un logro cuando
  lo que mide es coincidencia léxica.

- **`hecate.runtime.router_slm`**, la consciencia de una célula: decide `answer` o `delegate` en vez
  de elegir *a quién* preguntar, que es lo único que hacía `classify_skill`. El parseo nunca lanza y
  acepta dos formas —objeto JSON y `action: <valor>` al principio de una línea—, con la decisión por
  omisión en **responder** (`delegar` cuesta dos latencias y puede fallar; responder cuesta una).
  30 tests centrados en el camino de fallo, que medido es un tercio del tráfico. Ver
  `docs/benchmarks/router-slm.md`.
- **`scripts/measure-router-slm.py`**: el instrumento de la decisión, con dos modelos locales y
  **cuatro** cifras que sólo tienen sentido juntas (`cobertura`, `acierto_sin_omision`,
  `tasa_delegacion`, `acierto_decision`). Resultado medido: `qwen2.5-0.5b` acierta 0,59 frente al
  0,50 de «delegar siempre» —**+9 puntos, p ≈ 0,07, no significativo**— y su `tasa_delegacion` es
  0,944, es decir **no discrimina**. `smollm2-360m` tiene **cobertura 0,00** y no es viable.

- **`hecate.ncm_tokenizer.corpus`**, el reparto del corpus fijado por **hash de la ruta** del
  documento y no recalculado en cada corrida. El reparto anterior se movía al escribir
  documentación —114 documentos daban 12,34 % de línea base y 119 daban 10,70 %, sin tocar código—,
  así que ninguna comparación entre corridas era válida. El manifiesto vive en
  `examples/ncm-corpus-split.json` (versionado: `/data/` está en `.gitignore`) y
  `scripts/build-corpus-split.py` lo escribe o lo comprueba con `--check`, que es lo que corre en la
  puerta. Ver `docs/research/09-corpus-split.md`.
- **`hecate.ncm_tokenizer.corpus.editados`**: la deriva del texto se **informa** y no bloquea la
  puerta. Bloquearla obligaría a repetir una matriz de una hora cada vez que alguien corrige una
  errata, y un instrumento así acaba pasándose por alto. Lo que la puerta exige es que la
  *pertenencia* a una partición cuadre con la ruta, que es el invariante que de verdad importa.
- **`scripts/build-corpus-externo.py`**, que construye un corpus externo de 3 MB (Wikipedia + código
  Rust del propio repositorio) para medir si el cuello de botella era el volumen.
- **Cuatro palancas nuevas en `scripts/train-ncm-transformer.py`**, todas apagadas por omisión para no
  invalidar las medidas anteriores: `--externo` (corpus externo **sólo** en train), `--dropout`,
  `--weight-decay` y `--freeze-fragment` (la línea base congelada, ahora explícita).
- **`FragmentConfig.dropout`**, que no existía: `NcmBlock` llevaba el valor `0.0` codificado a mano, así
  que un flag de dropout en el entrenador no habría hecho nada. Se serializa solo porque `to_dict` usa
  `asdict`.
- **`BayesianPeerEstimator`** en `mesh-router`: media y varianza por par con olvido exponencial
  (Welford con decaimiento), intervalo inferior y una confianza `1 - exp(-efectivas/tau)` con
  `tau = 20`, que es lo que hace que una sola observación dé 0,05 y no 0,63. La confianza entra en el
  router por `calidad_ajustada_de`, y `/v1/metrics` publica `quality_sigma_avg`.
- **`ExpertCatalog`** en `mesh-router`: la tabla experto → modelo que el router necesita para resolver
  pesos que no están en el nodo, con `UbicacionPesos::Local` o `Mesh`. Ver
  `docs/architecture/expert-catalog.md`.
- **`tests/odar_ab.rs`**: el A/B de ODAR contra EWMA con la misma ventana, la misma exploración y el
  arrepentimiento medido contra la calidad **verdadera**, no la observada. ODAR baja el
  arrepentimiento **6,7 %** y sube la calidad por coste **6,3 %**. Menos que el 75,7 % del artículo, y
  se publica tal cual. Ver `docs/benchmarks/odar-ab.md`.
- **`docs/benchmarks/ncm-transformer-eval-v2.md`** y **`docs/benchmarks/ncm-transformer-small.md`**:
  la matriz de cuatro celdas sobre el manifiesto fijo y la puerta del 15 % aplicada.
- **ADR 0025**, que sustituye a ADR 0020 y cierra la línea: HECATE es un orquestador de LLMs y la NCM
  es un compresor de bytes.

### Corregido en la primera medición (prompt 47)

- **El evaluador de subpalabras medía la tarea equivocada.** `for objetivo, _ in grupo` desempaqueta
  el **primer** elemento del par —la entrada— en vez del objetivo, así que la tarea causal se estaba
  midiendo como «predecir el token de la misma posición»: daba 7,0 de pérdida donde tocaba 4,3. No
  fallaba ningún tipo ni ninguna forma de tensor, y los tests existentes pasaban porque probaban
  `porcentaje_bytes` con listas de enteros y nunca el camino que construye los objetivos. Lo delató
  comparar contra un segundo instrumento escrito aparte. Queda fijado en
  `tests/python/test_evaluacion_transformer.py` con un modelo que acierta si y sólo si los objetivos
  van desplazados.
- **La línea base unigram se ajustaba sobre los datos en que se medía.** Con suavizado de Laplace de
  masa 1 sobre 4 096 clases se añadían 4 096 pseudoconteos, que en un corpus pequeño dominan e
  **inflan** la entropía de la referencia, haciendo que el transformer pareciera mejor de lo que es.
  Ahora se ajusta en train, se mide en val y se interpola con una uniforme de peso 1e-6.
- **El criterio de parada confundía meseta con divergencia.** Paraba tras 3 épocas sin batir el
  récord, y truncó una corrida de 60 épocas en la 11 con el top-1 todavía subiendo. Ahora sólo cuenta
  el empeoramiento real (> 1 % sobre el mejor) y necesita 15 épocas seguidas.
- **`scripts/evaluate-ncm-v2.py`** importa la conversión de bytes del paquete en vez de duplicarla.

- **`scripts/audit-ncm-recovery.py`**, el instrumento que dice qué recupera de verdad el
  cuantizador. Barre 6 configuraciones de libro por 2 corpus y, con `--holdout`, mide con
  entrenamiento y evaluación **separados**. Ver `docs/benchmarks/ncm-recovery-audit.md`.
- **`scripts/build-aarch64.sh`**. Intenta la compilación cruzada y, si no hay enlazador, **no
  finge**: sale con código 2 y nombra el paquete que falta, con la alternativa de compilar en la
  propia placa. Verifica la arquitectura del artefacto con `file`.
- **`scripts/measure-two-machines.sh`** y `docs/operations/deploy-radxa-jetson.md`. El
  procedimiento para las dos placas y el instrumento que mide p50 y p95 por categoría entre
  ellas. **Ninguno de los dos se ha ejecutado**: no hay acceso físico a las placas.

### Corregido en la segunda medición (prompt 48)

- **El reparto del corpus se derivaba del contenido y eso volvía a mover el holdout.** La primera
  versión del ticket 1 usaba `cubo = sha256(texto) % 100`, que arregla que añadir un documento mueva
  a los demás pero **reasigna el documento editado**: con 20 de 100 cubos en validación y test, cada
  corrección de prosa tiene un 20 % de probabilidad de cambiar de partición. Medido al escribir este
  mismo prompt: cuatro documentos editados y dos nuevos invalidaron el manifiesto y obligaron a
  **repetir la matriz entera** con el cubo derivado de la ruta. Queda fijado en
  `test_editar_un_documento_no_lo_mueve_de_particion`.
- **La confianza del estimador bayesiano del enunciado daba 0,63 con una sola observación.**
  `1 - exp(-n)` con `n = 1` no es «confianza baja», y el test que la declaraba baja habría fallado. Se
  añadió la constante `tau = 20`: `n = 1` da 0,049 y `n = 100` da 0,993.
- **Las dos políticas del A/B daban resultados idénticos** (22,92 de arrepentimiento, 101/200) porque
  ninguna exploraba: un par sin medir vale `-inf` en EWMA y `-0,25` en ODAR, así que ambas se quedan
  con el primero para siempre. Se añadió una exploración del 10 % **igual para las dos**, y el defecto
  queda fijado como test porque también afecta al router de producción.
- **`docs/adr/README.md` no indexaba el ADR 0024.** Fila añadida junto a la del 0025.

## Prompt 45 (misma versión sin publicar)

Los cambios del prompt 45 quedan aquí porque comparten la misma versión sin publicar; van después de
los del prompt 46 por orden cronológico inverso.

### Corregido en las herramientas de medición

- **`scripts/verify.sh` no llegaba al final en este árbol de trabajo.** El paso 12 buscaba el
  binario en `target/debug/` escrito a mano, y aquí `.cargo/config.toml` redirige el directorio de
  compilación fuera del árbol para que OneDrive no sincronice los artefactos. El resultado era peor
  que un fallo ruidoso: la puerta moría en el paso 12 de 18 y **los seis últimos pasos no se
  ejecutaban nunca** en la máquina donde se preparan las releases. Ahora el directorio se le
  pregunta a `cargo metadata`, con `target/` como reserva cuando no hay intérprete de Python.
- **`free_port()` no reservaba el puerto que entregaba.** Enlazaba `127.0.0.1:0`, leía el número y
  cerraba el socket; otro binario de test en paralelo podía quedarse con él, el nodo hijo moría al
  enlazar y `esperar_escucha` acertaba igual contra el nodo del vecino. Medido: uno de cada cuatro
  `cargo test --workspace` completos fallaban con `handshake TLS: UnexpectedEof`. Ahora cada
  proceso **reclama un rango propio** de 200 puertos bloqueando el primero con un centinela que no
  se cierra. Cinco pruebas nuevas en `tests/port_allocation.rs`. Fila 30 de
  `audit/divergences.md`, cerrada.
- **`docs/targets.md` §1 no lo vigilaba ninguna puerta.** Declaraba 910 tests de Rust con 934
  reales —24 por detrás— mientras el encabezado del documento dice que se revisa en cada release.
  Ahora `check_metrics.py` comprueba sus cifras contra el recuento y `sync_metrics.py` las corrige.
- **La tabla de `docs/ncm.md` §5.bis publicaba una cifra de entrenamiento como si fuera de
  generalización.** El 25,8 % no se reproduce con el libro de códigos al azar (da 0,78 %); se
  reproduce entrenándolo sobre el mismo texto (25,54 %). Sobre texto no visto, el techo honesto es
  **9,65 %**. El detalle está en `docs/benchmarks/ncm-recovery-audit.md`.

### Añadido a las puertas

- **`adr_count`** se deriva en `count-tests.sh` (`docs/adr/NNNN-*.md`, sin el índice), se
  re-deriva en `check_metrics.py` y se vigila en la fila nueva de `targets.md` §1. Son **23**.

## [3.4.0] - 2026-10-30

Menor. Desbloquea la medición con una flota heterogénea —`--ingress-seed` ya declara la skill y la
latencia de cada par, que es la fila 28—, da la foto del enjambre en una sola petición
(`GET /v1/metrics/aggregate`), añade un juez con referencia externa, y **vuelve a medir `vote` con
ese juez para comprobar si su veredicto dependía del instrumento**. También deja escrito el
instrumento del soak test, que no se ha ejecutado.

Trece entradas entregadas y una decimocuarta que no se puede entregar aquí: el test en **dos
máquinas físicas** sigue bloqueado por no tener la segunda máquina. La simulación de un solo host
cubre el enrutado y la agregación, no la red ni el hardware heterogéneo.

| # | Qué | Commit |
| --- | --- | --- |
| 1 | `skill:valor` y `latencia:ms` por par en `--ingress-seed` | `c10fc37` |
| 2 | Dos máquinas simuladas en un host, y un fallo del selector | `55ea4c3` |
| 3 | El estado honesto de dos máquinas, y cómo se declara un par sin mDNS | `91a2fc8` |
| 4 | `divergences.md`: fila 28 cerrada, y el defecto que su arreglo trajo | `e761dd7` |
| 5 | `GET /v1/metrics/aggregate` y contador de pares ilegibles | `6dd3559` |
| 6 | Revisar la omisión de `--skill-aggregate` y dejar escrito por qué es `first` | `18539a9` |
| 7 | Juez con referencia que dice cuándo no sabe y delega en uno de reserva | `06aaacf` |
| 8 | Medir `k = 1` contra `k = 3` con el juez de referencia | `978aea5` |
| 9 | El script del soak test, que el repo pedía y no estaba versionado | `8860abb` |
| 10 | El CSV decía «fuera de OneDrive» y se escribía dentro | `d62df13` |
| 11 | La metodología del soak test y cómo leer su CSV | este commit |
| 12 | `targets.md` §4: estado tras la `v3.4.0`, con lo que sigue abierto | este commit |
| 13 | CHANGELOG y versión | este commit |
| 14 | Tag `v3.4.0` | el tag |

### Añadido

- **`--ingress-seed id=url[,modelo][,skill:valor][,latencia:ms]`.** Antes sólo existía
  `--skill modelo=skill`, y con él **dos pares que sirvieran el mismo modelo no podían tener
  especialidades distintas**; los pares declarados a mano entraban sin latencia y el router les
  aplicaba `UNKNOWN_PEER_LATENCY_MS` a todos por igual. Con los dos campos nuevos una flota
  heterogénea se monta desde la línea de órdenes. Un campo con `clave:valor` que no sea una de las
  dos claves conocidas **es un error**: aceptarlo como modelo convertiría una errata (`skill=math`,
  con `=` en vez de `:`) en un par que no enruta nunca, con el síntoma lejos de la causa.
- **`GET /v1/metrics/aggregate`.** Pide `/v1/metrics` **en paralelo** a todos los pares con
  `PEER_METRICS_TIMEOUT` (2 s) por nodo y devuelve `self`, `peers` y `summary`. Un par que no
  contesta sale marcado `unreachable` y no cancela el resto: la pregunta «¿qué nodo va mal?» no
  puede depender de que todos estén bien.
- **`peers_metrics_unreachable` en `/health`.** El agregado puede degradarse sin que nadie mire el
  agregado; el contador hace visible esa degradación en el sitio que ya se consulta.
- **`mesh-quality::reference`.** `ReferenceEvaluator` puntúa por similitud léxica contra la
  respuesta de referencia del banco, sin dependencias externas. Si el prompt no está en el banco
  devuelve `None` y **delega en un juez de reserva declarado**, porque `QualityEvaluator::score`
  necesita un número siempre; el resultado lleva la proporción de nota que vino del banco, que es la
  diferencia entre una cifra y una cifra inventada.
- **`scripts/soak-test.ps1`** y `docs/benchmarks/soak-test.md`. Una petición cada 10 s durante
  horas, con una fila de CSV cada 100: RSS, descriptores, `in_flight`, `requests_total` y
  percentiles. La pregunta que responde no es «cuánto tarda» sino «¿sigue tardando lo mismo dentro
  de cuatro horas?». **No se ha ejecutado**: no hay resultados que citar.

### Corregido

- **El CSV del soak test se escribía dentro de OneDrive.** La ruta se deducía con
  `Split-Path -Parent $repo`, que da el Escritorio, y el Escritorio está dentro de OneDrive: el
  comentario decía «fuera» y el código escribía dentro (`soak-20261029-174211.*` aparecieron en
  `OneDrive\Escritorio\hecate-target\soak`). Ahora se pregunta a `cargo metadata`, que es la ruta
  que ya usa la compilación. Una sola regla: lo que se regenera no se sincroniza.
- **La omisión de `--skill-aggregate` no estaba justificada.** Es `first`, y ahora está en una
  función (`default_skill_aggregate`) con su razonamiento escrito y un test que la fija. No es
  `quality` porque ese agregador espera al más lento de los `k` y porque el `quality_score` que lo
  ordena es un juez de similitud, no una medida de corrección; y desde luego no es `vote`, que la
  fila 24 mide como peor que no agregar cuando dos especialistas comparten relleno.

### Medido

- **El juez de referencia no cambia el veredicto sobre `vote`** (`benchmarks/k-comparison-reference.md`).
  En el escenario saturado —donde el especialista contesta la referencia literal— las dos cifras
  salen idénticas hasta el cuarto decimal, y eso es un problema de método del banco, no un hallazgo:
  un banco saturado devuelve la misma nota con cualquier instrumento. En el escenario sin saturar
  `quality` da 0,5780 con los dos jueces. **`vote` sigue peor con relleno compartido** (0,0476 frente
  a 0,6467 con `quality`), y la entrada se queda en `audit/divergences.md` porque el comportamiento
  sigue ahí.

### Abierto

- **Dos máquinas físicas.** La fila 28 se cierra en lo que dependía de este repositorio (declarar la
  flota desde la línea de órdenes) y sigue abierta en lo que no: la ejecución en hardware real. La
  simulación de un host no dice nada sobre la red ni sobre la contención entre procesos en máquinas
  distintas.
- **Soak test de cuatro horas con motor real.** El instrumento y la metodología están; la ejecución
  no. Requiere `llama.cpp` con el modelo cargado y una máquina que no se suspenda.
- **Agregación de métricas hacia un recolector.** El endpoint es JSON a propósito; un formato de
  scrape es otra decisión, no un detalle de implementación.
- **La suite de Rust falla de vez en cuando por el puerto, no por el código.** `free_port()` cierra
  el socket antes de entregar el número, y en la ventana otro binario de test puede quedarse con el
  puerto; el nodo muere al enlazar y el test se conecta al nodo del vecino. Medido: uno de cada
  cuatro `cargo test --workspace` completos, con el mensaje `tls handshake eof`. Queda como fila 30
  de `audit/divergences.md` con los dos arreglos posibles, porque los dos tocan más de lo que toca
  una versión de documentación.

## [3.3.0] - 2026-10-29

Menor. Cierra tres deudas que llevaban anotadas desde la `v3.2.0` —el punto único de fallo de un
salto, la nota de calidad comparada entre prompts y el banco de pruebas inalcanzable desde fuera—,
restaura la puerta que impedía que las cifras publicadas derivaran, y añade los tres tests de fuego
que nunca se habían hecho: mil peticiones seguidas, caída y vuelta de un par con otra dirección, y
veinte nodos con tres especialistas por consulta.

Las catorce entradas de esta versión, con su commit, para que ninguna se pierda en el relato:

| # | Qué | Commit |
| --- | --- | --- |
| 1 | Restaurar `scripts/check_metrics.py`, la puerta de las cifras | `fba057a` |
| 2 | Restaurar `scripts/sync_metrics.py` y sus 11 tests | `76b2555` |
| 3 | Paso de métricas en `scripts/verify.sh` (18 puertas) | `3ee4ef1` |
| 4 | B2 del ADR 0022: un salto con alternativa deja de ser un SPOF | `d9c4341` |
| 5 | `peer_quality` normalizada contra la media del prompt | `f99b2d9` |
| 6 | El juez y su banco pasan al crate `mesh-quality` | `9bb846a` |
| 7 | `GET /v1/metrics`: contadores, percentiles y gauges | `df5611d` |
| 8 | Mil peticiones seguidas sin fugas de descriptores | `736c783` |
| 9 | Reencuentro por gossip de un par que vuelve con otra dirección | `a264cbd` |
| 10 | Veinte nodos con `--skill-top-k 3` | `4d163c9` |
| 11 | `divergences.md`: filas 22, 23 y 25 cerradas; 28 y 29 nuevas | `64de0d2` |
| 12 | `targets.md`: §2.8, §2.10 y §2.12 cerradas; §2.14 a §2.17 nuevas | `62f3d8a` |
| 13 | CHANGELOG y versión | este commit |
| 14 | Tag `v3.3.0` | el tag |

### Añadido

- **La puerta de las métricas vuelve, y esta vez con una sola tabla de reglas.** El `check_metrics.py`
  que la `v3.2.0` había perdido se reescribe, y `sync_metrics.py` **importa** su tabla de reglas en
  vez de tener la suya: comprobador y sincronizador no pueden discrepar porque aplican el mismo
  objeto. Re-deriva de `git ls-files` y del recuento lo que puede (`version`, `verify_steps`,
  `docs_count`, `control_plane_crates`) y se niega a inventar lo que no (`rust_tests`,
  `python_tests`), diciéndolo. Cierra la fila 27 con una comprobación que faltaba: la sección más
  reciente del CHANGELOG tiene que ser la versión declarada, no una anterior ni posterior.
- **`GET /v1/metrics`.** `requests_total`, `requests_failed`, `requests_duration_ms` (p50/p95/p99),
  `peers_alive`, `peers_degraded`, `quality_score_avg` e `in_flight`, en JSON y sin una dependencia
  nueva. Las latencias se miden en el **camino completo** —parseo, enrutado, reenvío y agregación—
  porque es lo que paga el cliente, sobre una ventana móvil de 512 muestras. Con la ventana vacía los
  percentiles son `null` y no `0`: un cero fingiría una latencia que nadie ha medido.
- **Failover por alternativa declarada (B2 del ADR 0022).** `RoutingTable` pasa a
  `BTreeMap<u32, Vec<SocketAddr>>`, el worker prueba las direcciones en orden, `--route` acumula al
  repetir una capa y el anti-bucle usa un campo nuevo `tried` en la cabecera (`trace` lleva nombres de
  nodo y la tabla direcciones, así que el campo viejo no podía contestar «¿ya he llamado a esta
  puerta?»). El error cambia de `Peer` a `NoRoute { layer, tried }`, que dice cuántas se probaron; el
  ADR lo deja escrito porque contradice su propia redacción original. **Lo que empeora**: un salto
  muerto se sigue pagando —su timeout vence antes de probar el siguiente— y el plan tiene que traer
  réplicas.
- **Calidad relativa al prompt.** `registrar_calidad_con_prompt` registra las dos cosas en una
  llamada: la nota absoluta y el cociente contra la media de ese prompt, que es por donde ordena el
  router. La absoluta se queda en `/health` como `peer_quality` para poder ver el sesgo que el
  cociente corrige, y su acceso por par está bajo `#[cfg(test)]` para que nadie vuelva a enrutar por
  ella sin enterarse. **Lo que no arregla**: la escala, no la validez; el juez sigue siendo
  `MockEvaluator`.
- **Crate `mesh-quality`.** El juez, el banco de cien tareas y la regla del voto viven fuera del
  binario, y `tests/rust/tests/quality_integration.rs` los usa desde un crate externo. `normalizar_voto`
  se movió con ellos porque la medición de `--skill-top-k` llama a la regla de verdad a propósito.
- **Tres tests de fuego.** `resource_leak.rs`: 1000 peticiones en serie, `in_flight` a cero cada 100 y
  **167 descriptores antes, 167 en las diez muestras, 167 al final**. `gossip_recovery.rs`: A aprende
  de B sólo por anuncio, B muere, B′ vuelve con el mismo `node_id` y otros puertos, y A vuelve a
  enrutarle **en 20 ms**. `scale.rs`: veinte procesos con `--skill-top-k 3`, 100/100, p50 3,66-4,65 ms
  y p95 5,35-9,69 ms, **sin punto de ruptura** porque nada se acerca al umbral de 100 ms.
- **Documentación**: `benchmarks/resource-stability.md`, `benchmarks/gossip-recovery.md`,
  `benchmarks/scale-20.md`, §10.bis de `architecture/v3-ingress-federation.md` y las filas 28 y 29 de
  `divergences.md` —una semilla de ingress no puede declarar skill ni latencia de un par; `/v1/metrics`
  no es un histograma y habla en milisegundos donde el ticket decía `_seconds`—.

### Corregido

- **Un nodo sólo se podía entrar por el principio de uno de sus fragmentos.** El test de B2 lo
  destapó: una réplica que no cubre el hueco entero no sirve como alternativa, y una declaración que
  empieza a mitad de un fragmento se rechaza con un mensaje que lo dice. Está documentado en el test
  porque es la trampa que hace fallar la primera topología que uno escribe.
- **`docs/benchmarks/k-comparison.md` prometía a futuro lo que esta versión hizo.** Decía que la
  corrección de fondo, «si alguna vez hace falta reutilizar el banco desde fuera», era sacarlo a una
  biblioteca. Ya lo es, y el documento lo cuenta en pasado.
- **`docs/benchmarks/quality.md` describía el banco como `cfg(test)`.** Se compila siempre desde que
  es una biblioteca, y la garantía nueva está escrita donde se lee.
- **Una fila partida en `divergences.md`.** Las filas 27 y 28 quedaron pegadas en una sola línea y
  Markdown habría renderizado una fila rota.

### Premisas de los tickets que resultaron falsas

- **El intervalo de gossip por omisión no es de 30 s: es de 5000 ms** (`main.rs`). El test de
  recuperación usa 200 ms y lo dice; el mecanismo probado es el mismo.
- **`--ingress-seed` no tiene campo de latencia ni de skill.** El test de veinte nodos esquiva el
  problema declarando `--skill` por modelo **desde la cabeza**, y la limitación queda como fila 28.
- **`requests_duration_seconds` se publica como `requests_duration_ms`.** El nombre y la unidad
  tienen que coincidir; el resto del desacuerdo con el ticket está en la fila 29.

## [3.2.0] - 2026-10-29

Menor. Cierra las deudas que la `v3.1.0` dejó abiertas, y la más importante de las cinco no se
cierra implementando sino **decidiendo y diciéndolo**: el failover de un salto del pipeline queda
elegido y sin codificar, que es el estado honesto y no el que se anuncia.

La sesión se hizo además con el escritorio en OneDrive y el repositorio git fuera de él, porque
OneDrive había reemplazado el fichero `.git` por un directorio vacío tres veces. Eso explica la
primera fase y la mitad de los ficheros nuevos.

### Añadido

- **TLS mutuo en el ingress (`--tls-client-ca`).** Exige un certificado de cliente encadenado a esa
  CA y rechaza en el handshake a quien no lo traiga. Sin el flag no cambia nada. La diferencia con
  TLS es una línea —`with_no_client_auth` frente a `with_client_cert_verifier`— y por eso las dos
  rutas comparten constructor. Dos trampas medidas y documentadas en `SECURITY.md`: **TLS 1.3 deja
  completar el `connect()` del cliente antes de que el servidor lo rechace**, así que un health check
  que sólo pruebe el handshake no prueba nada; y un certificado de hoja pasado como `--tls-client-ca`
  **se acepta al cargar**, porque `webpki` no mira `basicConstraints` en el ancla. `src/tls.rs`,
  `tests/tls.rs` (7 pruebas).
- **Del tap a un adaptador LoRA (`telomerase/tap_adapter.py`).** El tramo que faltaba entre lo que un
  nodo sirvió y lo que aprende. `NcmTokenizer.text_to_frames` convierte texto en tramas con un byte
  por componente, así que cuando `frame_dim == d_model` las tramas **son** activaciones y el
  emparejamiento es `frames[:-1]` → `frames[1:]`: dimensiones que cuadran por construcción y ninguna
  capa inventada. `train_from_tap` devuelve el adaptador y su `payload`, que entra en `merge_payloads`
  sin conversión. Medido: 24 pares, 264 tramas, validación 0,280508 → 0,025674 (90,85 %), 3,62 s,
  determinista (`benchmarks/tap-to-lora.md`). **Lo que no hace, en el módulo y en el benchmark:** las
  tramas son un frontend de bytes, no una representación semántica, así que se aprende a predecir la
  trama siguiente y no lo que al usuario le gustó.
- **`extract_training_pairs` se niega a aprobar lo que no está puntuado.** Un `quality_score` nulo no
  cuenta como nota buena; con la puntuación apagada el filtro devuelve vacío y `train_from_tap`
  aborta en vez de devolver un adaptador intacto con aspecto de entrenado. Y una sola muestra se
  rechaza antes de entrar al bucle: se puede entrenar y no se puede validar.
- **`preferred_pairs`**, el filtro que el contrato de `quality.rs` sí sostiene: agrupa por prompt y
  conserva la mejor de cada grupo, en vez de comparar notas de preguntas distintas.
- **Medición de `k = 3` frente a `k = 1`** sobre las 100 tareas del banco
  (`benchmarks/k-comparison.md`). `quality` casi triplica la puntuación media de un nodo único
  (0,2522 → 0,6515); `vote` **empata exactamente** con él cuando los especialistas discrepan y
  **pierde un 81 %** cuando dos de ellos comparten una plantilla de relleno (0,0476). La mayoría de
  un enjambre no es la mayoría de una población informada.
- **ADR 0022 · el failover de un salto.** Elige la opción B2 —el plano de control empuja varias
  direcciones por capa y el worker las prueba sin conocer el plan—, rechaza B1 por romper la
  dirección de dependencia y rechaza **por medición** la opción A: reintentar el mismo puerto cuesta
  otros ~2 s y devuelve el mismo `os error 10061`. La regla anti-bucle —no probar una dirección que
  ya esté en la traza— queda como precondición, no como nota al pie.
- **ADR 0023 · los cuatro modos eran tres estados y una transición.** `NodeMode` declara tres
  variantes; *Growth* es `GrowthAction` (`Replicate`/`ExtendDepth`/`AddExpert`), que cambia **qué
  ejecuta** cada nodo y no **en qué modo está**. La regla queda escrita: un estado responde «qué es
  este nodo ahora» y se consulta sin efectos; una transición responde «qué va a pasar» y produce un
  cambio en el plan.
- **`scripts/fix-git-dir.ps1` y sus pruebas** (6 escenarios, 14 comprobaciones en un arnés propio
  porque Pester 3.4 no comparte sintaxis con la 5). Repara el puntero `.git` cuando OneDrive lo
  reemplaza, y **se niega a tocar un clon de verdad**: si el directorio contiene `HEAD` y `objects`,
  no es un puntero roto, es un repositorio, y lo dice.
- **Comprobación de entorno en `scripts/verify.sh`.** Antes de la primera sección: distingue un clon
  real de un directorio vacío con el nombre `.git`, un puntero a un destino inexistente y un fichero
  que no empieza por `gitdir:`, y nombra el script que lo arregla. No cuenta como paso porque
  verifica el entorno, no el código.
- **`docs/operations/onedrive-shield.md` y `sync-workflow.md`.** El incidente, el diseño de tres
  piezas y el ciclo normal. Con la medición que corrige la premisa del ticket: `+r +h +s` impide
  sobrescribir el contenido pero **no impide borrarlo**, así que reduce el riesgo de corrupción en
  sitio y no elimina el de reemplazo. La protección real es `GIT_DIR`/`GIT_WORK_TREE`.
- **`docs/operations/two-machines-test.md`.** El procedimiento completo para medir en dos máquinas
  físicas, con las trampas por delante y una tabla de resultados vacía. **No se ha ejecutado**, y lo
  dice en su primera línea.

### Cambiado

- **`docs/audit/divergences.md`** refleja el estado real: se cierran la 10 (TLS) y la 21 (el tap), la
  22 pasa de «abierta» a «decidida sin implementar», y se añaden cuatro nuevas—la nota de calidad
  comparada entre prompts, el voto que puede perder contra un nodo, el banco no reutilizable y mTLS
  como pertenencia y no identidad. Dos defectos del propio documento, corregidos: la tabla de
  severidad tenía las filas Media y Baja sin criterio, y el §2.3 se titulaba «no existe» cuando el
  tap llevaba una versión existiendo.
- **`docs/targets.md`** al estado de la `v3.2.0`: §2.3, §2.5, §2.7 y §2.9 cerradas con lo que queda
  nombrado en el mismo párrafo; §2.4 reetiquetada; §2.8 abierta con la decisión del ADR 0022. Cuatro
  secciones nuevas (§2.10 a §2.13) para los huecos que encontró esta sesión.
- **`README.md` §3** pasa de «Operating modes: four, not three» a «three states and one transition», y
  **retira una promesa falsa**: el nodo autónomo no entrena su adaptador solo.

### Corregido

- **El `STATUS.md` desfasado tras separar el frente de trabajo.** Tres de sus cuatro cifras se habían quedado en el
  árbol anterior. Ahora se miden con `count-tests.sh` sobre el árbol real y se escriben a mano, lo
  que lleva a la nota siguiente.
- **Un tap con una sola muestra entrenable reventaba dentro de `split_samples`** con «hacen falta al
  menos dos muestras para validar», un mensaje que habla de validación y no de lo que le falta a
  quien llama. Ahora se corta antes con `MIN_SAMPLES` y un mensaje que lo dice.

### Retirado

- **`scripts/sync_metrics.py` y `scripts/check_metrics.py`**, al separar en
   propio repositorio. El bucle de métricas queda en `count-tests.sh` (que escribe
  `examples/metrics.json`) y `STATUS.md` se actualiza a mano. **La puerta que detectaba la deriva
  entre `STATUS.md` y el recuento ya no existe**, y se dice aquí en vez de dejarlo implícito: es el
  tipo de comprobación que se echa de menos justo cuando hace falta.

### Notas

- **La historia de `origin/main` se reescribió a mitad de sesión**, cuando la otra sesión separó
   su frente de trabajo. Los commits de los tickets 1 a 9 sobrevivieron como contenido con hashes nuevos; el del
  ticket 11 se perdió en un `reset` de la rama compartida y hubo que recuperarlo de un objeto
  colgante. Lección operativa, escrita aquí porque es del proyecto y no de la sesión: con dos sesiones
  sobre el mismo repositorio, **cada commit se empuja inmediatamente**.
- **La fecha de esta entrada es la del reloj, no la que pedía el guion del ticket** (`2026-10-31`,
  dos días por delante). Un CHANGELOG con fecha futura no se nota hasta que alguien lo compara con el
  tag.

## [3.1.0] - 2026-10-29

Menor, y con una deuda de idioma saldada. Cierra los cinco tickets que quedaban de la `v3.0.0` y
añade los cuatro que la auditoría pedía: **el tap de conocimiento**, **TLS en el ingress**, una
**medición a diez nodos** y el cuarto agregador. Tres tickets más llegaron con una **premisa
parcialmente falsa** y se documentaron midiendo antes de escribir código, como en la `v3.0.0`.

### Añadido

- **El tap de conocimiento (`--tap`).** Cada consulta a un par se guarda en un JSONL persistente
  —`prompt`, `response`, `quality_score`, `source_node`, `routed_node`, `timestamp`— y
  `GET /v1/tap/export` lo publica en NDJSON o en JSON, con `?limit=N` para las más recientes. Es el
  objetivo más distintivo de la declaración inicial y hasta hoy `git grep -w -i tap` no devolvía una
  sola aparición. **Lo que el tap no hace, y se dice en el módulo y en la documentación**: no mueve
  pesos. Eso es la telomerasa, por promedio. `crates/core/hecate-node/src/tap.rs`, `tests/tap.rs`.
- **La calidad medida decide el enrutado.** `PeerReliability` mide la nota media de cada par con la
  misma EWMA que la latencia (0,3) y `ExpertHandle::quality` la lleva al router, que la usa **antes**
  que la latencia cuando los dos candidatos la tienen. `/health` publica `peer_quality`. Sin esto el
  tap sería un cuaderno: se escribe y nadie lo lee.
- **`--skill-aggregate vote`.** Cuarto agregador: se espera a todos y gana el texto que más
  especialistas repiten tras normalizar. Declara `skill_moe_votes`, `skill_moe_winner_votes` y un
  `skill_moe_agreement` de `unanime`/`mayoria`/`relativa`. `relativa` existe para el caso en que
  tres especialistas dicen tres cosas: gana una por orden y la respuesta lo dice.
- **TLS en el ingress.** `--tls-cert` y `--tls-key` encienden TLS 1.2/1.3 en todo el ingress;
  `/health` publica `tls_enabled`. `rustls` ya estaba en el árbol por `quinn`, así que el trabajo fue
  el envoltorio, no una pila nueva. El servidor HTTP pasa a ser genérico sobre el flujo, de modo que
  el camino con y sin TLS **es el mismo código**. ADR 0021, `tests/tls.rs` (4 pruebas).
- **Un `400` en claro para quien habla HTTP plano contra el puerto TLS.** Se mira el primer byte (un
  `ClientHello` empieza por `0x16`) y se contesta el motivo en vez de cerrar en silencio, que dejaría
  un «no responde» indistinguible de un nodo caído.
- **`PeerReliability`: cortacircuitos por par.** `--peer-failure-threshold` (3 por omisión) fallos
  consecutivos y el par deja de recibir tráfico durante 30 s; un acierto lo rehabilita.
  `/health` publica `peers_degraded`. Un `4xx` no cuenta: la petición estaba mal.
- **`GET /v1/tap/export` y `tap_entries`/`tap_dropped` en `/health`.** Un fallo al escribir el tap
  **no rompe la petición**: es observación, no servicio.

### Cambiado

- **`STATUS.md` en inglés.** La política de idioma de `targets.md` §5 lo pedía y era la última puerta
   de entrada en español. `SECURITY.md` entra con él en la misma política. La traducción no es literal:
  el informe recoge lo que la `v3.1.0` trajo y lo que sigue faltando.
- **`docs/targets.md`**: §2.7 (TLS) cerrado, §2.1 y §2.3 «cerrado en parte» con lo que falta nombrado,
  §2.9 nuevo (el tap), §2.8 sigue abierto.
- **`docs/audit/divergences.md`**: las filas 10, 16, 18 y 20 marcadas con fecha y commit; dos filas
  nuevas, 21 (el tap, cerrado en parte) y 22 (**un salto del pipeline es un punto único de fallo**,
  abierta, severidad Alta).
- **`docs/audit/goal-audit.md`**: §4 con dos de los tres abandonos de producto ya cerrados y §8 nueva
  con el estado tras la `v3.1.0`.
- **`clippy::struct_excessive_bools`** se acepta en el código y no en `Cargo.toml`: la invocación
  obligatoria de `clippy` lleva `-D warnings`, que anula el `allow` del manifiesto.

### Medido

- **Diez nodos, cien peticiones** (`docs/benchmarks/scale-10.md`): 100/100, p50 **0,88 ms**, p95
  **15,68 ms**. Es la primera medición por encima de cuatro procesos. El p95 es casi 18× el p50 y su
  causa **no está identificada**: se enumeran los candidatos y se deja como pregunta abierta.
- **El pipeline con un nodo del medio muerto** (`docs/benchmarks/pipeline-failover.md`): la cadena se
  rompe, los dos procesos de los extremos siguen vivos, y el fallo cuesta **~2 s constantes**
  (2044,5 / 2048,9 / 2050,5 ms). Los ~2 s **no** los explica el código de este repositorio —no hay
  `sleep` ni reintento en el camino— y el documento lo dice en vez de inventar una causa.
- **El juez, corregido dos veces.** Construir el desglose por categoría destapó dos defectos propios
  de la `v3.0.0`: «el juez ganó» contaba «eligió un máximo», que es tautológico, y la puntuación
  creativa era longitud pura.

### Premisas falsas encontradas

Tres tickets describían algo que el código no hace. Se documentaron con líneas de código antes de
escribir nada:

1. **El tap con `--skill-top-k`.** No es un tap: elige y descarta. Se implementó el registro real y
   se dice que no mueve pesos.
2. **El failover en el salto del pipeline.** La tabla de reenvío tiene **una** dirección por capa
   (`worker.rs:88`) y no hay reintento (`:741`). `failover()` existe, pero en el plano de control, y
   repara la petición **siguiente**.
3. **Las latencias simuladas de 10 a 100 ms en la medición a diez nodos.** `--ingress-seed` acepta
   `id=url[,modelo]`: no hay campo de latencia, así que todos los pares entran con la misma. Se
   midió lo que sí era posible y se dice qué no se midió.

## [3.0.0] - 2026-10-29

Mayor por dos motivos, y ninguno es cosmético: **la NCM devuelve un tipo distinto de respuesta**
(texto además de activaciones) y el proyecto **declara por escrito qué es y qué no es**, que es un
cambio de contrato con quien lo lee.

Esta versión no añade un pilar. Ejecuta la consolidación que salió de la auditoría del 2026-10-29
([`docs/audit/goal-audit.md`](docs/audit/goal-audit.md)): decidir qué es la NCM, probar el pipeline
por capas y construir la métrica de calidad. Dos de los tres tickets de la `v3.0.0` llegaron con
una **premisa falsa** y se corrigieron midiendo antes de escribir código.

### Añadido

- **La NCM llega a texto.** `NcmCodeHead.forward_and_decode` y
  `NcmConditionedCodeHead.forward_and_decode` cierran la composición activaciones → códigos →
  tramas → texto: era el último tramo que faltaba en el plano de datos, que hasta ahora sólo sabía
  responder matrices de `float32`. Nuevo protocolo `_TextDecoder` (extiende `_CodeDecoder`) para no
  romper a los llamadores que sólo reconstruyen tramas.
  **Con la configuración por omisión el texto no es legible**, y eso no es un fallo del método:
  ver «Medido» más abajo.
- **El pipeline por capas, probado con tres binarios reales.** `tests/pipeline.rs` arranca tres
  procesos `hecate-node serve` con `--layers 0-3 / 4-7 / 8-11` y su `--route`, manda una petición a
  la cabeza y exige tres cosas: que la traza sea la de los tres nodos en orden, que la última capa
  sea la 11 y que **el payload sea idéntico byte a byte al de un nodo único con las doce capas**.
  Sin la tercera, una cadena que devuelve bytes del tamaño correcto pasaría igual que una que
  calcula lo que debe.
- **Veinte tareas con respuesta de referencia** (`benchmark_quality.rs`, compilado sólo bajo
  `cfg(test)`): cinco de matemáticas, cinco de código, cinco de conocimiento y cinco de
  creatividad, con un scorer F1 sobre multiconjuntos de tokens y sin dependencias externas. Permite
  zanjar la única pregunta que un conjunto de tareas puede zanjar: si elegir por puntuación acierta
  más que elegir al azar.
- **`docs/architecture/pipeline.md`**: cómo funciona el encadenamiento por capas, qué banderas lo
  configuran hoy y qué falta para que un cliente con un prompt pueda usarlo.

### Medido

- **El pipeline por capas no cambia el resultado.** Tres nodos y un monolito con las mismas doce
  capas producen payloads **idénticos byte a byte**. La latencia sí cambia: **8,85 ms** el pipeline
  de tres saltos frente a **3,68 ms** el nodo único (p50 en loopback, plano de datos simulado). El
  pipeline es 2,4× más lento porque paga una ida y vuelta por salto para ahorrarse un cómputo que
  aquí no cuesta nada. Se publica así y no se finge la comparación que daría la ventaja al
  pipeline, que exigiría un modelo que no quepa en un nodo.
- **El techo de la NCM lo pone el cuantizador, no la cabeza.** Con los códigos **exactos** —una
  cabeza perfecta— el tokenizador recupera el **0,83 %** de los bytes con `codebook_size=32` y tres
  etapas. El techo es de capacidad y se mueve: `K=128` da 3,96 %, `K=512` con cuatro etapas 13,3 %
  y `K=2048` con cuatro etapas 25,8 %, con el error medio bajando de 52,8 a 1,23 unidades de byte.
  Para acertar un byte hace falta un error menor que 0,5. **Conectar la cabeza no habría producido
  texto legible**, y ninguna mejora de la cabeza lo arreglaría.
- **El cuantizador conserva estructura, pero poca.** Su error es **1,87× menor** que el de códigos
  aleatorios (55,4 frente a 103,6). No es ruido; es una aproximación gruesa.
- **Ordenar por referencia bate al azar.** Sobre las veinte tareas con tres candidatas distintas,
  el juez acierta **20/20** con nota media 1,00 frente a **6,67/20** y 0,33 del azar. Con tres
  candidatas **idénticas** acierta 20/20 igual que el azar: 20,00. Las cuatro cifras están fijadas
  como aserciones, así que el informe no puede caducar en silencio.

### Corregido

- **Dos premisas falsas de los tickets de esta versión, detectadas antes de implementar.** El
  ticket del pipeline pedía «conectar `plan_swarm` + `forward_levels`» porque «el ingress no los
  encadena»: el encadenamiento existe desde la `v0.4.0` en `worker.rs:727`, las tablas las
  construye `rewire()` (`lib.rs:478`), la entrada es `Cluster::forward` (`lib.rs:744`) y
  `serve --route` lo configura desde la CLI (`main.rs:459`). Lo que faltaba era la prueba a nivel
  de binario. El ticket de la NCM daba por hecho que conectar la cabeza produciría texto, y no
  puede: el límite está en el cuantizador.
- **Un fallo en el instrumento del banco de calidad.** La línea base del azar contaba `1/n` como
  probabilidad de acertar, así que con candidatas idénticas el juez «ganaba» 20 a 6,67 — una
  victoria inventada justo en el caso que interesa medir. Elegir al azar entre tres copias de la
  misma respuesta acierta **siempre**: la probabilidad es `empates / n`.
- **El `CHANGELOG.md` tenía dos encabezados `## [2.3.0]`.** El primero contenía tres entradas
  duplicadas de la `2.4.0`, y lo introdujo el commit de release de esa versión al anclar el
  reemplazo en el encabezado equivocado. Eliminado; ninguna puerta lo detectaba porque
  `check_changelog_history` comprueba que cada etiqueta tenga sección, no que sea única.

### Sin hacer, y por qué

- **`ForwardGenerate` como RPC nuevo, cableado en el ingress.** Sería construir una superficie de
  servicio para un componente que a la capacidad por omisión devuelve ruido. El requisito previo es
  capacidad —`codebook_size` de miles, cuatro o más etapas, libros entrenados— y eso es un proyecto
  de entrenamiento, no de cableado. El orden está escrito en `docs/ncm.md` §5.bis.
- **«Enjambre de tres nodos contra nodo único» medido sobre texto.** No se hace, y no es un olvido:
  con el mismo backend en todos los nodos la selección es un empate por construcción, y el
  `--mock-backend` de los tests devuelve la misma cadena en todos. La fila del empate está medida y
  publicada. Montar tres nodos y presentarlo como una comparación sería medir el andamio.
- **El test que pedía el ticket de calidad**: «si la salida es coherente (o al menos no es ruido),
  el test pasa». No es un criterio: una prueba que no puede fallar no mide nada, y «coherente» no
  tiene definición operativa. Se sustituyó por una fracción de bytes recuperados exactos, que es
  falsable, y por una comparación contra el azar.
- **`--pipeline` como bandera de `serve`.** La cadena ya se configura con `--layers` + `--route`. Un
  flag que sólo cambia el nombre de lo que existe es el tipo de exceso que la auditoría señaló.

## [2.4.0] - 2026-10-29

### Añadido

- **Un juez de respuestas, para poder agregar por algo más que la longitud.** `--skill-aggregate`
  acepta un tercer valor, `quality`: se espera a todos los especialistas y gana el que el juez
  puntúa más alto. La respuesta declara `quality_score`, `skill_moe_scores` (la nota de **cada**
  especialista) y `skill_moe_selected`. Sin la lista de notas, una elección por puntuación es
  indistinguible de una por azar.
  El juez vive detrás del trait `QualityEvaluator` (`src/quality.rs`), así que sustituirlo por uno
  de verdad no toca el camino de la petición. El de referencia puntúa `0.55 · longitud_saturada +
  0.45 · cobertura_de_palabras_del_prompt`, satura la longitud a 240 caracteres para que repetir
  texto no suba la nota, y da `0` a una respuesta vacía sin más cuentas. `--evaluate-quality` lo
  enciende para todas las peticiones, sin necesidad de cambiar el agregador.
- **La Telomerase tiene disparador.** `--enable-telomerase` arranca un bucle que cada
  `--telomerase-interval-secs` (60 por omisión) pide a los pares de `--telomerase-peer <nodo>=
  <endpoint>` sus adaptadores y, si hay **dos o más nuevos**, los fusiona con
  `--telomerase-merge-node`. `/health` publica `telomerase_rounds` (rondas intentadas),
  `telomerase_revision` (versión del adaptador fusionado) y `telomerase_contributors` (cuántos
  aportaron en la última fusión): sin `revision`, un contador de rondas no distingue «funciona» de
  «lo intenta y falla».
  Los pares se declaran a mano y no se derivan del gossip porque el anuncio `has_telomerase` no
  lleva puerto; adivinarlo sería peor que pedirlo.
- **La prueba de que el nodo ya era híbrido.** `tests/hybrid.rs` fija que `serve` enlaza el
  `Worker` en `--listen` y el `Ingress` en `--ingress` **en el mismo proceso**, que el ingress local
  responde con `peer_queries_sent = 0` y `discovery_waits = 0`, y —control negativo— que sin
  `--ingress` no se anuncia puerto local. Documentado en `docs/architecture/v3-ingress-federation.md`
  §9.bis.

### Corregido

- **Dos pruebas de independencia de flujos medían la carga de la máquina, no el código.** Exigían
  menos de 700 ms absolutos, y abortaron un `pre-push` con **12,99 s** en una máquina que estaba
  compilando el workspace entero en paralelo. Ahora la referencia —los mismos flujos uno detrás de
  otro— se mide **en la misma pasada** y el veredicto es una fracción de ella (`< 75 %`): si se
  serializan cuestan lo mismo que la suma, si son independientes cuestan lo de uno, y esa relación
  sobrevive a la carga. Es la regla que este repositorio ya tenía escrita para los umbrales de
  latencia, aplicada a los de concurrencia.
- **`tag-guard.sh` acepta una etiqueta recolocada sobre un commit de `main`.** Antes exigía
  igualdad exacta con `origin/main`, así que corregir una etiqueta histórica mal puesta obligaba a
  saltarse el hook con `--no-verify` — peor que tener una comprobación correcta. La tercera
  condición es que el commit sea **ancestro** de `origin/main`: ese árbol ya se publicó y ya pasó
  estas puertas. La condición no reabre el fallo de la `v2.0.0`, donde la etiqueta apuntaba a
  commits **por delante** de `main`, porque un commit por delante no es ancestro de la punta. Dos
  pruebas nuevas: una recolocación legítima se acepta, y un commit construido con `commit-tree` que
  no está en la historia se sigue rechazando.
- **`v1.4.0` apuntaba a un commit fuera de `main`.** Señalaba `231f229`, una variante del mismo
  cambio que ya vive en `main` como `b775f8b`; la diferencia entre ambos era reflow de líneas y un
  `generatedAt` de auditoría. Recolocada sobre `d82d677` (`release: v1.4.0`, `version = "1.4.0"`,
  contenido en `main`), que es la convención del resto de etiquetas. Ahora las **29 etiquetas están
  dentro de `main`**.
- **El `pre-push` compilaba el workspace cuatro veces para dar un veredicto.** Los pasos 10 y 11
  lanzaban `cargo clippy` con argumentos distintos, y cargo mete los argumentos en la huella de
  caché: eran dos compilaciones completas, no una repetida. El segundo paso era **superconjunto**
  del primero —`[workspace.lints.clippy]` ya declara `all = deny` y `pedantic = warn`, y los diez
  `-A` del paso pedantic son exactamente los diez `allow` del manifiesto—, así que el paso 10 no
  añadía ni un lint y no podía fallar solo. Eliminado: la verificación pasa de **23 a 22 pasos** con
  el mismo veredicto. `verify.sh` estrena además un guardián que compara los pasos ejecutados con
  el total anunciado: un `[7/23]` cuando quedan 22 es una cifra inventada en la salida que lee el
  operador, y el `16b` que arrastraba el fichero nació justo de añadir un paso sin renumerar.
- **Un test del techo de reintentos giraba 4 294 967 295 veces.** `plazo_de_intento` multiplicaba
  en un bucle `for _ in 0..intento`, y el test del techo le pasaba `u32::MAX` para comprobar que
  no se pasa de `MAX_TIMEOUT`. El techo se toca en la quinta vuelta; las otras cuatro mil millones
  repetían un valor que ya no cambiaba. Medido antes: el test llevaba **más de 60 s** corriendo en
  cada `pre-push`. Ahora sale del bucle al tocar el techo: **0,00 s**, misma semántica y los mismos
  12 tests de `udp` en verde.

### Sin hacer, y por qué

- **La Telomerase no anuncia un `model_id` nuevo.** El ticket pedía emitir un anuncio de Gossip con
  un `model_id` fusionado (`ncm-merged`) y enrutar hacia él. No se hace, por dos razones que están
  en el código: `merge_messages` exige que todos los adaptadores compartan `base_model`, así que lo
  que produce es un adaptador **sobre el mismo modelo**, no un modelo nuevo; y el backend
  (`OpenAiCompatible`/`llama.cpp`) sirve un nombre de modelo fijo, así que un par que enrutara a
  `ncm-merged` recibiría un 404 — exactamente el fallo que la `v2.3.0` corrigió. Anunciar un nombre
  que nadie puede servir habría sido anunciar una avería.
- **No hay `--hybrid-mode`.** El ticket pedía añadirlo «porque `serve` hace una cosa u otra». No
  hace una cosa u otra: enlaza las dos desde antes de la `v1.0.0`. El flag no habría encendido
  nada; lo que faltaba era la prueba, y está en `tests/hybrid.rs`.
- **Un empate en `quality` no se fusiona.** Se resuelve por índice y se declara con
  `skill_moe_tie: true`. Pegar dos respuestas de modelos distintos produce algo que ninguno de los
  dos habría dicho; una elección declarada es honesta, una fusión inventada no.

## [2.3.0] - 2026-10-28

Menor porque cambia **el cable**: el transporte escribe su propia longitud y una trama de la `v2.2.0`
no se puede leer con este binario. Nada más cambia de forma incompatible (`--skill-aggregate` vale
`first` por omisión, igual que antes).

### Añadido

- **El transporte escribe su propia longitud.** `FRAME_LEN_BYTES = 4`: TCP y QUIC anteponen un
  `u32` big-endian con el tamaño de la trama, en vez de reutilizar el prefijo del formato JSON. El
  códec deja de estar acoplado al framing, así que `--frame-codec compact` funciona con `tcp`,
  `quic` y `udp`. Coste: 4 B por trama. ADR 0018.
- **Verificación del par antes de reenviar.** `GET /health` al ingress del par; si no contesta, se
  descarta, se cuenta en `peers_rejected` (nuevo en `/health`) y se busca otra réplica. Si no queda
  ninguna, `502` con el motivo en vez de un `404` que culparía al modelo. **Sólo con un destino
  único**: con fan-out o `--skill-top-k` mayor que 1 la carrera ya tolera un par muerto y el sondeo
  sólo añadiría un RTT (medido: 1,03 s frente a ~250 ms). ADR 0019.
- **`--skill-aggregate <first|longest>`.** Con varios especialistas, `first` (omisión) se queda con
  el primero que acierta; `longest` espera a todos y elige el `text` más largo, declarando
  `skill_moe_agreement` (`unanime`/`divergente`) y `skill_moe_discarded`. **No hay fusión**: son
  textos de modelos distintos y concatenarlos produciría algo que ninguno habría dicho.
- **`docs/adr/0018-transport-frame-length.md`** y **`docs/adr/0019-peer-verification-and-aggregation.md`**.

### Corregido

- **El ingress exigía `Content-Length` también en los `GET`, y al no encontrarlo cerraba sin
  responder.** Un `GET` no tiene cuerpo y omitir la cabecera es HTTP válido (RFC 9110 §8.6), que es
  lo que manda el cliente del crate: el resultado era una conexión cortada, indistinguible de un
  nodo caído. Lo destapó la verificación de pares, donde un par **vivo** parecía muerto. Ahora la
  cabecera sólo se exige en `POST`, `PUT` y `PATCH`.
- **Una petición mal formada recibe un `400` con el motivo**, no un cierre mudo.
- **Los instrumentos de prueba hablan el cable real.** Tres ecos (`worker.rs`, `transport.rs`,
  `network_emulation.rs`) leían con `Frame::read_from` sobre el socket crudo, que ya no es lo que
  viaja: **no fallaban, se colgaban**. Ahora usan `TcpStreamChannel` y `decode_auto`, como el worker
  de producción. `Frame::write_to`/`read_from` pasan a ser el formato **del cable** y
  `encode`/`decode` el **en memoria**.
- **El test de rendimiento del `matmul` era inestable.** Medía 1,05 MFLOP —una sola muestra— en un
  binario **sin optimizar** con los otros 82 tests del mismo binario corriendo en paralelo, y exigía
  superar 0,05 GFLOPS. Se vio abortar el `pre-push` con **0,044 GFLOPS** (23,7 ms para 1,05 MFLOP)
  mientras las mismas tres vueltas en solitario daban verde: el número era de la medición, no de la
  máquina. Ahora toma cinco muestras, exige que **la mejor** supere el umbral y las lista todas si
  falla. Un fallo real no deja ninguna buena que rescatar.

## [2.2.0] - 2026-10-30

Menor porque el ingress gana una forma de encontrar expertos que antes no tenía, la skill deja de
enrutar a un solo nodo y aparece un segundo formato de trama. Nada de lo anterior cambia de forma
incompatible: el códec por omisión sigue siendo JSON y `--skill-top-k` vale 1.

### Añadido

- **Descubrimiento activo: `peer_query` a demanda.** `GossipMessageKind::PeerQuery` (campo `kind` de
  `GossipMessage`, `serde(default)` para que un anuncio antiguo siga siendo un anuncio) lleva
  `wanted_skills: Vec<String>` y `wanted_model: Option<String>`, y **el payload de la consulta es el
  anuncio del que pregunta**, así que una sola trama sirve en las dos direcciones. El ingress lo
  emite cuando una petición no encuentra experto, espera `--discovery-wait-ms` (200 ms por omisión)
  y enruta si la respuesta llega; si no, devuelve `404` diciendo que se preguntó a la red. Tres
  contadores nuevos en `/health`: `peer_queries_sent`, `peer_queries_answered`,
  `peer_queries_relayed`. Documentado en `docs/architecture/v3-ingress-federation.md` §7.
- **`GossipPayload::covers(&skills, model_id)`**: quién puede contestar a una consulta. El modelo
  pedido tiene que estar anunciado; sin skills en la consulta, vale cualquier nodo.
- **Anti-amplificación de la consulta**, con tres topes medidos y comprobados: fanout 3
  (`--peer-query-fanout`, 0 lo apaga), `MAX_GOSSIP_HOPS` para el reenvío y presupuesto mínimo de
  2 ms para no lanzar una petición que ya no se puede esperar.
- **Skill-MoE: `route()` devuelve `k` selecciones y el ingress lanza a las `k` a la vez.**
  `--skill-top-k <N>` (1 por omisión, 8 como máximo) recluta **modelos distintos** —dos nodos con el
  mismo modelo no aportan nada a una carrera— y la respuesta publica `skill_moe: N` y
  `skill_moe_models`. Adjudicación: gana la primera respuesta **no 5xx**; las perdedoras se cancelan
  en local y por `POST /v1/cancel` en remoto. Con `--skill-top-k 1` no aparece ninguna de las dos
  claves: el camino es el de siempre.
- **El especialista declarado gana al generalista**, con independencia de la latencia.
  `ExpertSelection::declares_skill` separa «quién *puede* servir» de «quién *debe* ir primero»;
  antes el desempate era el identificador alfabético y por eso `general@ncm-general` le ganaba a
  `matematicas@ncm-math`.
- **Códec de trama compacto para enlaces restringidos.** `Frame::encode_compact` /
  `decode_compact` con cabecera fija de 16 B y bloque TLV. `--frame-codec json|compact` en el
  cliente de workers y en el **pool de reenvío del nodo** (`PeerPool`), y el worker contesta en el
  códec de la petición. Medido: una cabecera `forward` pasa de **123 B a 54 B** (−56 %), un
  `health` desnudo ocupa **16 B**, y un `forward` con 100 B de payload pasa de **185 B a 129 B**
  (−30 %), que cabe en los 246 útiles de LoRa (`docs/benchmarks/codec-size.md`, ADR 0017).
- **`--frame-codec compact` exige `--transport udp`, y el arranque lo comprueba.** El framing de TCP
  lee los 8 B del prefijo del formato JSON y usa los cuatro primeros como longitud; con una trama
  compacta eso son ≈ 50 MB por debajo del máximo de payload, así que **no da error: se cuelga**.
  Rechazarlo al arrancar es la única respuesta honesta hasta que el framing sea independiente del
  formato. Medido sobre UDP: **96/100** con 20 % de descarte real.
- **`Frame::decode_auto` / `detect_codec`**: se lee cualquiera de los dos formatos. Distingue por
  tres condiciones a la vez —código de operación válido, `COMPACT_VERSION` en el byte 1 y CRC32
  correcto—, así que un JSON no puede confundirse con una trama compacta.
- **ADR 0016** (routing por especialidad, con las dos hipótesis rechazadas y sus tests) y **ADR
  0017** (códec compacto).

### Corregido

- **Un test de `PeerPool` se caía con la suite completa en paralelo.**
  `send_to_closed_port_fails_with_peer_error` reservaba un puerto, lo cerraba y conectaba; entre
  el cierre y el `connect` el núcleo podía dar ese puerto a otro test que también pedía
  `127.0.0.1:0`, la conexión se aceptaba y el `expect_err` fallaba. Ahora se reintenta con otro
  puerto en vez de aflojar la comprobación.
- **El umbral del test de pérdida UDP estaba en el borde de lo medido.** 95 de 100 con un umbral de
  95 pasaba o no según la carga de la máquina. Bajado a 90 con el motivo escrito al lado: un umbral
  en el borde convierte un test de diseño en un test de carga del equipo.

### Notas

- **La skill sigue siendo una tabla de palabras.** Se intentó inferirla de `model_id` y se intentó
  descartar la clasificación fuera del vocabulario del operador: las dos veces el cambio sólo
  aflojaba una comprobación o rompía el descubrimiento. Las dos están revertidas y documentadas en
  el ADR 0016, que es donde se puede leer por qué.
- **El códec compacto no transporta `d_model`.** Se declara y se comprueba en un test que pone ese
  campo a `None` en la comparación, en lugar de fingir una ida y vuelta total.

## [2.1.0] - 2026-10-29

Menor porque el transporte UDP gana una garantía que antes no tenía y aparecen dos ficheros de
verificación nuevos. Nada de lo anterior cambia de forma incompatible.

### Añadido

- **Retroceso exponencial en el `ACK` del transporte UDP.** `INITIAL_TIMEOUT = 100 ms`,
  `TIMEOUT_MULTIPLIER = 2`, `MAX_TIMEOUT = 2 s`. El primer intento cuesta 100 ms en vez de 200, y
  la paciencia se concentra en las rondas finales (100 → 200 → 400 → 800 → 1600 → 2000 ms). La
  función que lo calcula, `plazo_de_intento`, es pura y tiene seis pruebas unitarias: el defecto no
  se veía en un test de integración porque con pérdida baja casi todo llega a la primera.
- **El presupuesto de `esperar_ack` está acotado por `RECV_TIMEOUT`**, aunque `reintentos` y
  `timeout` permitan más. Aguantar más que el par no sirve —el par ya dio la trama por perdida— y
  deja datagramas viejos circulando que el intercambio siguiente podría recibir como suyos.
- **`scripts/tag-guard.sh`** y su uso desde el hook `pre-push`: rechaza publicar una etiqueta
  `vX.Y.Z` que no apunte a `origin/main` o al `main` que va en ese mismo push. Nueve pruebas en
  `tests/python/test_tag_guard.py`, incluidas las dos que un guardián ingenuo rompería (publicar
  `main` y la etiqueta juntos; etiquetas de hito interno como `v1.9.0-final`).
- **`docs/benchmarks/udp-loss.md`**: la serie completa de mediciones de UDP con pérdida real,
  incluidas las dos configuraciones que **empeoraron** la cifra y por qué.
- **`docs/architecture/v3-ingress-federation.md` §6**: el tapping dinámico por especialidad, con
  sus cinco tests y la distinción entre **esperar** un anuncio y **solicitarlo**.

### Corregido

- **El receptor de UDP se quedaba sordo mientras esperaba un `ACK`.** Todo lo que no fuera ese
  `ACK` se descartaba sin confirmar, y como lo que llega en parada y espera es la repetición de un
  mensaje **ya entregado**, el par seguía reintentando algo que ya estaba en la aplicación. La
  sordera duraba lo mismo que la paciencia del receptor. Ahora la repetición se confirma y se
  descarta (no se guarda: entregarla dos veces sería peor). Medido con 20 % de descarte y 1 KiB:
  **97 de 100** peticiones resueltas, p50 109,7 ms, p95 713,1 ms. Sin esta corrección el retroceso
  exponencial **hundía** la cifra a 17–25 de 40, porque alargar la paciencia alargaba también la
  sordera.
- **`docs/architecture/branching.md` afirmaba que `check_metrics.py` se saltaba su regla en silencio.**
   es falso: `rules_for()` la incluía y `check_files()` falla en duro
   cuando falta. El error importaba porque hacía parecer que la separación costaba dos comprobaciones
   desactivadas y una degradada, cuando cuesta **tres** desactivadas. Corregido con la evidencia del
   código.
- **El guardián de etiquetas leía los campos de git al revés.** `git pre-push` escribe
  `<ref local> <sha local> <ref remoto> <sha remoto>` — el nombre del ref **primero**. La primera
  versión suponía `<sha> <sha> <ref> <sha>` y comparaba el nombre del ref contra el sha publicado;
  rechazó su propia etiqueta correcta con un mensaje que decía «apunta a `refs/ta`». Sus nueve
  pruebas pasaban porque construían las líneas con la misma suposición equivocada: dos copias del
  mismo error se dan la razón. Ahora el orden está fijado por una prueba que usa la línea literal
  capturada de un `git push` real, y `commit_de()` desreferencia el sha con `^{commit}` porque el de
  una etiqueta anotada es el del objeto etiqueta, no el del commit.

### Sin cambios, y es deliberado

- **No se creó ninguna rama nueva ni se ejecutó `git subtree split`.** El ticket lo pedía para
   evitar que el proceso externo deje la etiqueta fuera de `main`, pero el commit de release de la
   `v2.0.0` (`d9b40db`) tocó **11 ficheros y ninguno era del trabajo ajeno**: ese trabajo no pudo
   mover la etiqueta, y mover ese trabajo de rama tampoco lo habría evitado. El aislamiento se consigue donde
   se rompía, en la creación de la etiqueta, y ahora el hook no se puede olvidar. Razonado en
   `docs/architecture/branching.md` §5 y §7.
- **El tapping dinámico ya funcionaba desde la `v2.0.0`**: `build_registry()` reconstruye el
  `ExpertRegistry` en cada petición y `--discovery-wait-ms` reintenta el enrutado. Lo que faltaba
  era el documento y el control negativo; ambos existen ya.

## [2.0.0] - 2026-10-28

Salto de mayor porque hay una variante nueva en el enum de transportes y un flag nuevo en la CLI:
lo que compila y habla `--transport tcp` sigue funcionando byte a byte, pero un `match` exhaustivo
sobre `TransportBackend` deja de compilar y eso es, por definición, un cambio incompatible.

### Anadido

- **Transporte `udp`** (`--transport udp`, `--udp-mtu`, `--udp-ack-ms`). Cabecera fija de **9
  bytes**, fragmentación por MTU y parada y espera con reenvío del mensaje completo. Tres MTU:
  `red` (1200), `lora` (255) y cualquier valor propio.
  **No sustituye a QUIC**: QUIC ya va sobre UDP y ya retransmite por flujo. Cubre el caso en que el
  MTU manda —255 bytes por trama en LoRa, con el ciclo de trabajo regulado al 1 %— donde un
  *handshake* de TLS 1.3 cuesta más que el dato. **No cifra ni autentica**, el arranque lo avisa con
  un `warn`, y por eso no es el transporte por omisión.
- **`NetemUdpProxy`** en `mesh-net-emulator`: descarta datagramas de verdad. Es la primera pieza del
  crate que emula pérdida **de red** y no un modelo de ella, porque sobre UDP no hay una capa
  inferior que retransmita por debajo.
- **Espera de descubrimiento en el ingress** (`--discovery-wait-ms`, 200 por omisión). Sólo en el
  camino del fallo: si el router no encuentra a nadie, el nodo espera a que el gossip traiga al
  experto que falta y vuelve a preguntar cada 10 ms. Publica `discovery_waits` y `discovery_rescued`
  en `/health`.
- **El `404` del ingress distingue causas**: «nadie declara la skill X» frente a «nadie sirve el
  modelo Y», con la lista de especialidades declaradas y si se esperó sin éxito. Antes decía
  «ningún experto sirve el modelo ""» cuando el modelo iba vacío por el camino de skill.

### Corregido

- **`STATUS.md` no tenía verificador y llevaba cinco releases mintiendo.** Declaraba la `1.3.0` con
  684 tests mientras el proyecto iba por la `1.9.0`. `check_metrics.py` ahora compara siete de sus
  filas contra `metrics.json` y falla si derivan. La comprobación se separó en una función pura
  (`status_discrepancias`) para poder probarla con textos inventados: una puerta que sólo se ejecuta
  contra el repositorio entero no se puede probar a la inversa.
- **`NEXT_VERSION` ya no es un literal.** Estaba en el script y se comparaba contra el roadmap, y las
  dos copias coincidían en el valor equivocado: dos fuentes que se copian no son una verificación.
  Ahora se deriva de `Cargo.toml` subiendo el componente menor, en `count-tests.sh` **y** en
  `check_metrics.py`, así que discrepar es imposible sin que falle.
- **Ventanas de identificadores solapadas en UDP.** Cada flujo contaba desde 1 y, detrás de un NAT o
  un proxy, todos los flujos de un cliente llegan con el mismo par: el mensaje 1 del segundo flujo
  se tomaba por repetición del primero y se descartaba, y la petición no llegaba nunca. Cada flujo
  reserva ahora 65 536 identificadores.
- **El lado servidor de UDP leía del socket compartido**, que no está conectado: `recv()` falla con
  `WSAENOTCONN` en Windows. Ahora sólo lee el listener y reparte por canal por par.

### Medido

- **UDP bajo pérdida real** (`docs/benchmarks/udp-transport.md`): 40 peticiones sin pérdida →
  **40/40**; con **22,1 %** de datagramas descartados → **37/40 y cero cuelgues**. Los tres fallos se
  publican: el `ACK` garantiza la llegada del mensaje del emisor, no la de la respuesta, así que el
  transporte garantiza *liveness*, no entrega. La entrega bajo pérdida alta es de una capa superior
  que reintente el intercambio.
- **Reensamblado con MTU de LoRa**: trama de 4 000 bytes en ≥ 5 trozos, reconstruida correcta.

### Notas

- La premisa del ticket sobre UDP era parcialmente falsa: QUIC ya corre sobre UDP y ya resuelve la
  pérdida. El hueco real es el tamaño, y es el único que este transporte cubre.
- La premisa del ticket sobre el descubrimiento también: el registro de expertos ya se reconstruía en
  cada petición desde `v1.9.0`. Lo que faltaba era **tiempo**, no actualización.
- Lo que NO se implementó, y por qué: una **solicitud** de descubrimiento («¿quién tiene la skill
  X?») exige un tipo de mensaje nuevo, respuesta correlacionada y defensa contra amplificación —un
  `POST` anónimo que provoca N `POST` es un multiplicador de tráfico—. Está anotado como deuda en
  `STATUS.md`, no implementado a medias.

## [1.9.0] - 2026-10-28

La version que cumple las dos condiciones de reapertura que los ADR dejaron abiertas, y que al
intentar cumplirlas encontro que una de las cosas que se daban por hechas no lo estaba.

### Anadido

- **`mesh-net-emulator`**: emulador de enlace en Rust (retardo y perdida sobre sockets reales) para
  medir sin Docker ni privilegios. Dos modos, nombrados por lo que hacen de verdad:
  `Perdida::Retardo` (la perdida tal como la ve la aplicacion sobre TCP: un tramo se retiene un
  RTT y se entrega intacto) y `Perdida::Descarte` (tira bytes; modela corrupcion, **no** perdida de
  red). Incluye el binario `netem-proxy` para ponerlo delante de un nodo real.
  El crate documenta en su cabecera que **no** satisface el ADR 0009: un proceso de usuario esta por
  encima de TCP y no puede descartar bajo el.
- **Tapping de IAs en el ingress**: con `--skill modelo=especialidad`, una peticion que **no**
  nombra modelo y cuyo prompt se clasifica se reparte entre los backends que declaran cada
  especialidad. Dos IAs distintas detras de un solo ingress, elegidas por capacidad y no por
  nombre. Medido en `tests/ingress.rs` con dos pares (`code` y `math`) y el modelo local declarando
  `chat`.
- **`QuicConnector::handshakes()`**: contador de handshakes completados. Es el instrumento que
  distingue «multiplexar» de «reutilizar el mapa».

### Corregido

- **El `QuicConnector` abria una conexion por tarea al arrancar en frio.** `connection()` soltaba
  el candado antes del handshake, asi que N peticiones simultaneas encontraban el mapa vacio y cada
  una pagaba su propio TLS 1.3: N handshakes creyendo pagar uno. El candado se mantiene ahora
  durante el handshake. El primer acceso concurrente a un par se serializa; se paga una vez por par
  y proceso.
- **El instrumento que lo habria delatado tambien mentia.** `open_connections()` contaba entradas
  del mapa, y la segunda conexion sobrescribia la entrada de la primera: la vieja seguia viva con
  sus flujos pero ya no aparecia. El test habria pasado con 50 conexiones abiertas.
- **La skill no podia elegir backend.** El router exige coincidencia exacta de `model_id` y la
  consulta llevaba siempre el modelo local, asi que la skill solo restaba candidatos: un prompt de
  codigo sin modelo acababa en el modelo local o en un 404. Ahora, cuando el cliente no nombra
  modelo y el operador declaro skills, la consulta viaja con `model_id` vacio (comodin que el
  router ya soportaba) y la skill pasa de filtro a selector. Sin skills declaradas el
  comportamiento es identico al anterior.
- **El modelo reenviado es el del experto elegido**, no el pedido. En el camino comodin no
  coinciden, y mandar el modelo local a un experto que sirve otro seria un 404 en el par.

### Medido

- **Multiplexacion sobre una conexion** (`docs/benchmarks/quic-stress.md`, experimentos D y E), 50
  peticiones concurrentes con servidor uniforme: 1 conexion + 50 flujos **34,9 ms y 1 handshake**
  frente a 50 conexiones + 1 flujo **493,4 ms y 50 handshakes**. **14,1x**, la primera medicion del
  repositorio en la que QUIC gana algo. No cambia la decision del ADR 0015: contra TCP con una
  conexion por peticion siguen empatados en loopback (6,6 ms frente a 9,9 ms).
- **Robustez bajo perdida** (`docs/benchmarks/netem.md`): 100 peticiones a traves del emulador con
  5 % de perdida y 5 ms, **100/100 respondidas**, p50 30,2 ms y p95 35,3 ms frente a 0,11 ms y
  0,28 ms sin emulador. Con el 30 % el p95 se separa del p50 un 43 %: la perdida aparece en la cola
  y no como bytes perdidos.
- **Granularidad del temporizador en Windows**: `sleep` no baja de ~15,6 ms, asi que un retardo
  declarado de 5 ms cuesta ~15 ms por sentido. Documentado, porque si no las cifras parecen
  erroneas.

### Notas

- El ADR 0015 queda con su condicion 1 cumplida y medida. La condicion 2 (perdida real por debajo
  de TCP) sigue abierta, y ahora se sabe exactamente por que: falta `tc qdisc netem`, no la maquina.

## [1.8.0] - 2026-10-28

El `PeerPool` pasa al conector de flujos, y con ello se cierra la última pieza que seguía nombrando
`TcpStream`. La prueba de estrés que iba a vender QUIC **lo desmiente**, y se publica igual.

### Añadido

- **`PeerPool` sobre `TransportConnector`.** `PeerPool::with_connector` inyecta cómo se abren los
  flujos; `PeerPool::new` sigue abriendo TCP, así que el comportamiento por omisión no cambia. El
  pool guarda `Box<dyn TransportStream>`, no sockets.
- **`WorkerConfig.connector`**, el otro extremo de `listener`. `--transport quic` inyecta ahora
  listener **y** conector del mismo backend, de modo que un nodo no recibe por un transporte y
  reenvía por otro. Nuevo `--quic-server-name` para el nombre validado contra el certificado del par.
- **`WorkerClient` sobre `TransportStream`** con `with_connector`. Era el último punto del camino de
  datos que seguía nombrando `TcpStream` directamente.
- **`tests/quic_stress.rs`**: 50 peticiones concurrentes con la primera retardada 500 ms, en tres
  configuraciones. Es la medición que faltaba.
- **`docs/benchmarks/quic-stress.md`** con los resultados y su lectura.
- **Puerta «git · sin stashes ni cambios invisibles»** en `verify.sh`: avisa de stashes pendientes y
  ficheros sin seguimiento. No aborta —un stash puede ser legítimo mientras se trabaja—, pero impide
  confundir «árbol limpio» con «no hay trabajo escondido».

### Medido: la prueba que iba a favor de QUIC va en contra

50 peticiones al mismo servidor, la primera retardada 500 ms. La métrica es **cuántas rápidas llegan
antes de que la lenta termine**, que es lo que distingue «paralelo» de «en fila».

| Configuración | Rápidas antes de la lenta | Última rápida |
| --- | --- | --- |
| TCP, **1** conexión, 50 peticiones | **0 / 49** | 512,9 ms |
| QUIC, 1 conexión, **50 flujos** | **49 / 49** | 92,0–269,8 ms |
| TCP, **50** conexiones (lo que hace el pool) | **49 / 49** | **4,5 ms** |

**El *head-of-line blocking* es real** (primera fila) **y QUIC lo resuelve** (segunda). Pero
**HECATE nunca lo sufrió**: con una conexión por petición no hay cola que bloquear (tercera fila).
Y en la comparación que sí aplica —QUIC contra el `PeerPool` real— **TCP adelanta a QUIC entre 20 y
60 veces**.

El criterio de aceptación del trabajo era «si TCP bloquea las otras 49 y QUIC las responde
inmediatamente, QUIC gana». La primera mitad de esa condición es falsa para este repositorio, así
que no se declara vencedor a nadie: se documenta que la ventaja de QUIC no aplica al camino de datos
que hay.

### Cambiado

- **`PeerPool::backend()`** dice con qué transporte abre. `PeerPool` y `WorkerClient` tienen `Debug`
  manual: `Box<dyn TransportStream>` no lo implementa y no debe — el estado interno de un flujo
  cifrado en un log es una fuga, no un diagnóstico.
- **`From<TransportError> for WorkerError`**: conserva el motivo del fallo de transporte en lugar de
  colapsarlo en un `Io` genérico, que es lo que perdía la distinción entre «el par colgó» y «el par
  habló mal».

### Limpieza del repositorio

- **Dos `git stash` eliminados**, ambos obsoletos y respaldados antes como parches:
  `stash@{1}` (2026-10-21) ya estaba aplicado —movió `tests/` a `tests/python/`— y `stash@{0}`
  (2026-10-28, del proceso externo) estaba superado: referenciaba `app.e149730d2f16.js` y
  `styles.38e62c640c46.css`, que `index.html` ya no usa. Aplicarlo habría resucitado dos assets
  muertos y revertido la portada a una versión anterior.

### Sin hacer, y por qué

- **QUIC por omisión.** Los números de arriba lo desaconsejan en loopback. La condición sigue siendo
  la misma que dejaron los ADR 0009, 0013 y 0014: medir con `netem` en dos contenedores, a
  concurrencia superior a `IDLE_PER_PEER` y con un RTT real entre máquinas.
- **Confiar en una CA en el conector QUIC.** El conector confía en el mismo certificado que sirve el
  nodo, que basta para laboratorio y para hablar consigo mismo, pero **no** autentica a los pares de
  un clúster real. Falta una PKI, y está declarado en el código, no escondido.

## [1.7.0] - 2026-10-28

El trait de transporte pasa a flujos y **QUIC entra de verdad**: motor, flag y prueba de extremo a
extremo. Y entra con los números en contra, que es la única forma honesta de meterlo.

### Añadido

- **`TransportStream`, `TransportListener` y `TransportConnector`** (`mesh-worker-net::transport`).
  `&mut self` por flujo: la independencia se expresa **en el tipo**, no en un candado. Con el trait
  anterior (`send(&self)`/`recv(&self)`, exclusión mutua dentro del motor) dos tareas escribiendo por
  el mismo motor se serializaban sin que nada lo dijera.
- **`TcpStreamChannel`, `TcpStreamListener`, `TcpStreamConnector` y `TransportPair`.** Cable byte a
  byte idéntico al anterior: un cliente viejo habla con un servidor nuevo.
- **Motor QUIC con `quinn` 0.11** (`mesh-worker-net::quic`): `QuicStream`, `QuicListener`,
  `QuicConnector`, una **conexión por par** y un flujo bidireccional por petición. ALPN `hecate/1`.
- **`--transport quic`, `--quic-cert` y `--quic-key`.** QUIC exige TLS 1.3 y no tiene modo sin
  cifrar: sin certificado el nodo **no arranca** y el error nombra la bandera que falta. No se genera
  uno al vuelo a propósito — un nodo autofirmado no puede ser autenticado por nadie.
- **Nodo servido por QUIC, probado de extremo a extremo**
  (`crates/core/hecate-node/tests/quic_transport.rs`): arranca el binario con certificados en disco,
  le habla por QUIC y comprueba `Health`. El flag no es una rama muerta.

### Cambiado

- **El worker ya no nombra `TcpStream` ni `TcpListener`.** `WorkerConfig.listener` inyecta un
  `TransportListener`; sin inyectar nada abre TCP, con el mismo comportamiento que antes.
- **`WorkerConfig.transport` desaparece**, sustituido por `listener`. Migrados el orquestador y los
  tests de integración.
- **`TransportBackend::Quic` existe.** Su comentario decía que una variante que siempre devolviera
  error sería «un stub disfrazado»; ahora tiene motor, que era la condición que ese mismo comentario
  ponía.

### Medido, y en contra

| Medición | Resultado |
| --- | --- |
| 8 idas y vueltas · QUIC (1 conexión, 8 flujos) | 8,74 ms |
| 8 idas y vueltas · TCP (8 conexiones, como el `PeerPool`) | **2,07 ms** |
| Cociente | **QUIC 4,23× más lento en loopback** |
| Dos flujos de 400 ms sobre una conexión | 412 ms en total (independientes; serializados serían ~800) |
| Coste de la dependencia | **+24 cajas** (203 → 227), no las 66 que estimé en el ADR 0014 |

**El `PeerPool` ya abre una conexión TCP por petición** (`checkout` → `exchange` → `checkin`, hasta
`IDLE_PER_PEER = 32` en caché), así que el bloqueo de cabeza de cola no ocurre hoy en el camino de
datos. La ventaja de QUIC —no repetir el *handshake*— sólo paga por encima de 32 conexiones
concurrentes contra el mismo par. **Por eso QUIC no es el valor por omisión** y este CHANGELOG no
anuncia ninguna mejora.

### Sin hacer, y por qué

- **Medir con `netem`.** El instrumento está en `docker/apply-netem.sh`; en esta máquina no hay
  Docker. Sigue siendo la condición para hacer QUIC el transporte por omisión.
- **HTTP sobre QUIC en el ingress.** El ingress es HTTP/1.1 sobre TCP. Servirlo por QUIC sería
  HTTP/3, que este repositorio no implementa: lo que cambia con el flag es el **plano de datos**.
- **Migrar el `PeerPool` a `TransportConnector`.** El pool sigue sobre `TcpStream`; es la deuda que
  queda declarada en `STATUS.md` §4.2.

Un instrumento de medición honesto, un test de rezagados y **una negativa documentada con números**.
QUIC sigue sin entrar, pero el motivo cambia y ahora está medido.

### Añadido

- **Emulación de red ejecutable** (`tests/network_emulation.rs`): un relé en espacio de usuario que
  aplica retardo y pérdida sobre sockets TCP reales y mueve las tramas reales del protocolo, con
  generador determinista para que los tests no sean una lotería.
- **`el_umbral_del_adr_necesita_cientos_de_tramas`**: el 0,1 % de pérdida del ADR 0009, medido sobre
  1 000 000 de tramas, da **970 pérdidas**. Para observar una con 95 % de confianza hacen falta
  ≈ 2 995 tramas; una ronda de lectura replicada usa 2–3. **Un test de laboratorio de cinco
  peticiones no puede distinguir TCP de QUIC ni con pérdida real.**
- **`un_flujo_bloquea_y_cinco_no`**: la medición que sí vale. Misma pérdida (40 %), mismo protocolo,
  mismas 5 peticiones. Un flujo ordenado entrega **0/5** en 152,9 ms; cinco flujos independientes
  entregan **2/5** en 155,1 ms. Es el bloqueo de cabeza de cola, medido.
- **Tests de rezagados en el ingress**: tres pares a 10 ms, 20 ms y **2000 ms** con
  `--replicated-read-fanout 3`. La respuesta llega de un nodo rápido en **menos de 100 ms**; y si la
  réplica más rápida está caída, contesta la segunda en menos de 300 ms en lugar de esperar al lento.
- **`ParSimple`**, un par falso sin sonda de cierre para tests de latencia. `ParFalso` dedica 200 ms
  a comprobar si el cliente colgó —correcto para los tests de cancelación— y eso se comía la
  medición: el primer intento dio 214 ms con nodos de 10 y 20 ms. El andamio no puede ser el
  resultado.
- **[ADR 0013](docs/adr/0013-quic-emulated-measurement.md)**, que sustituye **parcialmente** al ADR
  0009.

### Corregido (o mejor dicho: cambiado el diagnóstico)

- **El obstáculo para QUIC no era medir, es la abstracción.** `TransportEngine` declara
  `send(&self, &[u8])` y `recv(&self) -> Vec<u8>`: **un flujo ordenado por motor**, que es la forma
  de TCP. La ventaja entera de QUIC es tener varios flujos independientes dentro de una conexión, y
  el trait no puede expresarlo. Un `QuicEngine` detrás de él heredaría el bloqueo medido arriba
  (0/5 en vez de 2/5) y añadiría el *handshake* de TLS 1.3 y ~30 cajas. Sería **estrictamente peor
  que `TcpEngine`**, y parecería progreso.
- **La emulación de usuario no es una medición de red.** El relé descarta el trozo después de que
  los núcleos lo confirmaron, así que nadie retransmite y la petición cuelga hasta el plazo.
  `netem` descarta por debajo de TCP: hay retransmisión y sólo cuesta un RTT. El test
  `una_perdida_de_aplicacion_no_se_reintenta` lo demuestra. Por eso el ADR 0013 **no** declara
  cumplida la condición del ADR 0009.

### Sin hacer, y por qué

- **QUIC.** Ver el párrafo de arriba y el ADR 0013. El requisito previo es un `TransportEngine`
  orientado a flujos —`open_stream() -> Box<dyn TransportStream>`—, y eso es un rediseño del trait
  **y** del worker, que hoy hace una petición y una respuesta por conexión.
- **Cumplir el ADR 0009 con `netem`.** El instrumento existe en el repositorio
  (`docker/apply-netem.sh`, `delay 5ms loss 0.1%` sobre TCP real), pero necesita Docker y en la
  máquina donde se escribió esto no está instalado. La condición de medición **sigue vigente**.
- **Atribuir el test de rezagados a `halda`.** El test mide la lectura replicada, que decide en
  tiempo de ejecución. `halda::split_stragglers` es un filtro de planificación sobre la latencia
  *declarada* y este camino no lo consulta: el ingress no reparte capas. Los dos mecanismos son
  complementarios y viven en capas distintas.

Autenticación por nodo en el gossip y la pieza de la NCM que faltaba. **QUIC no entra en esta
versión**, y no por olvido: el [ADR 0009](docs/adr/0009-transport-decision.md) cerró esa decisión
con una condición de reapertura comprobable —una medición de red real entre dos nodos con pérdida—
que sigue sin cumplirse porque este repositorio todavía no se ha medido en dos máquinas. Añadir la
pila antes sería pagar 30 cajas para un beneficio que no se puede medir.

### Añadido

- **Gossip firmado con ed25519** (`mesh_discovery::signing`). `GossipPayload` gana `public_key` y
  `signature`, y se firma una **codificación canónica propia** con prefijo de dominio
  (`hecate-gossip-v1`) y longitud por campo, no la salida de `serde_json`: un serializador puede
  reordenar o reformatear un campo entre versiones y la firma pasaría a significar otra cosa sin
  que nadie lo notara. La clave pública entra en los bytes firmados, porque si quedara fuera un
  atacante podría sustituirla y volver a firmar.
- **`GossipPins`: emparejamiento `node_id → clave` por confianza en el primer uso.** Una firma
  válida prueba **quién firmó**, no **a quién representa** — `node_id` es una cadena que el emisor
  elige. Sin este emparejamiento la firma aporta integridad pero no identidad, y un atacante
  firmaría con su clave un anuncio que dice ser otro nodo. Con él, un nodo que ya se presentó no
  puede cambiar de clave después.
- **`--require-signed-gossip`** y `POST /v1/gossip` devolviendo **401** con el motivo. Un anuncio
  que **trae** firma y no verifica se rechaza siempre, esté la bandera encendida o no: dar por
  autenticado lo que no lo está es peor que no pedir nada. La verificación es **por petición y
  atómica**: si una pieza de la tanda no verifica, no entra ninguna y las claves no se fijan.
- **Semilla de firma por entorno o por fichero** (`HECATE_GOSSIP_SEED`, `--gossip-seed-file`). La
  clave **no** se genera al azar en cada arranque: una clave efímera rompería el pin del primer
  contacto, que es justo lo que hace útil a `GossipPins`.
- **`CodeHeadConfig.nested_dropout`** y su uso en `NcmConditionedCodeHead::forward_teacher`. Con
  `p > 0` y el módulo en entrenamiento, el condicionamiento de un nivel se sustituye por un vector
  nulo **aprendido** (no ceros: cero es un embedding legítimo del código `0`) en una fracción de
  las muestras. Sin esto el modelo nunca ve un prefijo incompleto y truncar la cadena en
  inferencia es una entrada que no conoce.
- **`/health` publica** `gossip_require_signed` y `gossip_pinned_nodes`.

### Corregido

- **`--transport quic` decía «desconocido».** No es desconocido: es conocido y está decidido no
  implementarlo. Ahora falla nombrando el ADR 0009 y su condición de reapertura, en lugar de mandar
  a quien lo intenta a buscar un error de tecleo que no existe.
- **La puerta 18 de `verify.sh` fallaba por un reajuste de márgenes.** El rediseño de la portada
  partió en dos líneas la frase de los pasos de `verify.sh` y el patrón de `check_metrics.py` dejó
  de casar; el verificador lo interpretaba como cifra vieja. El patrón admite ahora el salto de
  línea y la comparación sigue siendo exacta.
- **La portada podía citar una versión distinta de la del proyecto.** Las reglas de
  `check_metrics.py` sólo miraban la banda de métricas y los contadores, así que el corte de la
  1.4.0 dejó tres menciones a `v1.3.0` en el héroe, el resumen y el pie con el verificador en
  verde.

### Sin hacer, y por qué

- **QUIC.** Ver el párrafo de arriba y el ADR 0009. La **política** de cuándo conviene QUIC sí está
  implementada y probada desde `v1.3.0`; lo que no hay es la pila.
- **Firma obligatoria por omisión.** Encenderla por defecto rompería toda flota anterior a esta
  versión sin dar tiempo a provisionar semillas. El interruptor está, la decisión de usarlo es del
  operador.
- **Cerrar el primer contacto.** TOFU detecta la suplantación a partir del primer anuncio, no
  antes: quien llegue primero al segmento se queda con el nombre. Cerrarlo pide una lista de
  claves permitidas o una CA, y eso es una PKI que este repositorio no tiene.
- **Entrenar el condicionamiento de la NCM.** La mecánica está completa —cadena entre niveles y
  *nested dropout*— pero los pesos siguen sin ajustar: faltan los pares `(activación, códigos por
  nivel)`. La clase se presenta como estructura, no como modelo.

Consolidación del plano de control, cancelación remota y cierre de dos deudas que llevaban
abiertas desde `v0.4.0`. Los avisos que se repiten porque son la parte incómoda: **el gossip ya
se emite, se reenvía y se recibe, pero por empuje a pares conocidos con tope de saltos** (no es
antientropía con reconciliación de vistas) y **BLE/LoRa siguen sin implementarse**. Todo lo demás
que aparece aquí está conectado y probado.

Esta entrada es la que el bloque anterior llamaba «sin publicar» y que se planificó como `1.6.0`:
se publica como `1.4.0` para que el historial no salte por encima de versiones que no existieron.

### Añadido

- **Cancelación remota de una petición en vuelo** (`hecate-node`): `PromptRequest` acepta un
  `request_id` opcional y el ingress publica `POST /v1/cancel`. El nodo que pierde una réplica
  registrada en un mapa de tareas en vuelo recibe la cancelación, aborta su tarea local, suelta el
  socket y libera la plaza del semáforo; el cliente que esperaba ve **499 Client Closed Request**.
  `/health` informa de `hedges_cancelled`, `remote_cancels_sent` e `in_flight`. Lo que **no** hace:
  el motor externo (`llama-server`) no expone cancelación, así que una petición que ya entró en él
  termina su cómputo, y la cancelación no se propaga al siguiente salto del pipeline.
- **`mesh-worker-net::TransportFactory`** y **`TcpTransportFactory`**: el worker ya no nombra
  `TcpStream` en su camino de entrada. Recibe su motor de una fábrica, que se inyecta desde
  `hecate-node serve --transport tcp`. `FrameStreamEngine` transporta **tramas completas** sin
  añadir prefijo propio, porque `TcpEngine` habla `[u32 len][payload]` y envolver una trama en él
  duplicaba la cabecera: el síntoma era un `early eof` en el cliente. El cable no cambia, así que
  `WorkerClient`, `probe` y los tests siguen hablando el mismo protocolo.
- **`NcmConditionedCodeHead`**: cabeza de códigos con predicción **encadenada**. El nivel `n`
  consume la concatenación de la activación y el embedding del código `n−1`, así que calcular el
  nivel 2 antes de terminar el 1 es imposible por construcción. `forward_teacher` es el camino de
  entrenamiento (sin `argmax` intermedio, con gradiente al embedding). **Los pesos de
  condicionamiento no están entrenados**: faltan los pares por nivel, y el docstring lo dice en
  lugar de dejar que una cifra inventada lo oculte.
- **`Frame::decode`**: decodifica una trama desde un búfer ya leído, sin volver a tocar el socket.
  `read_from` delega en él pero conserva sus guardas previas a reservar memoria, para que un par
  hostil que anuncia 4 GiB se rechace antes de pedir el `Vec`.

- **`mesh-router::expert_router`**: `NodeId`, `SkillTag`, `ExpertHandle`, `ExpertRegistry` y
  `LocalFirstExpertRouter`. Filtra por modelo y por skill, prefiere el experto local si no tarda
  más de `LOCAL_PREFERENCE_MS` (20 ms) que el remoto, y ordena de forma determinista.
  **Contrato de skill:** no declarar skill significa «de propósito general»; declarar una
  **restringe**.
- **`mesh-orchestrator::mode_controller`**: `NodeMode` (`Standalone` / `Cluster` / `Degraded`),
  `ModeController` y `ModeAdmission`, que implementa el trait `ForwardAdmission` del worker. La
  política vive en el plano de control y el worker obedece, igual que con `ServiceGate`.
- **`mesh-worker-net::ForwardAdmission`**: inversión de dependencia para que el worker consulte el
  modo del nodo sin crear un ciclo (`mesh_orchestrator` ya depende de `mesh-worker-net`).
- **`hecate-node ingress`**: servidor HTTP/1.1 sin dependencias nuevas (sin TLS, sin keep-alive,
  `Content-Length` obligatorio, 64 KiB de cuerpo, 32 conexiones). `POST /v1/completions` y
  `GET /health`. Reenvía al par cuando el router elige un experto remoto y corta el bucle con
  `hops` (508 al superar `MAX_FORWARD_HOPS`).
- **`ingress::classify_skill`**: heurística léxica que clasifica la consulta en `code`, `math` o
  `creative`. **No es inferencia de skill**: compara subcadenas. Flag `--skill modelo=skill` para
  declarar qué cubre cada modelo.
- **`mesh-discovery::gossip`**: difusión epidémica con `select_peers` y `propagate`. Medido: 994
  de 1 000 nodos y 13 362 envíos frente a 1 000 000 de un broadcast. **No tiene transporte**: no
  habla por la red todavía.
- **`mesh-scheduler::ensure_redundancy`**: valida que cada capa tenga `k` nodos distintos capaces
  de servirla (`DEFAULT_MIN_REPLICAS = 2`). El reparto no cambia; lo que faltaba era poder
  **rechazar** un plan sin réplica.
- **`HaldaOptions::max_latency_ms`** (*anti-straggler*): un nodo que supera el umbral queda fuera
  del pipeline y aparece en `HaldaPlan::stragglers`. Sin umbral, comportamiento idéntico al previo.
- **`TransportBackend::Ble` y `TransportBackend::LoRa`**: declarados, con `reference_rtt_us`
  (7 500 µs y 2 s). `open_strict` devuelve `Unsupported`; `select_backend` degrada a TCP con nota.
  **No hay implementación de BLE ni de LoRa.**
- **`dataplane/server.py`**: `build_parser()` y `settings_from_args()` extraídos del `main`, y el
  perfil de hardware **por fin se propaga** a `PlaneSettings`. `--local-model` sin `--telomerase`
  ahora falla al arrancar en vez de anunciar un perfil que el planificador ignoraría.
- **`ncm_tokenizer::decode_levels` y `level_error_curve`**: jerarquía coarse-to-fine **real** del
  tokenizador residual. Medido: error `0.08416 → 0.08134 → 0.08131`, no creciente.
- **`scripts/test-swarm.ps1`**: 11 comprobaciones con dos procesos reales; verifica que el nodo
  que recibe la petición no es el que la atiende.
- **`ncm_transformer::NcmLayerFragment::forward_levels`**: ejecución con profundidad incremental.
  Reparte los bloques en `levels` tramos contiguos (7 en 3 → 3-2-2, ninguno vacío) y devuelve la
  activación tras cada tramo. Con `levels == num_layers` el último tensor coincide **bit a bit**
  con `forward()`. Es cómputo real truncado, **no** predicción de códigos: eso sigue sin existir.
- **`gossip::GossipPayload`**: el anuncio deja de ser un `String` opaco y lleva `node_id`, `host`,
  `ingress_port`, `worker_port`, `models` y `skills`. Un anuncio sin identidad o sin puerto de
  ingress no se convierte en nodo del registro: se descarta con el motivo.
- **`ingress::absorb_gossip`** y **`POST /v1/gossip`**: la mitad receptora del gossip. Un anuncio
  entra en `NodeRegistry` con `source="gossip"` y sus skills quedan declaradas, de modo que el
  router lo ve en la petición siguiente sin reiniciar. **Apagado por defecto** (`--gossip-ingest`)
  porque muta el enrutado sin autenticación.
- **Lectura replicada en el ingress**: cuando el modelo lo sirven varios pares se pide a `k` a la
  vez (`--replicated-read-fanout`, por defecto 2) y se devuelve **la primera respuesta que acierta**,
  no la primera que contesta. Descartar los 5xx y seguir esperando evita devolver el error más
  rápido teniendo una réplica sana a punto de responder. La respuesta incluye `replicated_read: k`
  para que el coste de `k` veces el cómputo sea visible.
- **Emisión de gossip** (`--gossip-emit`): una tarea anuncia el nodo a los pares conocidos cada
  `--gossip-interval-ms` (5 s por defecto), con `select_peers` para elegir a cuántos. El anuncio se
  reconstruye en cada ronda, así que un cambio de modelos o de skills se propaga sin reiniciar.
  Un nodo nuevo aparece en el registro de sus vecinos **sin semilla manual**, que es lo que faltaba.
- **Reenvío de gossip** (`MAX_GOSSIP_HOPS = 3`, dedup por `message_id`): un anuncio recibido se
  reenvía a `fanout` vecinos distintos del origen. Es lo que convierte el empuje directo en
  difusión y lo que permite bajar el fan-out por defecto a **3** sin perder cobertura: sin
  reenvío, bajarlo habría recortado el descubrimiento en el mismo factor sin ganar nada. Test de
  cadena `A—B—C` donde A y C sólo conocen a B: el modelo de C llega a A, y se comprobó que ese
  test **falla** si se desactiva el reenvío.
- **Cancelación explícita del perdedor** en la lectura replicada: al ganar una réplica se sueltan
  los futuros perdedores con `cancel_losers`, se cuentan en `hedges_cancelled` (publicado en
  `/health`) y la nota de la respuesta lo declara. Soltar el futuro cierra su `TcpStream`, y el
  test lo verifica **desde el par**: el nodo lento recibe el `FIN` antes de contestar y lo cuenta.
  **Lo que no se cancela es el cómputo en el par**: la petición ya viajó y el experto remoto la
  ejecuta igual; para eso haría falta un identificador de petición y un endpoint de cancelación
  que el protocolo no tiene.
- **Autenticación del ingest** (`--gossip-token`): `POST /v1/gossip` exige
  `Authorization: Bearer <token>` y responde `401` si falta o no coincide. La comparación no corta
  al primer byte distinto y un token vacío **no** autentica nada: falla cerrado. Sin token
  configurado la ruta sigue abierta y el arranque lo avisa por `warn`, porque el silencio sería
  peor que el aviso.
- **`FrameProjection`**: puente de `frame_dim` a `d_model` entre el tokenizador y el fragmento.
  **No estaban conectados** —`forward` lanzaba `FragmentError` porque `16 != 24`— y este trabajo
  empieza por comprobar el desajuste con un test que lo fija. La matriz está **congelada**: es el
  equivalente a la de *embedding* de entrada de un transformer, que en un modelo real se entrena
  y aquí no hay corpus con supervisión para hacerlo.
- **`NcmCodeHead`**: cabeza lineal (`d_model → codebook_size · num_stages`) que predice los
  códigos del tokenizador y los decodifica nivel a nivel con `generate_coarse_to_fine`.
  Entrenada de verdad con entropía cruzada contra `encode_frames` en
  `scripts/train_ncm_head.py`. **Medido sobre el 20 % final del `README.md`, que no se usa para
  ajustar pesos:** pérdida `2.5596 → 1.4580`, precisión de validación **53,77 %** frente al
  **3,12 %** de azar (×17,2), sin sobreajuste apreciable (entreno 55,16 %). Por nivel: 0,72 /
  0,56 / 0,34, que es la firma esperada de una jerarquía de residuos: el primer nivel explica la
  mayor parte y cada uno siguiente corrige menos.
- **`--replicated-read-fanout`**, **`--gossip-interval-ms`**, **`--gossip-host`** y
  **`--gossip-fanout`**: el resto de parámetros de las piezas nuevas, con valores por defecto que
  no cambian el comportamiento de una instalación anterior.

### Corregido

- **`ingress` declaraba `backend.kind()` como skill.** `llama_cpp` es un motor, no una capacidad
  de la consulta. Con esa etiqueta, cualquier consulta clasificada dejaba al experto local fuera
  y todo se enrutaba al par.
- **`--ingress-seed` inventaba el modelo del par** con el del nodo local, y el reenvío devolvía
  404. Ahora la sintaxis es `id=url[,modelo]`: sin modelo, el par se registra pero no recibe
  reenvíos.

### Sin hacer, y por qué

- **BLE y LoRa implementados.** Falta la pila, el adaptador y una medición. Los dos siguen
  devolviendo `Unsupported` y degradando a TCP con nota.
- **`TransportEngine` cableado al worker.** Hecho en esta versión para el camino de entrada. La
  **salida** sigue usando `PeerPool` sobre `TcpStream`: mismo cable, pero el pool no pasa por la
  abstracción todavía.
- **`forward_levels` como generación por niveles del paper.** Es profundidad incremental: corta el
  cómputo, no predice códigos. La versión que se planteó antes de hacerlo (una `nn.Linear` por
  nivel construida al vuelo) se midió y se descartó: dos cabezas con semillas distintas coincidían
  en **0 de 5** posiciones sobre las mismas activaciones, es decir era una proyección aleatoria. El
  test que sólo comprobaba formas la habría aprobado, que es exactamente un test que miente.
- **Anti-entropy de gossip.** Hay reenvío a `fanout` vecinos con tope de saltos y dedup, que es
  difusión de verdad dentro de un vecindario. Lo que falta es la parte de reconciliación:
  comparar vistas, detectar particiones y reparar tras caída. El grafo de destinatarios sigue
  siendo el registro local, no la topología completa, así que en una flota muy grande la
  cobertura depende de que el grafo de conocidos esté bien conectado.
- **TLS y autorización en el ingress.** El token del gossip cubre una ruta concreta; el resto del
  ingress sigue sin autenticación y sin cifrar, como declara su documentación de módulo.
- **Cancelar el cómputo en el motor externo.** El lado local se cancela y el remoto recibe la
  petición de cancelación desde `v1.4.0`, pero `llama-server` no ofrece cancelación: lo que ya
  entró en él termina. Y la cancelación no se reenvía al siguiente salto del pipeline.
- **Medir la ganancia real de la lectura replicada.** La cuenta de `P(min > x) = (1 - F(x))^k`
  supone réplicas independientes; dos nodos del mismo segmento comparten conmutador y sus colas
  están correlacionadas. No hay medición en este repositorio, así que no se publica una cifra.
- **La NCM del paper, completa.** `NcmConditionedCodeHead` ya encadena los niveles, que era la
  pieza que faltaba para poder llamar coarse-to-fine a la generación. Siguen sin estar el *nested
  dropout* y los libros con granularidad distinta por nivel, y los pesos de condicionamiento no
  están entrenados: la mecánica está probada, la calidad no está medida. `NcmCodeHead` sigue
  siendo la cabeza paralela entrenada y la que usa `scripts/train_ncm_head.py`.
- **Entrenar `FrameProjection`.** Está congelada y sembrada. Entrenarla exige un objetivo para el
  transformer, que este repositorio no tiene.

## [1.6.0] - 2026-10-28

Un instrumento de medición honesto, un test de rezagados y **una negativa documentada con números**.
QUIC sigue sin entrar, pero el motivo cambia y ahora está medido.

### Añadido

- **Emulación de red ejecutable** (`tests/network_emulation.rs`): un relé en espacio de usuario que
  aplica retardo y pérdida sobre sockets TCP reales y mueve las tramas reales del protocolo, con
  generador determinista para que los tests no sean una lotería.
- **`el_umbral_del_adr_necesita_cientos_de_tramas`**: el 0,1 % de pérdida del ADR 0009, medido sobre
  1 000 000 de tramas, da **970 pérdidas**. Para observar una con 95 % de confianza hacen falta
  ≈ 2 995 tramas; una ronda de lectura replicada usa 2–3. **Un test de laboratorio de cinco
  peticiones no puede distinguir TCP de QUIC ni con pérdida real.**
- **`un_flujo_bloquea_y_cinco_no`**: la medición que sí vale. Misma pérdida (40 %), mismo protocolo,
  mismas 5 peticiones. Un flujo ordenado entrega **0/5** en 152,9 ms; cinco flujos independientes
  entregan **2/5** en 155,1 ms. Es el bloqueo de cabeza de cola, medido.
- **Tests de rezagados en el ingress**: tres pares a 10 ms, 20 ms y **2000 ms** con
  `--replicated-read-fanout 3`. La respuesta llega de un nodo rápido en **menos de 100 ms**; y si la
  réplica más rápida está caída, contesta la segunda en menos de 300 ms en lugar de esperar al lento.
- **`ParSimple`**, un par falso sin sonda de cierre para tests de latencia. `ParFalso` dedica 200 ms
  a comprobar si el cliente colgó —correcto para los tests de cancelación— y eso se comía la
  medición: el primer intento dio 214 ms con nodos de 10 y 20 ms. El andamio no puede ser el
  resultado.
- **[ADR 0013](docs/adr/0013-quic-emulated-measurement.md)**, que sustituye **parcialmente** al ADR
  0009.

### Corregido (o mejor dicho: cambiado el diagnóstico)

- **El obstáculo para QUIC no era medir, es la abstracción.** `TransportEngine` declara
  `send(&self, &[u8])` y `recv(&self) -> Vec<u8>`: **un flujo ordenado por motor**, que es la forma
  de TCP. La ventaja entera de QUIC es tener varios flujos independientes dentro de una conexión, y
  el trait no puede expresarlo. Un `QuicEngine` detrás de él heredaría el bloqueo medido arriba
  (0/5 en vez de 2/5) y añadiría el *handshake* de TLS 1.3 y ~30 cajas. Sería **estrictamente peor
  que `TcpEngine`**, y parecería progreso.
- **La emulación de usuario no es una medición de red.** El relé descarta el trozo después de que
  los núcleos lo confirmaron, así que nadie retransmite y la petición cuelga hasta el plazo.
  `netem` descarta por debajo de TCP: hay retransmisión y sólo cuesta un RTT. El test
  `una_perdida_de_aplicacion_no_se_reintenta` lo demuestra. Por eso el ADR 0013 **no** declara
  cumplida la condición del ADR 0009.

### Sin hacer, y por qué

- **QUIC.** Ver el párrafo de arriba y el ADR 0013. El requisito previo es un `TransportEngine`
  orientado a flujos —`open_stream() -> Box<dyn TransportStream>`—, y eso es un rediseño del trait
  **y** del worker, que hoy hace una petición y una respuesta por conexión.
- **Cumplir el ADR 0009 con `netem`.** El instrumento existe en el repositorio
  (`docker/apply-netem.sh`, `delay 5ms loss 0.1%` sobre TCP real), pero necesita Docker y en la
  máquina donde se escribió esto no está instalado. La condición de medición **sigue vigente**.
- **Atribuir el test de rezagados a `halda`.** El test mide la lectura replicada, que decide en
  tiempo de ejecución. `halda::split_stragglers` es un filtro de planificación sobre la latencia
  *declarada* y este camino no lo consulta: el ingress no reparte capas. Los dos mecanismos son
  complementarios y viven en capas distintas.

Autenticación por nodo en el gossip y la pieza de la NCM que faltaba. **QUIC no entra en esta
versión**, y no por olvido: el [ADR 0009](docs/adr/0009-transport-decision.md) cerró esa decisión
con una condición de reapertura comprobable —una medición de red real entre dos nodos con pérdida—
que sigue sin cumplirse porque este repositorio todavía no se ha medido en dos máquinas. Añadir la
pila antes sería pagar 30 cajas para un beneficio que no se puede medir.

### Añadido

- **Gossip firmado con ed25519** (`mesh_discovery::signing`). `GossipPayload` gana `public_key` y
  `signature`, y se firma una **codificación canónica propia** con prefijo de dominio
  (`hecate-gossip-v1`) y longitud por campo, no la salida de `serde_json`: un serializador puede
  reordenar o reformatear un campo entre versiones y la firma pasaría a significar otra cosa sin
  que nadie lo notara. La clave pública entra en los bytes firmados, porque si quedara fuera un
  atacante podría sustituirla y volver a firmar.
- **`GossipPins`: emparejamiento `node_id → clave` por confianza en el primer uso.** Una firma
  válida prueba **quién firmó**, no **a quién representa** — `node_id` es una cadena que el emisor
  elige. Sin este emparejamiento la firma aporta integridad pero no identidad, y un atacante
  firmaría con su clave un anuncio que dice ser otro nodo. Con él, un nodo que ya se presentó no
  puede cambiar de clave después.
- **`--require-signed-gossip`** y `POST /v1/gossip` devolviendo **401** con el motivo. Un anuncio
  que **trae** firma y no verifica se rechaza siempre, esté la bandera encendida o no: dar por
  autenticado lo que no lo está es peor que no pedir nada. La verificación es **por petición y
  atómica**: si una pieza de la tanda no verifica, no entra ninguna y las claves no se fijan.
- **Semilla de firma por entorno o por fichero** (`HECATE_GOSSIP_SEED`, `--gossip-seed-file`). La
  clave **no** se genera al azar en cada arranque: una clave efímera rompería el pin del primer
  contacto, que es justo lo que hace útil a `GossipPins`.
- **`CodeHeadConfig.nested_dropout`** y su uso en `NcmConditionedCodeHead::forward_teacher`. Con
  `p > 0` y el módulo en entrenamiento, el condicionamiento de un nivel se sustituye por un vector
  nulo **aprendido** (no ceros: cero es un embedding legítimo del código `0`) en una fracción de
  las muestras. Sin esto el modelo nunca ve un prefijo incompleto y truncar la cadena en
  inferencia es una entrada que no conoce.
- **`/health` publica** `gossip_require_signed` y `gossip_pinned_nodes`.

### Corregido

- **`--transport quic` decía «desconocido».** No es desconocido: es conocido y está decidido no
  implementarlo. Ahora falla nombrando el ADR 0009 y su condición de reapertura, en lugar de mandar
  a quien lo intenta a buscar un error de tecleo que no existe.
- **La puerta 18 de `verify.sh` fallaba por un reajuste de márgenes.** El rediseño de la portada
  partió en dos líneas la frase de los pasos de `verify.sh` y el patrón de `check_metrics.py` dejó
  de casar; el verificador lo interpretaba como cifra vieja. El patrón admite ahora el salto de
  línea y la comparación sigue siendo exacta.
- **La portada podía citar una versión distinta de la del proyecto.** Las reglas de
  `check_metrics.py` sólo miraban la banda de métricas y los contadores, así que el corte de la
  1.4.0 dejó tres menciones a `v1.3.0` en el héroe, el resumen y el pie con el verificador en
  verde.

### Sin hacer, y por qué

- **QUIC.** Ver el párrafo de arriba y el ADR 0009. La **política** de cuándo conviene QUIC sí está
  implementada y probada desde `v1.3.0`; lo que no hay es la pila.
- **Firma obligatoria por omisión.** Encenderla por defecto rompería toda flota anterior a esta
  versión sin dar tiempo a provisionar semillas. El interruptor está, la decisión de usarlo es del
  operador.
- **Cerrar el primer contacto.** TOFU detecta la suplantación a partir del primer anuncio, no
  antes: quien llegue primero al segmento se queda con el nombre. Cerrarlo pide una lista de
  claves permitidas o una CA, y eso es una PKI que este repositorio no tiene.
- **Entrenar el condicionamiento de la NCM.** La mecánica está completa —cadena entre niveles y
  *nested dropout*— pero los pesos siguen sin ajustar: faltan los pares `(activación, códigos por
  nivel)`. La clase se presenta como estructura, no como modelo.

Consolidación del plano de control, cancelación remota y cierre de dos deudas que llevaban
abiertas desde `v0.4.0`. Los avisos que se repiten porque son la parte incómoda: **el gossip ya
se emite, se reenvía y se recibe, pero por empuje a pares conocidos con tope de saltos** (no es
antientropía con reconciliación de vistas) y **BLE/LoRa siguen sin implementarse**. Todo lo demás
que aparece aquí está conectado y probado.

Esta entrada es la que el bloque anterior llamaba «sin publicar» y que se planificó como `1.6.0`:
se publica como `1.4.0` para que el historial no salte por encima de versiones que no existieron.

### Añadido

- **Cancelación remota de una petición en vuelo** (`hecate-node`): `PromptRequest` acepta un
  `request_id` opcional y el ingress publica `POST /v1/cancel`. El nodo que pierde una réplica
  registrada en un mapa de tareas en vuelo recibe la cancelación, aborta su tarea local, suelta el
  socket y libera la plaza del semáforo; el cliente que esperaba ve **499 Client Closed Request**.
  `/health` informa de `hedges_cancelled`, `remote_cancels_sent` e `in_flight`. Lo que **no** hace:
  el motor externo (`llama-server`) no expone cancelación, así que una petición que ya entró en él
  termina su cómputo, y la cancelación no se propaga al siguiente salto del pipeline.
- **`mesh-worker-net::TransportFactory`** y **`TcpTransportFactory`**: el worker ya no nombra
  `TcpStream` en su camino de entrada. Recibe su motor de una fábrica, que se inyecta desde
  `hecate-node serve --transport tcp`. `FrameStreamEngine` transporta **tramas completas** sin
  añadir prefijo propio, porque `TcpEngine` habla `[u32 len][payload]` y envolver una trama en él
  duplicaba la cabecera: el síntoma era un `early eof` en el cliente. El cable no cambia, así que
  `WorkerClient`, `probe` y los tests siguen hablando el mismo protocolo.
- **`NcmConditionedCodeHead`**: cabeza de códigos con predicción **encadenada**. El nivel `n`
  consume la concatenación de la activación y el embedding del código `n−1`, así que calcular el
  nivel 2 antes de terminar el 1 es imposible por construcción. `forward_teacher` es el camino de
  entrenamiento (sin `argmax` intermedio, con gradiente al embedding). **Los pesos de
  condicionamiento no están entrenados**: faltan los pares por nivel, y el docstring lo dice en
  lugar de dejar que una cifra inventada lo oculte.
- **`Frame::decode`**: decodifica una trama desde un búfer ya leído, sin volver a tocar el socket.
  `read_from` delega en él pero conserva sus guardas previas a reservar memoria, para que un par
  hostil que anuncia 4 GiB se rechace antes de pedir el `Vec`.

- **`mesh-router::expert_router`**: `NodeId`, `SkillTag`, `ExpertHandle`, `ExpertRegistry` y
  `LocalFirstExpertRouter`. Filtra por modelo y por skill, prefiere el experto local si no tarda
  más de `LOCAL_PREFERENCE_MS` (20 ms) que el remoto, y ordena de forma determinista.
  **Contrato de skill:** no declarar skill significa «de propósito general»; declarar una
  **restringe**.
- **`mesh-orchestrator::mode_controller`**: `NodeMode` (`Standalone` / `Cluster` / `Degraded`),
  `ModeController` y `ModeAdmission`, que implementa el trait `ForwardAdmission` del worker. La
  política vive en el plano de control y el worker obedece, igual que con `ServiceGate`.
- **`mesh-worker-net::ForwardAdmission`**: inversión de dependencia para que el worker consulte el
  modo del nodo sin crear un ciclo (`mesh_orchestrator` ya depende de `mesh-worker-net`).
- **`hecate-node ingress`**: servidor HTTP/1.1 sin dependencias nuevas (sin TLS, sin keep-alive,
  `Content-Length` obligatorio, 64 KiB de cuerpo, 32 conexiones). `POST /v1/completions` y
  `GET /health`. Reenvía al par cuando el router elige un experto remoto y corta el bucle con
  `hops` (508 al superar `MAX_FORWARD_HOPS`).
- **`ingress::classify_skill`**: heurística léxica que clasifica la consulta en `code`, `math` o
  `creative`. **No es inferencia de skill**: compara subcadenas. Flag `--skill modelo=skill` para
  declarar qué cubre cada modelo.
- **`mesh-discovery::gossip`**: difusión epidémica con `select_peers` y `propagate`. Medido: 994
  de 1 000 nodos y 13 362 envíos frente a 1 000 000 de un broadcast. **No tiene transporte**: no
  habla por la red todavía.
- **`mesh-scheduler::ensure_redundancy`**: valida que cada capa tenga `k` nodos distintos capaces
  de servirla (`DEFAULT_MIN_REPLICAS = 2`). El reparto no cambia; lo que faltaba era poder
  **rechazar** un plan sin réplica.
- **`HaldaOptions::max_latency_ms`** (*anti-straggler*): un nodo que supera el umbral queda fuera
  del pipeline y aparece en `HaldaPlan::stragglers`. Sin umbral, comportamiento idéntico al previo.
- **`TransportBackend::Ble` y `TransportBackend::LoRa`**: declarados, con `reference_rtt_us`
  (7 500 µs y 2 s). `open_strict` devuelve `Unsupported`; `select_backend` degrada a TCP con nota.
  **No hay implementación de BLE ni de LoRa.**
- **`dataplane/server.py`**: `build_parser()` y `settings_from_args()` extraídos del `main`, y el
  perfil de hardware **por fin se propaga** a `PlaneSettings`. `--local-model` sin `--telomerase`
  ahora falla al arrancar en vez de anunciar un perfil que el planificador ignoraría.
- **`ncm_tokenizer::decode_levels` y `level_error_curve`**: jerarquía coarse-to-fine **real** del
  tokenizador residual. Medido: error `0.08416 → 0.08134 → 0.08131`, no creciente.
- **`scripts/test-swarm.ps1`**: 11 comprobaciones con dos procesos reales; verifica que el nodo
  que recibe la petición no es el que la atiende.
- **`ncm_transformer::NcmLayerFragment::forward_levels`**: ejecución con profundidad incremental.
  Reparte los bloques en `levels` tramos contiguos (7 en 3 → 3-2-2, ninguno vacío) y devuelve la
  activación tras cada tramo. Con `levels == num_layers` el último tensor coincide **bit a bit**
  con `forward()`. Es cómputo real truncado, **no** predicción de códigos: eso sigue sin existir.
- **`gossip::GossipPayload`**: el anuncio deja de ser un `String` opaco y lleva `node_id`, `host`,
  `ingress_port`, `worker_port`, `models` y `skills`. Un anuncio sin identidad o sin puerto de
  ingress no se convierte en nodo del registro: se descarta con el motivo.
- **`ingress::absorb_gossip`** y **`POST /v1/gossip`**: la mitad receptora del gossip. Un anuncio
  entra en `NodeRegistry` con `source="gossip"` y sus skills quedan declaradas, de modo que el
  router lo ve en la petición siguiente sin reiniciar. **Apagado por defecto** (`--gossip-ingest`)
  porque muta el enrutado sin autenticación.
- **Lectura replicada en el ingress**: cuando el modelo lo sirven varios pares se pide a `k` a la
  vez (`--replicated-read-fanout`, por defecto 2) y se devuelve **la primera respuesta que acierta**,
  no la primera que contesta. Descartar los 5xx y seguir esperando evita devolver el error más
  rápido teniendo una réplica sana a punto de responder. La respuesta incluye `replicated_read: k`
  para que el coste de `k` veces el cómputo sea visible.
- **Emisión de gossip** (`--gossip-emit`): una tarea anuncia el nodo a los pares conocidos cada
  `--gossip-interval-ms` (5 s por defecto), con `select_peers` para elegir a cuántos. El anuncio se
  reconstruye en cada ronda, así que un cambio de modelos o de skills se propaga sin reiniciar.
  Un nodo nuevo aparece en el registro de sus vecinos **sin semilla manual**, que es lo que faltaba.
- **Reenvío de gossip** (`MAX_GOSSIP_HOPS = 3`, dedup por `message_id`): un anuncio recibido se
  reenvía a `fanout` vecinos distintos del origen. Es lo que convierte el empuje directo en
  difusión y lo que permite bajar el fan-out por defecto a **3** sin perder cobertura: sin
  reenvío, bajarlo habría recortado el descubrimiento en el mismo factor sin ganar nada. Test de
  cadena `A—B—C` donde A y C sólo conocen a B: el modelo de C llega a A, y se comprobó que ese
  test **falla** si se desactiva el reenvío.
- **Cancelación explícita del perdedor** en la lectura replicada: al ganar una réplica se sueltan
  los futuros perdedores con `cancel_losers`, se cuentan en `hedges_cancelled` (publicado en
  `/health`) y la nota de la respuesta lo declara. Soltar el futuro cierra su `TcpStream`, y el
  test lo verifica **desde el par**: el nodo lento recibe el `FIN` antes de contestar y lo cuenta.
  **Lo que no se cancela es el cómputo en el par**: la petición ya viajó y el experto remoto la
  ejecuta igual; para eso haría falta un identificador de petición y un endpoint de cancelación
  que el protocolo no tiene.
- **Autenticación del ingest** (`--gossip-token`): `POST /v1/gossip` exige
  `Authorization: Bearer <token>` y responde `401` si falta o no coincide. La comparación no corta
  al primer byte distinto y un token vacío **no** autentica nada: falla cerrado. Sin token
  configurado la ruta sigue abierta y el arranque lo avisa por `warn`, porque el silencio sería
  peor que el aviso.
- **`FrameProjection`**: puente de `frame_dim` a `d_model` entre el tokenizador y el fragmento.
  **No estaban conectados** —`forward` lanzaba `FragmentError` porque `16 != 24`— y este trabajo
  empieza por comprobar el desajuste con un test que lo fija. La matriz está **congelada**: es el
  equivalente a la de *embedding* de entrada de un transformer, que en un modelo real se entrena
  y aquí no hay corpus con supervisión para hacerlo.
- **`NcmCodeHead`**: cabeza lineal (`d_model → codebook_size · num_stages`) que predice los
  códigos del tokenizador y los decodifica nivel a nivel con `generate_coarse_to_fine`.
  Entrenada de verdad con entropía cruzada contra `encode_frames` en
  `scripts/train_ncm_head.py`. **Medido sobre el 20 % final del `README.md`, que no se usa para
  ajustar pesos:** pérdida `2.5596 → 1.4580`, precisión de validación **53,77 %** frente al
  **3,12 %** de azar (×17,2), sin sobreajuste apreciable (entreno 55,16 %). Por nivel: 0,72 /
  0,56 / 0,34, que es la firma esperada de una jerarquía de residuos: el primer nivel explica la
  mayor parte y cada uno siguiente corrige menos.
- **`--replicated-read-fanout`**, **`--gossip-interval-ms`**, **`--gossip-host`** y
  **`--gossip-fanout`**: el resto de parámetros de las piezas nuevas, con valores por defecto que
  no cambian el comportamiento de una instalación anterior.

### Corregido

- **`ingress` declaraba `backend.kind()` como skill.** `llama_cpp` es un motor, no una capacidad
  de la consulta. Con esa etiqueta, cualquier consulta clasificada dejaba al experto local fuera
  y todo se enrutaba al par.
- **`--ingress-seed` inventaba el modelo del par** con el del nodo local, y el reenvío devolvía
  404. Ahora la sintaxis es `id=url[,modelo]`: sin modelo, el par se registra pero no recibe
  reenvíos.

### Sin hacer, y por qué

- **BLE y LoRa implementados.** Falta la pila, el adaptador y una medición. Los dos siguen
  devolviendo `Unsupported` y degradando a TCP con nota.
- **`TransportEngine` cableado al worker.** Hecho en esta versión para el camino de entrada. La
  **salida** sigue usando `PeerPool` sobre `TcpStream`: mismo cable, pero el pool no pasa por la
  abstracción todavía.
- **`forward_levels` como generación por niveles del paper.** Es profundidad incremental: corta el
  cómputo, no predice códigos. La versión que se planteó antes de hacerlo (una `nn.Linear` por
  nivel construida al vuelo) se midió y se descartó: dos cabezas con semillas distintas coincidían
  en **0 de 5** posiciones sobre las mismas activaciones, es decir era una proyección aleatoria. El
  test que sólo comprobaba formas la habría aprobado, que es exactamente un test que miente.
- **Anti-entropy de gossip.** Hay reenvío a `fanout` vecinos con tope de saltos y dedup, que es
  difusión de verdad dentro de un vecindario. Lo que falta es la parte de reconciliación:
  comparar vistas, detectar particiones y reparar tras caída. El grafo de destinatarios sigue
  siendo el registro local, no la topología completa, así que en una flota muy grande la
  cobertura depende de que el grafo de conocidos esté bien conectado.
- **TLS y autorización en el ingress.** El token del gossip cubre una ruta concreta; el resto del
  ingress sigue sin autenticación y sin cifrar, como declara su documentación de módulo.
- **Cancelar el cómputo en el motor externo.** El lado local se cancela y el remoto recibe la
  petición de cancelación desde `v1.4.0`, pero `llama-server` no ofrece cancelación: lo que ya
  entró en él termina. Y la cancelación no se reenvía al siguiente salto del pipeline.
- **Medir la ganancia real de la lectura replicada.** La cuenta de `P(min > x) = (1 - F(x))^k`
  supone réplicas independientes; dos nodos del mismo segmento comparten conmutador y sus colas
  están correlacionadas. No hay medición en este repositorio, así que no se publica una cifra.
- **La NCM del paper, completa.** `NcmConditionedCodeHead` ya encadena los niveles, que era la
  pieza que faltaba para poder llamar coarse-to-fine a la generación. Siguen sin estar el *nested
  dropout* y los libros con granularidad distinta por nivel, y los pesos de condicionamiento no
  están entrenados: la mecánica está probada, la calidad no está medida. `NcmCodeHead` sigue
  siendo la cabeza paralela entrenada y la que usa `scripts/train_ncm_head.py`.
- **Entrenar `FrameProjection`.** Está congelada y sembrada. Entrenarla exige un objetivo para el
  transformer, que este repositorio no tiene.

## [1.5.0] - 2026-10-28

Autenticación por nodo en el gossip y la pieza de la NCM que faltaba. **QUIC no entra en esta
versión**, y no por olvido: el [ADR 0009](docs/adr/0009-transport-decision.md) cerró esa decisión
con una condición de reapertura comprobable —una medición de red real entre dos nodos con pérdida—
que sigue sin cumplirse porque este repositorio todavía no se ha medido en dos máquinas. Añadir la
pila antes sería pagar 30 cajas para un beneficio que no se puede medir.

### Añadido

- **Gossip firmado con ed25519** (`mesh_discovery::signing`). `GossipPayload` gana `public_key` y
  `signature`, y se firma una **codificación canónica propia** con prefijo de dominio
  (`hecate-gossip-v1`) y longitud por campo, no la salida de `serde_json`: un serializador puede
  reordenar o reformatear un campo entre versiones y la firma pasaría a significar otra cosa sin
  que nadie lo notara. La clave pública entra en los bytes firmados, porque si quedara fuera un
  atacante podría sustituirla y volver a firmar.
- **`GossipPins`: emparejamiento `node_id → clave` por confianza en el primer uso.** Una firma
  válida prueba **quién firmó**, no **a quién representa** — `node_id` es una cadena que el emisor
  elige. Sin este emparejamiento la firma aporta integridad pero no identidad, y un atacante
  firmaría con su clave un anuncio que dice ser otro nodo. Con él, un nodo que ya se presentó no
  puede cambiar de clave después.
- **`--require-signed-gossip`** y `POST /v1/gossip` devolviendo **401** con el motivo. Un anuncio
  que **trae** firma y no verifica se rechaza siempre, esté la bandera encendida o no: dar por
  autenticado lo que no lo está es peor que no pedir nada. La verificación es **por petición y
  atómica**: si una pieza de la tanda no verifica, no entra ninguna y las claves no se fijan.
- **Semilla de firma por entorno o por fichero** (`HECATE_GOSSIP_SEED`, `--gossip-seed-file`). La
  clave **no** se genera al azar en cada arranque: una clave efímera rompería el pin del primer
  contacto, que es justo lo que hace útil a `GossipPins`.
- **`CodeHeadConfig.nested_dropout`** y su uso en `NcmConditionedCodeHead::forward_teacher`. Con
  `p > 0` y el módulo en entrenamiento, el condicionamiento de un nivel se sustituye por un vector
  nulo **aprendido** (no ceros: cero es un embedding legítimo del código `0`) en una fracción de
  las muestras. Sin esto el modelo nunca ve un prefijo incompleto y truncar la cadena en
  inferencia es una entrada que no conoce.
- **`/health` publica** `gossip_require_signed` y `gossip_pinned_nodes`.

### Corregido

- **`--transport quic` decía «desconocido».** No es desconocido: es conocido y está decidido no
  implementarlo. Ahora falla nombrando el ADR 0009 y su condición de reapertura, en lugar de mandar
  a quien lo intenta a buscar un error de tecleo que no existe.
- **La puerta 18 de `verify.sh` fallaba por un reajuste de márgenes.** El rediseño de la portada
  partió en dos líneas la frase de los pasos de `verify.sh` y el patrón de `check_metrics.py` dejó
  de casar; el verificador lo interpretaba como cifra vieja. El patrón admite ahora el salto de
  línea y la comparación sigue siendo exacta.
- **La portada podía citar una versión distinta de la del proyecto.** Las reglas de
  `check_metrics.py` sólo miraban la banda de métricas y los contadores, así que el corte de la
  1.4.0 dejó tres menciones a `v1.3.0` en el héroe, el resumen y el pie con el verificador en
  verde.

### Sin hacer, y por qué

- **QUIC.** Ver el párrafo de arriba y el ADR 0009. La **política** de cuándo conviene QUIC sí está
  implementada y probada desde `v1.3.0`; lo que no hay es la pila.
- **Firma obligatoria por omisión.** Encenderla por defecto rompería toda flota anterior a esta
  versión sin dar tiempo a provisionar semillas. El interruptor está, la decisión de usarlo es del
  operador.
- **Cerrar el primer contacto.** TOFU detecta la suplantación a partir del primer anuncio, no
  antes: quien llegue primero al segmento se queda con el nombre. Cerrarlo pide una lista de
  claves permitidas o una CA, y eso es una PKI que este repositorio no tiene.
- **Entrenar el condicionamiento de la NCM.** La mecánica está completa —cadena entre niveles y
  *nested dropout*— pero los pesos siguen sin ajustar: faltan los pares `(activación, códigos por
  nivel)`. La clase se presenta como estructura, no como modelo.

Consolidación del plano de control, cancelación remota y cierre de dos deudas que llevaban
abiertas desde `v0.4.0`. Los avisos que se repiten porque son la parte incómoda: **el gossip ya
se emite, se reenvía y se recibe, pero por empuje a pares conocidos con tope de saltos** (no es
antientropía con reconciliación de vistas) y **BLE/LoRa siguen sin implementarse**. Todo lo demás
que aparece aquí está conectado y probado.

Esta entrada es la que el bloque anterior llamaba «sin publicar» y que se planificó como `1.6.0`:
se publica como `1.4.0` para que el historial no salte por encima de versiones que no existieron.

### Añadido

- **Cancelación remota de una petición en vuelo** (`hecate-node`): `PromptRequest` acepta un
  `request_id` opcional y el ingress publica `POST /v1/cancel`. El nodo que pierde una réplica
  registrada en un mapa de tareas en vuelo recibe la cancelación, aborta su tarea local, suelta el
  socket y libera la plaza del semáforo; el cliente que esperaba ve **499 Client Closed Request**.
  `/health` informa de `hedges_cancelled`, `remote_cancels_sent` e `in_flight`. Lo que **no** hace:
  el motor externo (`llama-server`) no expone cancelación, así que una petición que ya entró en él
  termina su cómputo, y la cancelación no se propaga al siguiente salto del pipeline.
- **`mesh-worker-net::TransportFactory`** y **`TcpTransportFactory`**: el worker ya no nombra
  `TcpStream` en su camino de entrada. Recibe su motor de una fábrica, que se inyecta desde
  `hecate-node serve --transport tcp`. `FrameStreamEngine` transporta **tramas completas** sin
  añadir prefijo propio, porque `TcpEngine` habla `[u32 len][payload]` y envolver una trama en él
  duplicaba la cabecera: el síntoma era un `early eof` en el cliente. El cable no cambia, así que
  `WorkerClient`, `probe` y los tests siguen hablando el mismo protocolo.
- **`NcmConditionedCodeHead`**: cabeza de códigos con predicción **encadenada**. El nivel `n`
  consume la concatenación de la activación y el embedding del código `n−1`, así que calcular el
  nivel 2 antes de terminar el 1 es imposible por construcción. `forward_teacher` es el camino de
  entrenamiento (sin `argmax` intermedio, con gradiente al embedding). **Los pesos de
  condicionamiento no están entrenados**: faltan los pares por nivel, y el docstring lo dice en
  lugar de dejar que una cifra inventada lo oculte.
- **`Frame::decode`**: decodifica una trama desde un búfer ya leído, sin volver a tocar el socket.
  `read_from` delega en él pero conserva sus guardas previas a reservar memoria, para que un par
  hostil que anuncia 4 GiB se rechace antes de pedir el `Vec`.

- **`mesh-router::expert_router`**: `NodeId`, `SkillTag`, `ExpertHandle`, `ExpertRegistry` y
  `LocalFirstExpertRouter`. Filtra por modelo y por skill, prefiere el experto local si no tarda
  más de `LOCAL_PREFERENCE_MS` (20 ms) que el remoto, y ordena de forma determinista.
  **Contrato de skill:** no declarar skill significa «de propósito general»; declarar una
  **restringe**.
- **`mesh-orchestrator::mode_controller`**: `NodeMode` (`Standalone` / `Cluster` / `Degraded`),
  `ModeController` y `ModeAdmission`, que implementa el trait `ForwardAdmission` del worker. La
  política vive en el plano de control y el worker obedece, igual que con `ServiceGate`.
- **`mesh-worker-net::ForwardAdmission`**: inversión de dependencia para que el worker consulte el
  modo del nodo sin crear un ciclo (`mesh_orchestrator` ya depende de `mesh-worker-net`).
- **`hecate-node ingress`**: servidor HTTP/1.1 sin dependencias nuevas (sin TLS, sin keep-alive,
  `Content-Length` obligatorio, 64 KiB de cuerpo, 32 conexiones). `POST /v1/completions` y
  `GET /health`. Reenvía al par cuando el router elige un experto remoto y corta el bucle con
  `hops` (508 al superar `MAX_FORWARD_HOPS`).
- **`ingress::classify_skill`**: heurística léxica que clasifica la consulta en `code`, `math` o
  `creative`. **No es inferencia de skill**: compara subcadenas. Flag `--skill modelo=skill` para
  declarar qué cubre cada modelo.
- **`mesh-discovery::gossip`**: difusión epidémica con `select_peers` y `propagate`. Medido: 994
  de 1 000 nodos y 13 362 envíos frente a 1 000 000 de un broadcast. **No tiene transporte**: no
  habla por la red todavía.
- **`mesh-scheduler::ensure_redundancy`**: valida que cada capa tenga `k` nodos distintos capaces
  de servirla (`DEFAULT_MIN_REPLICAS = 2`). El reparto no cambia; lo que faltaba era poder
  **rechazar** un plan sin réplica.
- **`HaldaOptions::max_latency_ms`** (*anti-straggler*): un nodo que supera el umbral queda fuera
  del pipeline y aparece en `HaldaPlan::stragglers`. Sin umbral, comportamiento idéntico al previo.
- **`TransportBackend::Ble` y `TransportBackend::LoRa`**: declarados, con `reference_rtt_us`
  (7 500 µs y 2 s). `open_strict` devuelve `Unsupported`; `select_backend` degrada a TCP con nota.
  **No hay implementación de BLE ni de LoRa.**
- **`dataplane/server.py`**: `build_parser()` y `settings_from_args()` extraídos del `main`, y el
  perfil de hardware **por fin se propaga** a `PlaneSettings`. `--local-model` sin `--telomerase`
  ahora falla al arrancar en vez de anunciar un perfil que el planificador ignoraría.
- **`ncm_tokenizer::decode_levels` y `level_error_curve`**: jerarquía coarse-to-fine **real** del
  tokenizador residual. Medido: error `0.08416 → 0.08134 → 0.08131`, no creciente.
- **`scripts/test-swarm.ps1`**: 11 comprobaciones con dos procesos reales; verifica que el nodo
  que recibe la petición no es el que la atiende.
- **`ncm_transformer::NcmLayerFragment::forward_levels`**: ejecución con profundidad incremental.
  Reparte los bloques en `levels` tramos contiguos (7 en 3 → 3-2-2, ninguno vacío) y devuelve la
  activación tras cada tramo. Con `levels == num_layers` el último tensor coincide **bit a bit**
  con `forward()`. Es cómputo real truncado, **no** predicción de códigos: eso sigue sin existir.
- **`gossip::GossipPayload`**: el anuncio deja de ser un `String` opaco y lleva `node_id`, `host`,
  `ingress_port`, `worker_port`, `models` y `skills`. Un anuncio sin identidad o sin puerto de
  ingress no se convierte en nodo del registro: se descarta con el motivo.
- **`ingress::absorb_gossip`** y **`POST /v1/gossip`**: la mitad receptora del gossip. Un anuncio
  entra en `NodeRegistry` con `source="gossip"` y sus skills quedan declaradas, de modo que el
  router lo ve en la petición siguiente sin reiniciar. **Apagado por defecto** (`--gossip-ingest`)
  porque muta el enrutado sin autenticación.
- **Lectura replicada en el ingress**: cuando el modelo lo sirven varios pares se pide a `k` a la
  vez (`--replicated-read-fanout`, por defecto 2) y se devuelve **la primera respuesta que acierta**,
  no la primera que contesta. Descartar los 5xx y seguir esperando evita devolver el error más
  rápido teniendo una réplica sana a punto de responder. La respuesta incluye `replicated_read: k`
  para que el coste de `k` veces el cómputo sea visible.
- **Emisión de gossip** (`--gossip-emit`): una tarea anuncia el nodo a los pares conocidos cada
  `--gossip-interval-ms` (5 s por defecto), con `select_peers` para elegir a cuántos. El anuncio se
  reconstruye en cada ronda, así que un cambio de modelos o de skills se propaga sin reiniciar.
  Un nodo nuevo aparece en el registro de sus vecinos **sin semilla manual**, que es lo que faltaba.
- **Reenvío de gossip** (`MAX_GOSSIP_HOPS = 3`, dedup por `message_id`): un anuncio recibido se
  reenvía a `fanout` vecinos distintos del origen. Es lo que convierte el empuje directo en
  difusión y lo que permite bajar el fan-out por defecto a **3** sin perder cobertura: sin
  reenvío, bajarlo habría recortado el descubrimiento en el mismo factor sin ganar nada. Test de
  cadena `A—B—C` donde A y C sólo conocen a B: el modelo de C llega a A, y se comprobó que ese
  test **falla** si se desactiva el reenvío.
- **Cancelación explícita del perdedor** en la lectura replicada: al ganar una réplica se sueltan
  los futuros perdedores con `cancel_losers`, se cuentan en `hedges_cancelled` (publicado en
  `/health`) y la nota de la respuesta lo declara. Soltar el futuro cierra su `TcpStream`, y el
  test lo verifica **desde el par**: el nodo lento recibe el `FIN` antes de contestar y lo cuenta.
  **Lo que no se cancela es el cómputo en el par**: la petición ya viajó y el experto remoto la
  ejecuta igual; para eso haría falta un identificador de petición y un endpoint de cancelación
  que el protocolo no tiene.
- **Autenticación del ingest** (`--gossip-token`): `POST /v1/gossip` exige
  `Authorization: Bearer <token>` y responde `401` si falta o no coincide. La comparación no corta
  al primer byte distinto y un token vacío **no** autentica nada: falla cerrado. Sin token
  configurado la ruta sigue abierta y el arranque lo avisa por `warn`, porque el silencio sería
  peor que el aviso.
- **`FrameProjection`**: puente de `frame_dim` a `d_model` entre el tokenizador y el fragmento.
  **No estaban conectados** —`forward` lanzaba `FragmentError` porque `16 != 24`— y este trabajo
  empieza por comprobar el desajuste con un test que lo fija. La matriz está **congelada**: es el
  equivalente a la de *embedding* de entrada de un transformer, que en un modelo real se entrena
  y aquí no hay corpus con supervisión para hacerlo.
- **`NcmCodeHead`**: cabeza lineal (`d_model → codebook_size · num_stages`) que predice los
  códigos del tokenizador y los decodifica nivel a nivel con `generate_coarse_to_fine`.
  Entrenada de verdad con entropía cruzada contra `encode_frames` en
  `scripts/train_ncm_head.py`. **Medido sobre el 20 % final del `README.md`, que no se usa para
  ajustar pesos:** pérdida `2.5596 → 1.4580`, precisión de validación **53,77 %** frente al
  **3,12 %** de azar (×17,2), sin sobreajuste apreciable (entreno 55,16 %). Por nivel: 0,72 /
  0,56 / 0,34, que es la firma esperada de una jerarquía de residuos: el primer nivel explica la
  mayor parte y cada uno siguiente corrige menos.
- **`--replicated-read-fanout`**, **`--gossip-interval-ms`**, **`--gossip-host`** y
  **`--gossip-fanout`**: el resto de parámetros de las piezas nuevas, con valores por defecto que
  no cambian el comportamiento de una instalación anterior.

### Corregido

- **`ingress` declaraba `backend.kind()` como skill.** `llama_cpp` es un motor, no una capacidad
  de la consulta. Con esa etiqueta, cualquier consulta clasificada dejaba al experto local fuera
  y todo se enrutaba al par.
- **`--ingress-seed` inventaba el modelo del par** con el del nodo local, y el reenvío devolvía
  404. Ahora la sintaxis es `id=url[,modelo]`: sin modelo, el par se registra pero no recibe
  reenvíos.

### Sin hacer, y por qué

- **BLE y LoRa implementados.** Falta la pila, el adaptador y una medición. Los dos siguen
  devolviendo `Unsupported` y degradando a TCP con nota.
- **`TransportEngine` cableado al worker.** Hecho en esta versión para el camino de entrada. La
  **salida** sigue usando `PeerPool` sobre `TcpStream`: mismo cable, pero el pool no pasa por la
  abstracción todavía.
- **`forward_levels` como generación por niveles del paper.** Es profundidad incremental: corta el
  cómputo, no predice códigos. La versión que se planteó antes de hacerlo (una `nn.Linear` por
  nivel construida al vuelo) se midió y se descartó: dos cabezas con semillas distintas coincidían
  en **0 de 5** posiciones sobre las mismas activaciones, es decir era una proyección aleatoria. El
  test que sólo comprobaba formas la habría aprobado, que es exactamente un test que miente.
- **Anti-entropy de gossip.** Hay reenvío a `fanout` vecinos con tope de saltos y dedup, que es
  difusión de verdad dentro de un vecindario. Lo que falta es la parte de reconciliación:
  comparar vistas, detectar particiones y reparar tras caída. El grafo de destinatarios sigue
  siendo el registro local, no la topología completa, así que en una flota muy grande la
  cobertura depende de que el grafo de conocidos esté bien conectado.
- **TLS y autorización en el ingress.** El token del gossip cubre una ruta concreta; el resto del
  ingress sigue sin autenticación y sin cifrar, como declara su documentación de módulo.
- **Cancelar el cómputo en el motor externo.** El lado local se cancela y el remoto recibe la
  petición de cancelación desde `v1.4.0`, pero `llama-server` no ofrece cancelación: lo que ya
  entró en él termina. Y la cancelación no se reenvía al siguiente salto del pipeline.
- **Medir la ganancia real de la lectura replicada.** La cuenta de `P(min > x) = (1 - F(x))^k`
  supone réplicas independientes; dos nodos del mismo segmento comparten conmutador y sus colas
  están correlacionadas. No hay medición en este repositorio, así que no se publica una cifra.
- **La NCM del paper, completa.** `NcmConditionedCodeHead` ya encadena los niveles, que era la
  pieza que faltaba para poder llamar coarse-to-fine a la generación. Siguen sin estar el *nested
  dropout* y los libros con granularidad distinta por nivel, y los pesos de condicionamiento no
  están entrenados: la mecánica está probada, la calidad no está medida. `NcmCodeHead` sigue
  siendo la cabeza paralela entrenada y la que usa `scripts/train_ncm_head.py`.
- **Entrenar `FrameProjection`.** Está congelada y sembrada. Entrenarla exige un objetivo para el
  transformer, que este repositorio no tiene.

## [1.4.0] - 2026-10-28

Consolidación del plano de control, cancelación remota y cierre de dos deudas que llevaban
abiertas desde `v0.4.0`. Los avisos que se repiten porque son la parte incómoda: **el gossip ya
se emite, se reenvía y se recibe, pero por empuje a pares conocidos con tope de saltos** (no es
antientropía con reconciliación de vistas) y **BLE/LoRa siguen sin implementarse**. Todo lo demás
que aparece aquí está conectado y probado.

Esta entrada es la que el bloque anterior llamaba «sin publicar» y que se planificó como `1.6.0`:
se publica como `1.4.0` para que el historial no salte por encima de versiones que no existieron.

### Añadido

- **Cancelación remota de una petición en vuelo** (`hecate-node`): `PromptRequest` acepta un
  `request_id` opcional y el ingress publica `POST /v1/cancel`. El nodo que pierde una réplica
  registrada en un mapa de tareas en vuelo recibe la cancelación, aborta su tarea local, suelta el
  socket y libera la plaza del semáforo; el cliente que esperaba ve **499 Client Closed Request**.
  `/health` informa de `hedges_cancelled`, `remote_cancels_sent` e `in_flight`. Lo que **no** hace:
  el motor externo (`llama-server`) no expone cancelación, así que una petición que ya entró en él
  termina su cómputo, y la cancelación no se propaga al siguiente salto del pipeline.
- **`mesh-worker-net::TransportFactory`** y **`TcpTransportFactory`**: el worker ya no nombra
  `TcpStream` en su camino de entrada. Recibe su motor de una fábrica, que se inyecta desde
  `hecate-node serve --transport tcp`. `FrameStreamEngine` transporta **tramas completas** sin
  añadir prefijo propio, porque `TcpEngine` habla `[u32 len][payload]` y envolver una trama en él
  duplicaba la cabecera: el síntoma era un `early eof` en el cliente. El cable no cambia, así que
  `WorkerClient`, `probe` y los tests siguen hablando el mismo protocolo.
- **`NcmConditionedCodeHead`**: cabeza de códigos con predicción **encadenada**. El nivel `n`
  consume la concatenación de la activación y el embedding del código `n−1`, así que calcular el
  nivel 2 antes de terminar el 1 es imposible por construcción. `forward_teacher` es el camino de
  entrenamiento (sin `argmax` intermedio, con gradiente al embedding). **Los pesos de
  condicionamiento no están entrenados**: faltan los pares por nivel, y el docstring lo dice en
  lugar de dejar que una cifra inventada lo oculte.
- **`Frame::decode`**: decodifica una trama desde un búfer ya leído, sin volver a tocar el socket.
  `read_from` delega en él pero conserva sus guardas previas a reservar memoria, para que un par
  hostil que anuncia 4 GiB se rechace antes de pedir el `Vec`.

- **`mesh-router::expert_router`**: `NodeId`, `SkillTag`, `ExpertHandle`, `ExpertRegistry` y
  `LocalFirstExpertRouter`. Filtra por modelo y por skill, prefiere el experto local si no tarda
  más de `LOCAL_PREFERENCE_MS` (20 ms) que el remoto, y ordena de forma determinista.
  **Contrato de skill:** no declarar skill significa «de propósito general»; declarar una
  **restringe**.
- **`mesh-orchestrator::mode_controller`**: `NodeMode` (`Standalone` / `Cluster` / `Degraded`),
  `ModeController` y `ModeAdmission`, que implementa el trait `ForwardAdmission` del worker. La
  política vive en el plano de control y el worker obedece, igual que con `ServiceGate`.
- **`mesh-worker-net::ForwardAdmission`**: inversión de dependencia para que el worker consulte el
  modo del nodo sin crear un ciclo (`mesh_orchestrator` ya depende de `mesh-worker-net`).
- **`hecate-node ingress`**: servidor HTTP/1.1 sin dependencias nuevas (sin TLS, sin keep-alive,
  `Content-Length` obligatorio, 64 KiB de cuerpo, 32 conexiones). `POST /v1/completions` y
  `GET /health`. Reenvía al par cuando el router elige un experto remoto y corta el bucle con
  `hops` (508 al superar `MAX_FORWARD_HOPS`).
- **`ingress::classify_skill`**: heurística léxica que clasifica la consulta en `code`, `math` o
  `creative`. **No es inferencia de skill**: compara subcadenas. Flag `--skill modelo=skill` para
  declarar qué cubre cada modelo.
- **`mesh-discovery::gossip`**: difusión epidémica con `select_peers` y `propagate`. Medido: 994
  de 1 000 nodos y 13 362 envíos frente a 1 000 000 de un broadcast. **No tiene transporte**: no
  habla por la red todavía.
- **`mesh-scheduler::ensure_redundancy`**: valida que cada capa tenga `k` nodos distintos capaces
  de servirla (`DEFAULT_MIN_REPLICAS = 2`). El reparto no cambia; lo que faltaba era poder
  **rechazar** un plan sin réplica.
- **`HaldaOptions::max_latency_ms`** (*anti-straggler*): un nodo que supera el umbral queda fuera
  del pipeline y aparece en `HaldaPlan::stragglers`. Sin umbral, comportamiento idéntico al previo.
- **`TransportBackend::Ble` y `TransportBackend::LoRa`**: declarados, con `reference_rtt_us`
  (7 500 µs y 2 s). `open_strict` devuelve `Unsupported`; `select_backend` degrada a TCP con nota.
  **No hay implementación de BLE ni de LoRa.**
- **`dataplane/server.py`**: `build_parser()` y `settings_from_args()` extraídos del `main`, y el
  perfil de hardware **por fin se propaga** a `PlaneSettings`. `--local-model` sin `--telomerase`
  ahora falla al arrancar en vez de anunciar un perfil que el planificador ignoraría.
- **`ncm_tokenizer::decode_levels` y `level_error_curve`**: jerarquía coarse-to-fine **real** del
  tokenizador residual. Medido: error `0.08416 → 0.08134 → 0.08131`, no creciente.
- **`scripts/test-swarm.ps1`**: 11 comprobaciones con dos procesos reales; verifica que el nodo
  que recibe la petición no es el que la atiende.
- **`ncm_transformer::NcmLayerFragment::forward_levels`**: ejecución con profundidad incremental.
  Reparte los bloques en `levels` tramos contiguos (7 en 3 → 3-2-2, ninguno vacío) y devuelve la
  activación tras cada tramo. Con `levels == num_layers` el último tensor coincide **bit a bit**
  con `forward()`. Es cómputo real truncado, **no** predicción de códigos: eso sigue sin existir.
- **`gossip::GossipPayload`**: el anuncio deja de ser un `String` opaco y lleva `node_id`, `host`,
  `ingress_port`, `worker_port`, `models` y `skills`. Un anuncio sin identidad o sin puerto de
  ingress no se convierte en nodo del registro: se descarta con el motivo.
- **`ingress::absorb_gossip`** y **`POST /v1/gossip`**: la mitad receptora del gossip. Un anuncio
  entra en `NodeRegistry` con `source="gossip"` y sus skills quedan declaradas, de modo que el
  router lo ve en la petición siguiente sin reiniciar. **Apagado por defecto** (`--gossip-ingest`)
  porque muta el enrutado sin autenticación.
- **Lectura replicada en el ingress**: cuando el modelo lo sirven varios pares se pide a `k` a la
  vez (`--replicated-read-fanout`, por defecto 2) y se devuelve **la primera respuesta que acierta**,
  no la primera que contesta. Descartar los 5xx y seguir esperando evita devolver el error más
  rápido teniendo una réplica sana a punto de responder. La respuesta incluye `replicated_read: k`
  para que el coste de `k` veces el cómputo sea visible.
- **Emisión de gossip** (`--gossip-emit`): una tarea anuncia el nodo a los pares conocidos cada
  `--gossip-interval-ms` (5 s por defecto), con `select_peers` para elegir a cuántos. El anuncio se
  reconstruye en cada ronda, así que un cambio de modelos o de skills se propaga sin reiniciar.
  Un nodo nuevo aparece en el registro de sus vecinos **sin semilla manual**, que es lo que faltaba.
- **Reenvío de gossip** (`MAX_GOSSIP_HOPS = 3`, dedup por `message_id`): un anuncio recibido se
  reenvía a `fanout` vecinos distintos del origen. Es lo que convierte el empuje directo en
  difusión y lo que permite bajar el fan-out por defecto a **3** sin perder cobertura: sin
  reenvío, bajarlo habría recortado el descubrimiento en el mismo factor sin ganar nada. Test de
  cadena `A—B—C` donde A y C sólo conocen a B: el modelo de C llega a A, y se comprobó que ese
  test **falla** si se desactiva el reenvío.
- **Cancelación explícita del perdedor** en la lectura replicada: al ganar una réplica se sueltan
  los futuros perdedores con `cancel_losers`, se cuentan en `hedges_cancelled` (publicado en
  `/health`) y la nota de la respuesta lo declara. Soltar el futuro cierra su `TcpStream`, y el
  test lo verifica **desde el par**: el nodo lento recibe el `FIN` antes de contestar y lo cuenta.
  **Lo que no se cancela es el cómputo en el par**: la petición ya viajó y el experto remoto la
  ejecuta igual; para eso haría falta un identificador de petición y un endpoint de cancelación
  que el protocolo no tiene.
- **Autenticación del ingest** (`--gossip-token`): `POST /v1/gossip` exige
  `Authorization: Bearer <token>` y responde `401` si falta o no coincide. La comparación no corta
  al primer byte distinto y un token vacío **no** autentica nada: falla cerrado. Sin token
  configurado la ruta sigue abierta y el arranque lo avisa por `warn`, porque el silencio sería
  peor que el aviso.
- **`FrameProjection`**: puente de `frame_dim` a `d_model` entre el tokenizador y el fragmento.
  **No estaban conectados** —`forward` lanzaba `FragmentError` porque `16 != 24`— y este trabajo
  empieza por comprobar el desajuste con un test que lo fija. La matriz está **congelada**: es el
  equivalente a la de *embedding* de entrada de un transformer, que en un modelo real se entrena
  y aquí no hay corpus con supervisión para hacerlo.
- **`NcmCodeHead`**: cabeza lineal (`d_model → codebook_size · num_stages`) que predice los
  códigos del tokenizador y los decodifica nivel a nivel con `generate_coarse_to_fine`.
  Entrenada de verdad con entropía cruzada contra `encode_frames` en
  `scripts/train_ncm_head.py`. **Medido sobre el 20 % final del `README.md`, que no se usa para
  ajustar pesos:** pérdida `2.5596 → 1.4580`, precisión de validación **53,77 %** frente al
  **3,12 %** de azar (×17,2), sin sobreajuste apreciable (entreno 55,16 %). Por nivel: 0,72 /
  0,56 / 0,34, que es la firma esperada de una jerarquía de residuos: el primer nivel explica la
  mayor parte y cada uno siguiente corrige menos.
- **`--replicated-read-fanout`**, **`--gossip-interval-ms`**, **`--gossip-host`** y
  **`--gossip-fanout`**: el resto de parámetros de las piezas nuevas, con valores por defecto que
  no cambian el comportamiento de una instalación anterior.

### Corregido

- **`ingress` declaraba `backend.kind()` como skill.** `llama_cpp` es un motor, no una capacidad
  de la consulta. Con esa etiqueta, cualquier consulta clasificada dejaba al experto local fuera
  y todo se enrutaba al par.
- **`--ingress-seed` inventaba el modelo del par** con el del nodo local, y el reenvío devolvía
  404. Ahora la sintaxis es `id=url[,modelo]`: sin modelo, el par se registra pero no recibe
  reenvíos.

### Sin hacer, y por qué

- **BLE y LoRa implementados.** Falta la pila, el adaptador y una medición. Los dos siguen
  devolviendo `Unsupported` y degradando a TCP con nota.
- **`TransportEngine` cableado al worker.** Hecho en esta versión para el camino de entrada. La
  **salida** sigue usando `PeerPool` sobre `TcpStream`: mismo cable, pero el pool no pasa por la
  abstracción todavía.
- **`forward_levels` como generación por niveles del paper.** Es profundidad incremental: corta el
  cómputo, no predice códigos. La versión que se planteó antes de hacerlo (una `nn.Linear` por
  nivel construida al vuelo) se midió y se descartó: dos cabezas con semillas distintas coincidían
  en **0 de 5** posiciones sobre las mismas activaciones, es decir era una proyección aleatoria. El
  test que sólo comprobaba formas la habría aprobado, que es exactamente un test que miente.
- **Anti-entropy de gossip.** Hay reenvío a `fanout` vecinos con tope de saltos y dedup, que es
  difusión de verdad dentro de un vecindario. Lo que falta es la parte de reconciliación:
  comparar vistas, detectar particiones y reparar tras caída. El grafo de destinatarios sigue
  siendo el registro local, no la topología completa, así que en una flota muy grande la
  cobertura depende de que el grafo de conocidos esté bien conectado.
- **TLS y autorización en el ingress.** El token del gossip cubre una ruta concreta; el resto del
  ingress sigue sin autenticación y sin cifrar, como declara su documentación de módulo.
- **Cancelar el cómputo en el motor externo.** El lado local se cancela y el remoto recibe la
  petición de cancelación desde `v1.4.0`, pero `llama-server` no ofrece cancelación: lo que ya
  entró en él termina. Y la cancelación no se reenvía al siguiente salto del pipeline.
- **Medir la ganancia real de la lectura replicada.** La cuenta de `P(min > x) = (1 - F(x))^k`
  supone réplicas independientes; dos nodos del mismo segmento comparten conmutador y sus colas
  están correlacionadas. No hay medición en este repositorio, así que no se publica una cifra.
- **La NCM del paper, completa.** `NcmConditionedCodeHead` ya encadena los niveles, que era la
  pieza que faltaba para poder llamar coarse-to-fine a la generación. Siguen sin estar el *nested
  dropout* y los libros con granularidad distinta por nivel, y los pesos de condicionamiento no
  están entrenados: la mecánica está probada, la calidad no está medida. `NcmCodeHead` sigue
  siendo la cabeza paralela entrenada y la que usa `scripts/train_ncm_head.py`.
- **Entrenar `FrameProjection`.** Está congelada y sembrada. Entrenarla exige un objetivo para el
  transformer, que este repositorio no tiene.

## [1.3.0] - 2026-10-27

Motor real, garantía medida y tres deudas cerradas. No hay funcionalidad nueva de IA: hay la
prueba de que lo existente funciona contra un binario de verdad.

### Añadido

- **`llama.cpp` compilado y verificado** (`0.7.0-dev`, commit `19cce69`, GNU 16.2.0, backend CPU)
  con `Qwen2.5-0.5B-Instruct` en `Q4_K_M` (468,6 MB, SHA256 publicado). Detalle en
  [`docs/benchmarks/llama-cpp-setup.md`](docs/benchmarks/llama-cpp-setup.md).
- **`tests/rust/tests/backend_integration.rs`**: seis tests contra el motor real, tras `#[ignore]`
  y con la variable `HECATE_LLAMA_CPP_URL`. Se ejecutan con `just test-integration`, que no entra
  en `just check` porque exigirían un binario y 470 MB de modelo en cada clon.
- **`hecate-node bench-engine`**: mide el pipeline por la ruta del **motor** (`InferenceBackend`,
  HTTP) en lugar de por gRPC. Son dos latencias distintas y no se publican con el mismo nombre.
- **`scripts/measure-host-guarantee.ps1`**: parámetros `-Backend`, `-BackendUrl`, `-Tokens` y
  `-Pairs`. Con `-Pairs > 1` el A/B se **intercala** alternando el orden, que es lo que la regla 4
  del proyecto pide y sin lo cual el cociente mide el orden de las pasadas.
- **ADR [0009](docs/adr/0009-transport-decision.md)** (transporte), **[0010](docs/adr/0010-free-threading-decision.md)**
  (free-threading) y **[0011](docs/adr/0011-tensorrt-decision.md)** (`TensorRT-LLM`), cada uno con
  la condición concreta que lo reabriría.

### Corregido

- **`LlamaCpp::health()` pedía la salud con `POST`.** El servidor real contesta **404** a un `POST`
  en `/health`, porque esa ruta se sirve como `GET`. Un 404 es indistinguible de «motor ausente»:
  el nodo se habría declarado caído estando sano. Lo encontró el test contra el binario; el `mock`
  en proceso aceptaba cualquier método y lo ocultaba. Se añadió `http::get` al cliente, con dos
  tests de regresión.
- **El mismo defecto en `openai.rs`** (`POST /v1/models`): corregido a `GET` por especificación. No
  se pudo verificar contra `vLLM` porque no está instalado, y así se declara.
- **`docs/portability.md` mostraba variantes obsoletas**: `fp16` para el T14 e `int8` para el
  ThinkPad antiguo, valores anteriores al ADR 0001. El código ya asignaba `int8` e `int4`. La tabla
  se regeneró con `scripts/simulate_portability.py` y ahora coincide con el selector.
- **`bench-engine` repetía el mismo prompt**, y `llama-server` cachea el prefijo: la segunda rama
  de un A/B salía más rápida independientemente de la carga (0,81× / 0,93× / 0,95× sin
  significado). Cada prompt lleva ahora una sal por pasada.

### Medido

| Magnitud | Valor | Dónde |
| --- | --- | --- |
| Tests de integración contra motor real | **6 de 6** en 2,1 s | `backend-federation-real.md` |
| p50 por 16 tokens, `llama.cpp` real | **1 155,8 ms** | ídem |
| p50 por 16 tokens, motor en memoria | 18,3 ms | ídem |
| p95 bajo carga, plano de control (6 pares) | mediana **1,52×** a c32, rango 1,24–2,31× | `host-guarantee.md` |
| p95 bajo carga, motor real (4 pares) | mediana **2,47×** a c8, rango 0,97–2,84× | ídem |
| Tags en el remoto | **17 de 17** (+ `v1.3.0`) | `audit/push-2026-10-27.md` |

### Retirado

- **La promesa de «p95 ≤ 2× bajo carga del host».** No porque el número suba, sino porque seis
  pares intercalados muestran que el `2,31×` publicado era **una muestra alta de una distribución
  ruidosa** (rango 1,24–2,31×), y que el reparto de capas no podía ser la causa: el `bench` que
  produce esa tabla corre con `--compute-latency-ms 0`, es decir sin trabajo por capa. La
  afirmación que la sustituye, en `README.md` y `host-guarantee.md`, dice lo medido y con qué
  dispersión.

### No medido

- **`vLLM` y `MLC` reales.** No instalados; su contrato se sigue verificando contra servidores en
  proceso. Decisión en el ADR 0011 y en `backend-federation-real.md`.
- **Los tres nodos del plan.** Siguen sin acceso; `portability.md` deja el procedimiento exacto
  para perfilarlos.
- **Free-threading.** Sin `torch` para `3.14t` no hay nada que medir. ADR 0010.
- **QUIC.** Sin pila y sin dos máquinas con red con pérdida. ADR 0009.

### Verificado

- `just check` y `just audit` en verde; 0 hallazgos en `audit-residual`.

## [1.2.0] - 2026-10-23

Portabilidad y agnosticismo de hardware. El sistema deja de suponer GPU y pasa a describir
cualquier nodo con lo que mide de él.

### Añadido

- **`mesh-profiler::hal`**: `SiliconClass` (discreta, integrada, NPU, CPU) y
  `HardwareAbstraction`. La memoria de un acelerador con memoria exclusiva se usa entera; la de uno
  que comparte memoria con el sistema, a medias, porque reservarla completa es la forma más rápida
  de que el equipo empiece a paginar.
- **`mesh-profiler::detect_hal`**: traduce un perfil medido a la HAL. No vuelve a hablar con el
  driver: si lo hiciera habría dos respuestas posibles a la misma pregunta y un día no coincidirían.
- **`mesh-profiler::latency_predictor`**: TPOT estimado sin cargar el modelo, con el contexto como
  parámetro. Error máximo **14,8 %** frente al simulador por operador en los seis perfiles
  publicados; el detalle de qué demuestra esa cifra —y qué no— está en
  [`docs/portability-matrix.md`](docs/portability-matrix.md).
- **`mesh-profiler::silicon_blocks`**: simulador de operadores por recurso limitante (cómputo,
  memoria, lanzamiento), con precisión de pesos explícita.
- **`mesh-profiler::operator_split`**: reparto de operadores entre acelerador y CPU. **Resultado
  negativo documentado**: con anchos de banda realistas la política uniforme siempre gana, y el test
  que lo demuestra se queda en el repositorio.
- **`hecate.runtime.threading`**: comprueba **en ejecución** si el intérprete es *free-threaded*
  (`sysconfig` y `sys._is_gil_enabled`), no por el número de versión. Si no lo es, el banco de
  pruebas devuelve `measured=False` con el motivo en vez de un `1.0×` que parecería una medición.
- **`docs/portability-matrix.md`** (seis perfiles sintéticos), **`docs/hardware-agnosticism.md`** y
  **`docs/benchmarks/free-threading.md`**.

### Corregido

- El simulador contaba **un FLOP por parámetro** y estimaba el tráfico de memoria como un múltiplo
  de los FLOPs, lo que hacía que toda operación pareciera limitada por memoria. Corregido a 2
  FLOPs por parámetro y tráfico calculado aparte: los pesos se leen una vez por secuencia.
- El contraste entre predictor y simulador comparaba **prefill** contra **decode**. Ahora los dos
  modelan decode (un token por paso, con los pesos releídos), que es lo que mide el TPOT.

### No medido

- **Free-threading.** El intérprete de este equipo es CPython 3.14.6 estándar, con GIL
  (`Py_GIL_DISABLED` no declarado, `sys._is_gil_enabled()` → `True`). El coste secuencial sí se
  mide —47,72 ms para el trabajo de referencia—; la ganancia paralela no.
- **Los seis perfiles de la matriz.** Son sintéticos: las máquinas no son accesibles.

### Verificado

- `just check` y `just audit` en verde; 0 hallazgos en `audit-residual`.

## [1.1.0] - 2026-10-23

Cierre y auditoría final. No hay código nuevo: hay un balance que se puede comprobar.

### Añadido

- **`docs/benchmarks/final.md`**: tabla única con todo lo **medido** (17 filas), todo lo
  **predicho** (3) y todo lo **no medido** (9), cada uno con su motivo. La separación es el
  documento: mezclar las tres cosas es cómo se publican cifras que nadie puede reproducir.
- **`docs/hosting.md`**: estado del flag actualizado a esta release, con la razón de que la
  apelación la abra el titular y no el agente.

### Verificado

- `scripts/audit-residual.sh`, 10 detecciones: **ninguna con hallazgo**. 0 marcadores de deuda en
  código, 0 `unwrap()` en caminos calientes, 0 `#[allow]` sin justificar, 0 URLs a Codeberg, 0
  versiones desalineadas, 0 clases CSS huérfanas, 0 enlaces rotos, 0 documentos sin indexar y **0
  ADRs ausentes**: los ocho (0001–0008) existen.
- `just check` y `just audit` en verde.

### Lo que este cierre no hace

- **No reescribe las fases.** Los criterios incumplidos siguen incumplidos y con su motivo escrito:
  la garantía de latencia en `2,31×`, los tres perfiles sin medir, QUIC sin pila y `TensorRT-LLM`
  sin evaluar.
- **No apela el flag de GitHub.** Lo abre el titular de la cuenta.

## [1.0.0] - 2026-10-23

Primera release estable. El balance completo está en
[`docs/release-1.0.0.md`](docs/release-1.0.0.md); aquí va lo que cambia y lo que no.

### Añadido

- **`docs/release-1.0.0.md`**: tabla de cifras medidas por fase, el estado del selector por
  perfil, y la lista de lo que **no** se ha medido con el motivo de cada cosa.

### Lo que la release incluye

Ocho fases entregadas entre `v0.8.1` y `v0.14.0`: fuente única de métricas, guardián del host
cableado al bucle de servicio, reparto de capas por tiempo, un motor de inferencia por nodo,
tronco replicado con afinidad de sesión, fusión de adaptadores medida por tarea, crecimiento en
profundidad sin olvido y compresión de caché KV.

### Las dos cifras que no se cumplen

- **La garantía de latencia sigue en `2,31×`** frente al objetivo de `2×`. La causa raíz está
  documentada desde el ADR 0002: el guardián cede el nodo, pero el reparto de capas —que es lo que
  la latencia mide— cambia en la fase 1, y su mejora es **predicha**, no medida sobre dos máquinas.
- **Los tres perfiles de nodo siguen declarados**, no medidos: sin acceso de red a Geekom, T14 ni
  al ThinkPad antiguo.

### No medido

- Perfiles reales de los tres nodos; laboratorio Docker; OLMoE en contenedores; p50/p95 de QUIC;
  `vLLM`/`llama.cpp`/`MLC` reales; `TensorRT-LLM` frente a `vLLM`; calidad de generación con KV
  cuantizada; free-threading de Python (el intérprete es 3.14 estándar).

Cada fila tiene su motivo escrito en el documento de su fase. Ninguna se ha sustituido por una
estimación.

## [0.14.0] - 2026-10-23

Fase 6 del roadmap, **incompleta a propósito**: la compresión está y QUIC está bloqueado.

### Añadido

- **`mesh-worker-net/src/transport_quic.rs`**: la **política** de transporte —TCP, QUIC,
  QUIC+FEC— con umbrales con nombre y motivo, y `Transport::is_available()` para distinguir
  *recomendar* de *poder*. `TransportRecommendation::is_optimal()` devuelve `false` cuando la
  política pide QUIC y sólo hay TCP.
- **`python/hecate/kv/cachegen.py`**: empaquetado por bits con **condición de precisión** —el
  ancho de cada bloque nunca da un paso más grueso que `pico_global / 127`—, más
  `packed_kv.compression_ratio` calculado sobre el búfer real.
- **`docs/adr/0008-transport.md`** y **`docs/benchmarks/transport.md`**.

### Medido

- Compresión de la KV: **3,556×** en un vector continuo con picos y **4,741×** en uno disperso,
  con error relativo 0,0011 y 0,0021. Anchos por bloque `[5, 5, 8, 5]`: la compresión depende del
  contenido.
- La política de transporte, con 6 tests sobre pérdida, jitter y RTT sintéticos.

### No medido, y por qué

- **p50/p95 de QUIC frente a TCP.** Rust no trae QUIC en la biblioteca estándar: hace falta
  `quinn` o `s2n-quic` con su pila de TLS (~30 cajas transitivas). Eso es una decisión de
  arquitectura de dependencias, no un detalle de implementación, y no se toma dentro de una fase.
  **El criterio de la fase no se cumple**, y está marcado como tal en el roadmap.
- **El codificador aritmético de *CacheGen***: exige un modelo entrenado con pesos que este
  repositorio no tiene.

### Un error que los tests encontraron

La primera versión de la compresión recortaba bits **después** de cuantizar: un 127 en 4 bits se
relee como `-1`. Los valores salían con el signo cambiado. La condición de precisión lo hace
imposible. La versión rota pasaba el test de ratio y fallaba el de error; sin el segundo, el fallo
habría llegado con un número bonito de compresión.

## [0.13.0] - 2026-10-23

Fase 5 del roadmap: **crecer sin olvidar**, y el diseño salió de medir dos intentos que fallaban.

### Añadido

- **`python/hecate/growth/depth.py`**: apila una capa sobre un sustrato congelado con conexión
  residual, arranque en cero de la última capa y una capa oculta con `tanh`. Devuelve
  `GrowDepthReport` con el olvido y la ganancia, y `is_acceptable` puede devolver `False`.
- **`python/hecate/growth/compose.py`**: combina las **salidas** de varios especialistas con
  pesos proporcionales a `1/error` y un suelo del 5 %, para que un especialista malo no
  desaparezca y deje de poder medirse.
- **`tests/python/test_growth_depth.py`**: 9 tests, incluido un crecimiento deliberadamente malo
  que debe rechazarse.
- **`docs/adr/0007-growth.md`** y **`docs/benchmarks/growth.md`**.

### Medido

- Diseño final: **0,0 %** de olvido y **95,7 %** de mejora en la tarea nueva, entrenando 144
  parámetros.
- Composición de tres especialistas: error **1,054** frente al mejor aislado **1,110**.

### Los dos intentos que fallaron (y por qué están en el ADR)

| Diseño | Olvido medido |
| --- | --- |
| Capa apilada con el sustrato congelado | **118 %** |
| Residual con capa lineal | **73 %** |
| Residual + arranque en cero + `tanh` | **0,0 %** |

Congelar el sustrato no protegía la **composición**, y una corrección lineal no podía
**localizarse**. Sin medir los dos primeros, el tercero no habría existido.

### No medido

- **Un transformer real.** El experimento es un MLP de 8 dimensiones; la propiedad es la misma,
  el margen depende de la capacidad del sustrato congelado.
- **Tareas contradictorias.** No las resuelve ninguna arquitectura, y el módulo no lo pretende.

## [0.12.0] - 2026-10-23

Fase 4 del roadmap: **la fusión de adaptadores deja de aplicarse a ciegas**. El entrenamiento
LoRA ya existía; lo que faltaba era poder decir si una fusión ha empeorado el enjambre.

### Añadido

- **`python/hecate/telomerase/lora_train.py`**: entrenamiento con **parada temprana** sobre
  validación y restauración del mejor estado, no del último. Un adaptador sobreajustado tiene
  deltas ruidosos y al promediarlos el ruido se propaga a todos los nodos.
- **`python/hecate/telomerase/extract.py`** y **`apply.py`**: estado portable y aplicación
  **atómica** —se comprueban rangos y formas antes de copiar nada—, más `fold_into_base` para
  plegar el adaptador en los pesos cuando ya no hace falta deshacerlo.
- **`python/hecate/telomerase/merge.py`**: fusión de la **actualización efectiva** `Δ = (α/r)·BA`
  con SVD truncada al rango original, y `MergeReport`, que mide la degradación **por tarea**
  contra el modelo base. `MAX_DEGRADATION = 0,05`, `MIN_IMPROVEMENT = 0,02`.
- **`tests/python/test_telomerase_lora.py`**: 17 tests, incluidos los dos casos de fusión.
- **`docs/adr/0006-telomerase.md`** y **`docs/benchmarks/telomerase.md`**.

### Medido

- Entrenamiento: 12 épocas, mejor en la 6, **17,7 %** menos error de validación.
- Fusión de tareas **compatibles**: **0,0 %** de degradación y **44,5 %** de mejora en la mejor
  tarea. Criterio cumplido.
- Fusión de tareas **opuestas**: **87,6 %** de degradación en una de ellas. `is_acceptable` =
  `false`, y ese es el resultado más útil de la fase: antes se habría aplicado sin avisar.

### No medido

- **Calidad de generación de un modelo real.** El error cuadrático sobre tareas sintéticas mide
  si la salida se acerca al objetivo, no si el texto es mejor.
- **`split_merge` y `lot_merge`** no se implementan como estrategias separadas: sin un modelo de
  lenguaje real no hay forma de demostrar que baten al promedio, y añadir tres nombres para un
  resultado no es una mejora.
- **Reversibilidad del plegado**: no la hay, y por eso se hace al final.

## [0.11.0] - 2026-10-23

Fase 3 del roadmap: **el tráfico cero entre nodos deja de ser una afirmación y pasa a ser una
propiedad comprobada**. El planificador de expertos ya existía; lo que faltaba era lo que lo
hace servir.

### Añadido

- **`mesh-router/src/session_hash.rs`**: `SessionRouter` con *rendezvous hashing*. Quitar un
  nodo mueve **sólo sus sesiones**, no dos tercios como haría `hash % n`: en un enjambre que
  crece por diseño, esa diferencia es entre un cambio y una migración.
- **`mesh-worker-net/src/kv_cache.rs`**: cuantización simétrica por bloques de 32 valores con
  escala propia. **3,56×** de compresión contando la escala, medida sobre el búfer codificado.
- **`mesh-scheduler/src/moe_sharding.rs`**: auditoría del plan de expertos. Cuenta la cobertura
  por los expertos que los nodos **declaran**, no por el campo que el planificador rellena.
- **`crates/core/mesh-orchestrator/tests/zero_traffic.rs`**: las dos condiciones del tráfico
  cero, probadas por separado.
- **`docs/adr/0005-moe-sharding.md`** y **`docs/benchmarks/moe-sharding.md`**.

### Medido

- Afinidad de sesión sobre 300–500 sesiones: estable, y con disrupción mínima al cambiar la
  topología (el test compara el conjunto movido contra las sesiones del nodo retirado).
- Compresión de la caché KV: **3,56×** con error relativo del RMSE **< 1 %**.
- Tronco replicado en el plan de referencia sobre tres nodos heterogéneos.

### No medido

- **OLMoE en dos contenedores.** Sin Docker, sin pesos y sin dos máquinas no se puede cargar el
  modelo ni contar bytes en la red. Se verifica la propiedad que hace posible el cero, no el
  cero medido sobre un modelo real. Está escrito en el ADR y en el benchmark.
- **El efecto de la cuantización de la KV sobre la calidad de generación.** El error de
  reconstrucción es pequeño; su relación con la perplejidad depende del modelo.
- **El codificador aritmético de *CacheGen***: no se implementa, porque exige un modelo
  entrenado. Se documenta la ausencia en vez de etiquetar otra cosa con ese nombre.

## [0.10.0] - 2026-10-23

Fase 2 del roadmap: **el motor de inferencia se elige por nodo** y la decodificación
especulativa entra con la regla de muestreo correcta. No se reescribe ningún motor.

### Añadido

- **`mesh-worker-net/src/backend/`**: `InferenceBackend` con tres adaptadores reales
  —`LlamaCpp` (`POST /completion`), `Vllm` (`POST /v1/completions`), `Mlc`
  (`POST /v1/chat/completions`)— más `MockBackend` determinista. Comparten un cliente HTTP/1.1
  mínimo escrito sobre Tokio: para `POST` con JSON a `localhost` no hace falta traer `reqwest`
  y su pila de TLS.
- **`mesh-orchestrator/src/backend_selector.rs`**: elige motor por perfil medido —VRAM ≥ 12 GB
  → `vLLM`; VRAM > 0 → `llama.cpp`; sin VRAM con NPU → `MLC`; sin acelerador → `llama.cpp`— e
  informa de si el clúster es heterogéneo.
- **`mesh-orchestrator/src/speculative.rs`**: decodificación especulativa con **muestreo por
  rechazo** (`min(1, p/q)`), no «aceptar si coincide»: la segunda cambiaría la distribución de
  salida y el sistema generaría texto que ningún modelo produjo.
- **`hecate-node speculative`**: barrido reproducible de aceptación según diverge el borrador.
- **`docs/adr/0004-backend-federation.md`** y **`docs/benchmarks/backend-federation.md`**.

### Medido

- Aceptación especulativa en todo el barrido (5 000 rondas, `k = 4`): de **0,991** con el
  borrador casi idéntico a **0,646** con variación total 0,369. La tasa medida sigue a
  `Σ min(p, q)` con desviación máxima **0,009**, lo que valida el muestreo.
- Pipeline heterogéneo con tres motores distintos: funciona, y la mediana con federación no
  supera a la de `llama.cpp` en todos los nodos (A/B intercalado).
- Contrato de las tres rutas HTTP contra servidores en proceso.

### No medido

- **Los motores reales no están instalados.** Se verifica el cableado —ruta, cuerpo, respuesta,
  errores—, no la calidad ni el rendimiento del motor.
- **El coste por token de cada motor es declarado**, del orden de magnitud publicado.
- **La ganancia de latencia de la decodificación especulativa es predicha** a partir de
  `tokens_per_pass`; sin dos modelos cargados no se puede cronometrar.
- **El cliente HTTP no habla TLS**: un motor remoto tras TLS necesita otro transporte.

## [0.9.0] - 2026-10-23

Fase 1 del roadmap: **el reparto de capas deja de ignorar la heterogeneidad**. No se añade
ningún motor nuevo; se corrige el criterio con el que se decide qué nodo ejecuta qué.

### Añadido

- **`mesh-scheduler/src/halda.rs`**: `assign_layers_halda` reparte por **tiempo** en lugar de
  por capacidad, `L_i = T · (1/c_i) / Σ(1/c_j)`. Es el óptimo de `min max_i (L_i · c_i)`, así
  que el TPOT del pipeline —que fija su etapa más lenta— nunca empeora respecto al reparto
  uniforme. `uniform_plan` existe para poder comparar: un planificador sin línea base se
  compara consigo mismo y siempre gana.
- **`hecate-node halda`**: comparación A/B **intercalada** entre los dos planificadores, con
  `--compute-latency-ms`, `--jitter-ms` y `--rounds`. La salida etiqueta el TPOT como
  predicción en el propio JSON.
- **`docs/adr/0003-halda-scheduling.md`** y **`docs/benchmarks/halda.md`**.
- **Tres topologías de ejemplo**: `examples/halda-homogeneous.json`,
  `examples/halda-gpu-cpu.json`, `examples/halda-heterogeneous.json`.
- **`HaldaOptions::compute_latency_ms`** y `ms_per_layer_with`: el coste de referencia por capa
  es configurable, para poder barrer hardware sin tocar el código.

### Medido

- TPOT **predicho** con el mismo modelo de coste para los dos planificadores, mediana de nueve
  rondas intercaladas: homogéneo **1,00×** (plan idéntico), GPU+CPU **6,97×**, heterogéneo
  **9,77×**.
- Tiempo de planificación **medido**: 0,6–0,9 µs.
- Dos tests de propiedades sobre conjuntos aleatorios de hasta cinco nodos: cobertura completa
  sin solapes, memoria respetada, y **Halda nunca peor que uniforme**.

### No medido

- **El TPOT real.** No hay dos máquinas accesibles; `docs/benchmarks/halda.md` separa en una
  tabla qué es medición y qué es predicción, y la salida del CLI repite la etiqueta.
- **La dispersión de red por nodo.** `--jitter-ms` es un valor declarado, no un RTT medido.
- **El disco** del objetivo original no entra en el modelo de coste: el reparto es de capas
  residentes, no de *streaming*.

## [0.8.2] - 2026-10-23

Dos trabajos en una entrada: se cierra la deuda residual que el audit había inventariado y se
prepara el terreno del roadmap. **No hay funcionalidad nueva**; lo que cambia es que lo que ya
estaba escrito se cumple, y que las cifras del proyecto tienen una sola fuente.

### Corregido

- **El guardián del host no estaba cableado al bucle de servicio (R1, crítico).** Era el fallo
  más caro del repositorio: existían los umbrales, el ADR 0002, la histéresis y sus tests, y
  nada de eso llegaba al nodo. `HostResourceGuard::enforce` sólo se invocaba desde el
  subcomando `hecate-node guard`, que **simula** la carga; el bucle real no preguntaba nada, así
  que un equipo al 100 % de CPU seguía aceptando trabajo. Ahora:
  - `mesh-worker-net` gana una `ServiceGate` que el bucle de conexión consulta **antes** de
    tocar el plano de datos. `Health` y `Describe` siguen respondiendo para que el orquestador
    distinga «pausado» de «caído», y el rechazo viaja con el motivo medido
    (`nodo pausado: cede el host a su usuario (cpu del sistema 0.91)`).
  - `mesh-orchestrator` gana `GuardSupervisor`, que ejecuta la política contra un worker real
    con la fuente de métricas **inyectada** —para poder probarla sin saturar la máquina— y
    `PauseOnlyWorker`, que implementa lo que de verdad está implementado (la pausa) y **no
    finge** degradar a un modelo que el plano de datos todavía no sabe recargar.
  - `hecate-node serve` arranca el supervisor en su propia tarea, perfila el nodo con la suite
    rápida y evalúa cada segundo. Opciones nuevas: `--guard-interval-ms` y `--no-guard`.
- **21 `#[allow]` redundantes (R2).** Permitían lints que el `Cargo.toml` del workspace ya
  permitía para todo el árbol: no cambiaban nada y aparentaban excepciones deliberadas. Se han
  borrado. `scripts/audit-allows.py`, en `just lint` y en `just audit`, impide que vuelvan.
- **El índice para LLM enumeraba 18 de 34 documentos (R6).** Los 16 restantes sólo los encontraba quien
   ya sabía que existían, que es lo contrario de lo que sirve un índice. Todos indexados.
- **El README no decía qué quedaba por hacer.** Su §10 era un plan de cuatro semanas entero en
  ✅, sin ninguna referencia a lo que falta. Ahora enlaza a `docs/roadmap.md` y a la deuda
  inventariada.

### Añadido

- **[`docs/roadmap.md`](docs/roadmap.md)**: fuente de verdad de la numeración. Recalibra las
  fases del roadmap a la realidad del repositorio, que arrancó en `v0.8.0` y no en `v0.7.1`, y
  por eso corre las versiones una posición. Estado: **1 de 8 fases ejecutadas**; siguiente
  versión, **`0.9.0`**.
- **`scripts/audit-residual.sh`** y la receta `just audit-residual`: diez detecciones de deuda
  residual. Es un **inventario**, no una compuerta: siempre sale con 0. Las siete primeras
  buscan fallos que ya han ocurrido en este proyecto al menos una vez.
- **`scripts/audit-allows.py`**: falla si un `#[allow]` es redundante o no está justificado.
- **La comprobación de clases CSS cubre las dos direcciones.** Antes la dirección CSS→marcado
   se informaba sin fallar, porque el detector confundía un `url()` con un selector: el SVG en
   línea del fondo lleva `http://www.w3.org/2000/svg` y producía los «huérfanos» `.w3` y `.org`,
   que no son clases de nadie. Ahora se descartan comentarios, cadenas y URLs (en ese orden: el
   `url()` del data-URI contiene otro `url()`), se lee también el JavaScript de la página —donde
   viven `is-active` y `terminal__cursor`— y las dos direcciones son compuerta. **No había
   ninguna regla CSS muerta**: el hallazgo R5 eran cinco nombres, de los que dos eran artefactos
   del detector y dos los usa el guion.
- **`docs/audit/estado-2026-10-23.md`** y **`docs/audit/residual-2026-10-23.md`**: estado real
  del repositorio antes de tocar nada, e inventario clasificado por severidad con la evidencia
  de cada hallazgo.
- **`next_version` en `examples/metrics.json`**, generado por `scripts/count-tests.sh` y
  verificado contra la fila «Siguiente versión» de `docs/roadmap.md`.

### Medido

- `just check` y `just audit` en verde con el árbol en `0.8.2`.
- **453 tests de Rust** y **150 de Python**, **21 pasos** de verificación, **8 crates** del
  plano de control, **34 documentos**.
- El auditor de `#[allow]` revisa **53 anotaciones**: ninguna redundante, tres justificadas con
  comentario y el resto en contexto de test.
- Cuatro tests nuevos cubren la cadena de R1: métrica saturada → guardián → compuerta → socket
  real. Uno de ellos recorre el camino completo y comprueba que el cliente recibe el rechazo.

### No medido

- **El laboratorio Docker sigue sin ejecutarse (R3).** Recomprobado el 2026-10-23: no hay
  Docker ni servicios de Docker en la máquina. Se documenta, no se inventa.
- **Los tres nodos siguen sin perfilar (R4).** Sin acceso de red a Geekom, T14 ni al ThinkPad
  antiguo; las filas siguen marcadas como **declaradas** en `docs/portability.md`.
- **El guardián no mejora la latencia.** La garantía sigue en **2,31×** frente al objetivo de
  2×. R1 hace que la política **se aplique**; no cambia el reparto de capas, que es lo que la
  latencia mide. La causa raíz está en el planificador, y eso es la fase 1.

## [0.8.1] - 2026-10-23

Fase 0 del roadmap: **cerrar la deriva de números antes de añadir cualquier capacidad**. No
hay funcionalidad nueva; hay una fuente única de verdad y dos comprobaciones que impiden que
la deriva vuelva.

### Añadido

- **`examples/metrics.json`**: la fuente única de los números del proyecto (versión, tests de
  Rust y de Python, pasos de verificación, documentos, crates del plano de control). La genera
  `scripts/count-tests.sh` contando con las herramientas que los producen —`cargo test --list`,
  `pytest --collect-only`, las invocaciones de `section` de `verify.sh`—, no leyéndolos de
  ningún sitio.
- **`scripts/check_metrics.py`** (paso 18 de `verify.sh`): falla si la documentación
   se desvían del JSON. Re-deriva además lo que se
   puede leer del árbol, para que un JSON escrito a mano tampoco cuele.
- **`scripts/sync_metrics.py`** (`just sync-metrics`): el otro lado del verificador, con el que
  **comparte la tabla de reglas**. Al no estar escritos por separado, no pueden discrepar —que
  es el fallo clásico de tener un sincronizador y un verificador independientes.
- **La comprobación de clases CSS** (paso 19): detecta clases usadas en el marcado sin ninguna
   regla CSS. La dirección contraria (CSS sin uso) se informa pero no falla, porque hay clases
   que sólo aplica JavaScript.
- Variables CSS `--figure-tracking` y `--figure-color`, y la regla `.figure--md` que faltaba.
- `check_versions.py` ampliado de cuatro a **ocho** titulares: añade `examples/metrics.json`
   (el eslabón que propaga la cifra)
   y comprueba que la documentación del repositorio muestra la versión.

### Corregido

- **Deriva de cifras.** La documentación de estado declaraba `0.6.0` y `404 rust, 128 python`;
   `README.md`, `0.6.0`; los documentos de estado, `v0.7.0` con `414`/`139`; y el propio README arrastraba
   documentos, que es exactamente por lo que derivaban.
   «10 pasos» de `verify.sh` en un ejemplo. Todos esos números **se escribían a mano** en varios
- **`.figure--md` se usaba en el HTML y no tenía regla**: el navegador aplicaba el tamaño por
  defecto y los bloques de las tablas se veían más pequeños de lo diseñado, sin ningún error.
- **Cinco clases SVG sin estilo ni script** (`growth__lane`, `growth__chain`, `growth__badges`,
  `growth__links`, `growth__nodes`): marcado muerto. `growth.js` direcciona esos grupos por
  `id`, así que las clases se han retirado en lugar de inventarles una regla vacía.

### Medido

- Recuento real: **437 tests de Rust**, **150 de Python**, **21 pasos** de verificación,
  **32 documentos**, **8 crates** del plano de control. Todo sale de `examples/metrics.json`.
- `verify.sh` pasa de 19 a **21 pasos**; los dos nuevos se han comprobado haciendo fallar el
  árbol a propósito antes de arreglarlo.

### No medido

- Nada de este release es una mejora de rendimiento, y no se presenta como tal: es corrección
  estructural. No hay benchmark nuevo porque no hay nada que medir.

### Notas

- El roadmap de este prompt partía de `v0.7.0` con 414+139 tests y 17 pasos. El repositorio ya
  estaba en `v0.8.0` con 437+150 y 19 pasos, así que el parche es **0.8.1**, no `0.7.1`, y los
  recuentos son los medidos, no los del enunciado.

## [0.8.0] - 2026-10-23

Fase de política y validación. **Dos decisiones que cambian lo que HECATE decide** —van con
ADR, porque la regla del proyecto es que ninguna política se cambia sin uno— y un laboratorio
de comportamiento que esta máquina no ha podido ejecutar. Lo que no se midió se declara, no se
estima.

### Añadido

- **ADR 0001 · ratio de aceleración** (`docs/adr/0001-acceleration-ratio.md`). El ratio deja de
  responder «cuánto más rápido que una CPU» —donde `1.0` significaba «igual que la referencia»,
  que tenía GPU— y pasa a responder «qué fracción de la aceleración de la referencia tiene este
  nodo»: `1.0` con GPU, `0.70` con NPU, `0.35` sin acelerador. Cada cuantización declara la
  aceleración que exige (`fp16` 0.90, `int8` 0.50, `int4` y ternario 0.00) y el selector
  descarta con un motivo nuevo, `NeedsAcceleration`, en la misma lista que ya explicaba los
  descartes por memoria, latencia y precisión.
- **ADR 0002 · garantía de host** (`docs/adr/0002-host-guarantee.md`). `HostMetrics` gana
  `process_cpu` y `process_ram`, y la política pasa a distinguir «el usuario está trabajando» de
  «yo estoy estorbando». Pausa con CPU del sistema > 0.85 o memoria > 0.90; degrada con CPU del
  sistema > 0.70, memoria > 0.80 o CPU de este proceso > 0.60.
- `scripts/emit_acceleration_fixture.py` y `tests/fixtures/acceleration-parity.json`: la
  política de aceleración se congela en un fixture y se comprueba desde los dos planos.
- **Laboratorio Docker** (`docker/`): cinco servicios —dos planos de datos, dos de control y un
  llama.cpp con Qwen2.5-0.5B-Instruct—, subred fija, `netem` de 5 ms y 0,1 % de pérdida, y
  `test-failover.sh` con siete pasos que sale con 0 sólo si pasan todos. Incluye
  `Dockerfile.slm` con verificación opcional por `sha256` del modelo.
- `scripts/check_docker_lab.py`: coherencia estática del laboratorio sin Docker —sintaxis de los
  scripts, estructura del compose, servicios que los scripts esperan, puertos sólo en loopback y
  `.dockerignore`—. Forma parte de `just check` y de `verify.sh`.
- `docs/hosting.md` gana una **lista de comprobación de publicación** de once pasos, con el
  comando y el criterio de cada uno.
- 23 tests nuevos: 14 en Rust (ratio, techo de cuantización, guardián dual, paridad) y 9 en
  Python (fixture, reparto por clase, propiedades del ratio).

### Corregido

- **Un nodo con 64 GB de RAM y sin GPU recibía `fp16`**, la misma variante que una máquina con
  dos RTX 3080. Caber no es servir: el nodo puede ejecutarla, pero es la peor forma de gastarlo.
  Ahora recibe `int4`, el ThinkPad con NPU recibe `int8` y el Geekom conserva `fp16`.
- **El guardián no veía el acaparamiento propio.** Medía la CPU del sistema, que en 16 hilos es
  una media: la IA local podía clavar un núcleo entero y la política decía `Continue`. Ahora la
  señal de proceso lo detecta y el motivo del descarte lo nombra.
- **El estado del guardián era incoherente entre sus dos ramas.** Sólo la rama que delega en
  `evaluate` actualizaba `throttled` y `paused`; la de histéresis no. Tras una pausa decidida
  por histéresis, `paused` seguía en `false` y la recuperación usaba el escalón de degradación
  (0.60) en vez del de pausa (0.75). El comportamiento dependía de por dónde había pasado la
  máquina. Ahora el estado se actualiza siempre.
- Un test del guardián codificaba una casualidad: comprobaba la recuperación al 65 % de carga,
  que con el umbral del 70 % no es una banda degradable, y pasaba sólo por el estado
  incoherente anterior. Se corrigió el dato del test, no el umbral.

### Medido

- **Ratio de aceleración**: Geekom `1.00`, T14 con NPU `0.70`, nodos CPU-only `0.35`. Paridad
  Rust↔Python exacta en el ratio y con épsilon `1e-12` en la ganancia por VRAM.
- **Reparto por clase de máquina**, con el objetivo de precisión: Geekom `ncm-chat-fp16`,
  T14 `ncm-chat-int8`, nodo de 64 GB sin GPU `ncm-chat-int4`, portátil de 4 GB
  `ncm-chat-ternary`. `python scripts/simulate_portability.py` pasa de «dos nodos reciben la
  misma variante» a «3 de 3 distintas».

### No medido

- **La garantía de latencia sigue en 2,31×** frente al objetivo de 2×. La re-medición posterior
  al ADR 0002 dio cocientes por debajo de 1, y **no se usa**: las dos ventanas tenían el host al
  59 % y al 56 %, es decir, midieron lo mismo, y los números absolutos empeoraron en todo
  (p95 a c32 de 3,86 ms a 8,26 ms con la misma política de servicio). Está documentado en
  `docs/benchmarks/host-guarantee.md` con el motivo.
- **Causa raíz del 2,31×, ahora enunciada**: `HostResourceGuard::enforce` tiene un solo punto de
  llamada en producción —el subcomando `guard`, que simula— y `HostSampler` no se instancia en
  el nodo. Ninguna política de cesión se aplicaba al servicio. Ajustar umbrales no podía mover
  la latencia, y por eso no se ha ajustado ninguno más. Falta el cableado: telemetría que
  aplique la decisión al worker vivo y un bucle de servicio que la respete.
- **El laboratorio Docker no se ha ejecutado nunca.** Esta máquina no tiene Docker (se
  desinstaló en una fase anterior junto con WSL). Lo único verificado es su coherencia estática;
  no hay ninguna cifra de latencia, throughput ni tiempo de arranque del laboratorio. Qué está
  verificado y con qué método está en `docs/benchmarks/docker-lab.md`.
- **El modelo Qwen2.5-0.5B no se ha arrancado** en el contenedor: requiere Docker.

### Notas

- El test de regresión que pedía el enunciado con el nombre
  `no_gpu_node_gets_smaller_variant_than_gpu_node` se escribió como
  `a_gpu_node_never_gets_a_less_precise_variant_than_a_cpu_node`. La lectura literal del primero
  afirma lo contrario de lo que decide el ADR 0001 —un test que documenta la política al revés
  es peor que ninguno— y la reconciliación está anotada en el ADR, no corregida en silencio.
- `git grep -rn "codeberg\."` devuelve **cero**: no queda ninguna URL a Codeberg en el
  repositorio. La única forja es GitHub, y el nombre canónico es `github.com/PABLO-BOLADO/HECATE`.

## [0.7.0] - 2026-10-22

Fase de endurecimiento y medición. **No se añade ninguna capacidad de IA.** Se cierran deudas
de la fase 6, se verifica con propiedades invariantes y se documenta lo que no se pudo medir.

### Corregido

- **Un nodo sin GPU dedicada sólo podía ejecutar ternario.** its trataba min_vram_gb como
  requisito de VRAM, así que un portátil con gpu_vram_gb = 0.0 rechazaba int8, int4 y fp16
  aunque tuviera 48 GB de RAM libre. Ahora, sin acelerador, el mínimo se compara contra la RAM.
- **La huella declarada ignoraba las escalas de grupo.**
esident_gb cuenta sólo los códigos;
  cada grupo de 32 pesos lleva además una escala f32. La variante int4 declaraba 1,75 GB y
  ocupa 2,19 GB (**+25 %**); la ternaria declaraba 0,30 GB y ocupa 0,45 GB (**+50 %**). Como
  its decidía con esa cifra, un nodo con 2,3 GB de VRAM aceptaba int4 y se quedaba sin
  memoria al cargarla. its usa ahora storage_gb;
esident_gb se conserva como densidad
  de información para comparar variantes.
- Cinco hallazgos de
uff --select ALL corregidos en el código (no suprimidos):  ry/except
  dentro de un bucle, docstring no imperativo, import local, anotación numérica redundante y
  aserción compuesta.

### Añadido

- ench --compute-latency-ms N: latencia de cómputo inyectada en el plano de datos simulado.
  Sin ella el mock responde en microsegundos y el benchmark mide TCP, no el camino caliente.
- Pruebas basadas en propiedades: proptest (8 propiedades de scheduler y router) y
  hypothesis (9 propiedades de cuantización). Encontraron los dos defectos de huella
  descritos arriba y dos invariantes mal planteadas en los propios tests.
- Fuzz determinista de 60 s sobre framing y bucle de conexión (just fuzz): 2,3 millones de
  casos de bytes basura y 10 500 conexiones sin pánico ni bloqueo.
- just pedantic: clippy::pedantic con la lista de excepciones justificada una a una en
  Cargo.toml. Fuera de esa lista no queda ni un aviso.
- just check incluye ahora la comprobación de enlaces internos, sin red.
- docs/portability.md, scripts/simulate_portability.py, scripts/compare_footprint.py.
- docs/benchmarks/methodology.md reescrito: qué se mide, con qué, cuántas veces y **qué no**.

### Medido

Con el binario de release, en el equipo de docs/benchmarks/hardware-real.md.

- **A/B de las optimizaciones de la fase 6, con 5 ms de cómputo inyectado y mediciones
  intercaladas** (5 pares A/B a concurrencia 32): sin optimizar **613,8 rps**, optimizado
  **614,2 rps**. Diferencia **+0,07 %**, dentro del ruido. Conclusión: el cerrojo no está
  contendido; las optimizaciones se mantienen por corrección estructural, no por rendimiento.
- Lección metodológica: la comparación secuencial de la fase 6 («681 → 627 rps») medía deriva
  térmica del equipo, no el cambio. Intercalar A/B eliminó la diferencia.
- Pipeline con 5 ms por fragmento: p50 ≈ 49,9 ms, ~615 rps a concurrencia 32, 0 errores.
- Fuzz: 2,3 M casos de framing, 10 500 conexiones basura, el worker sigue sirviendo.

### No medido (y por qué)

- **Los tres nodos del plan siguen sin perfilar**: no hay acceso de red a Geekom, T14 ni el
  ThinkPad antiguo. Sus perfiles son **declarados**, no medidos, y así están marcados en
   docs/portability.md.
- La garantía del 30 % de CPU/RAM sólo está verificada en este equipo.
- La garantía de latencia bajo carga **sigue sin cumplirse** (2,31× frente a 2×); no se ha
  retocado el umbral para que pasara.

### Defectos conocidos abiertos

- **El selector no penaliza la falta de acelerador.** cceleration_ratio vale 1,0 sin GPU y
  el dispositivo de referencia del catálogo sí tiene acelerador, así que un nodo de 64 GB sin
  GPU recibe la misma variante (p16) que uno con dos RTX 3080. Cambia las decisiones de
  todas las máquinas: merece un ADR, no un parche al final de esta fase.

### Cambiado

- **El repositorio canónico pasa a la organización `PABLO-BOLADO`.** La cuenta personal
  `PABLO-BOLADO` quedó marcada (*flagged*) por el antispam de GitHub y devuelve `404` a
  cualquier visitante sin sesión, aunque el dueño lo vea público. El repositorio se replicó en
  `github.com/PABLO-BOLADO/HECATE` con los 24 commits y las etiquetas `v0.3.0`–`v0.6.0`, y todas
   las URL publicadas —`Cargo.toml`, `pyproject.toml`,
   `CITATION.cff`— apuntan ya al owner nuevo.
- **Se retira Codeberg de la estrategia de alojamiento.** Nunca se usó: no había cuenta ni
  remoto. La propuesta de `docs/hosting.md` de la 0.6.0 se sustituye por la migración a la
  organización, y los metadatos dejan de anunciar un espejo que no existía.

### Conocido y no bloqueante

- **La visibilidad anónima sigue devolviendo `404`.** GitHub rechazó la transferencia del
  repositorio (`422 · Repository transfers not available for this account`), así que el
  contenido se replicó con `git push` en un repositorio nuevo de la organización. Aun así,
  `github.com/PABLO-BOLADO/HECATE` y la propia página de la organización devuelven `404` a
  visitantes sin sesión, mientras la API los describe como públicos: la marca que afecta a la
  cuenta viaja también a su namespace. **Con sesión iniciada todo funciona** —crear
  repositorios, `push`, etiquetas, issues—, así que no bloquea el desarrollo; solo limita la
  audiencia. Para recuperar esa visibilidad hay que apelar en
  `Account Questions → Appeal a flagged account`. El detalle y las comprobaciones están en
  `docs/hosting.md`.

## [0.6.0] - 2026-10-22

Fase de consolidación: **no se añade ninguna capacidad de IA**. Se formaliza el control de
versiones, se limpia el camino caliente y se prepara el repositorio para ser descubrible.

### Añadido

- `justfile` como superficie única de tareas (`just check`, `just audit`, `just doctor`).
  Se escribe para PowerShell y sh, porque en Windows no hay `sh` en el PATH.
- `CONTRIBUTING.md`: política de ramas, Conventional Commits y flujo de PR.
- `docs/scm.md`: segmentación `crates/core` / `crates/experimental` y criterios de promoción.
- `docs/performance/hot-paths.md`: inventario de caminos calientes y justificación de cada
  cerrojo que se conserva.
- `docs/hosting.md`: estrategia de alojamiento con Codeberg como fuente canónica.
- `CITATION.cff` para visibilidad y citación.
- `scripts/check_versions.py` y `scripts/check-scaffolding.sh`.
- `crates/experimental/` como destino documentado de los crates no promovidos.
- `bench` y `profile` se niegan a ejecutarse desde un binario de debug (`--allow-debug`
  lo permite explícitamente).

### Cambiado

- **Estructura del workspace**: los ocho crates se mueven a `crates/core/` con `git mv`,
  conservando su historial.
- **Versión única**: `pyproject.toml` deja de declarar la versión y la lee de `Cargo.toml`
  con la fuente `regex` de hatchling (el equivalente a `version-source` de maturin). Se
  descarta maturin porque no hay extensiones PyO3: el plano de datos es Python puro.
- **`mesh-proto/build.rs`** busca `proto/hecate.proto` subiendo directorios en vez de
  subir un número fijo de niveles; antes, mover el crate rompía la compilación.
- **Hot path de reenvío**: `d_model` ya no coge cerrojo exclusivo en cada petición y la
  traza del encabezado se mueve en lugar de clonarse.
- **Canales gRPC** de `DataPlane` y `Telomerase`: `Mutex` → `RwLock` con camino rápido de
  lectura compartida.
- `.gitattributes` corregido: sus reglas de `linguist-generated` apuntaban a una ruta que
  ya no existe desde que el paquete vive en `python/hecate/`.

### Corregido

- El `HostResourceGuard` podía dejar un worker en `Paused` indefinidamente (ver 0.5.1).

### Medido

- Pipeline de 3 nodos: p50 0,39 / 0,89 / 2,68 ms a concurrencia 1 / 8 / 32; sin errores.
- Huella del plano de control: CPU p50 8,1 % del equipo, RAM 0,02 %.
- **La garantía de latencia bajo carga del host no se cumple**: 2,31× a concurrencia 32
  frente al objetivo de 2×. Documentado en `docs/benchmarks/host-guarantee.md`.
- Las optimizaciones del camino caliente **no muestran mejora medible** en el benchmark
  con plano de datos simulado (las diferencias caen dentro del ruido). Se mantienen por
  corrección estructural, no por un número.

## [0.5.1] - 2026-10-22

Auditoría de fiabilidad. Sólo correcciones; ninguna función nueva.

### Corregido

- **Fuga de conexiones** en `Worker::serve_with_shutdown`: cada conexión se lanzaba con
  `tokio::spawn` y el `JoinHandle` se descartaba, así que al detener el worker los sockets
  seguían abiertos, el cliente no recibía EOF y el `Arc<WorkerState>` no se liberaba
  mientras el log decía «worker detenido». Ahora se rastrean en un `JoinSet` y se abortan
  con `shutdown().await`.
- **`Paused` permanente**: la salida de la pausa usaba el umbral de degradación menos el
  margen (0,60) en vez del de pausa menos el margen (0,82), y como un worker pausado no
  expone variante activa, `enforce` lo volvía a pausar. Un host estabilizado al 65 % dejaba
  la IA detenida indefinidamente.
- **Protocolo sin autenticación**: cualquiera con acceso al puerto podía leer la topología
  (`Describe`) y consumir cómputo (`Forward`). Se añade un token de enjambre por trama,
  con comparación en tiempo constante y rechazo que no filtra metadatos.
- **`DeviceAwareModelZoo.load_variant`** no comprobaba el catálogo y construía un módulo a
  partir de metadatos sin validar; ahora falla con un mensaje que lista las variantes
  disponibles.

### Añadido

- `docs/audit/` (concurrencia, cuantización, seguridad de red), `docs/incidents/git-authorship.md`
  y `docs/benchmarks/hardware-real.md` + `host-guarantee.md`.
- Fixture de paridad de cuantización Rust↔Python y comprobación de deriva en `verify.sh`.

## [0.5.0] - 2026-10-22

### Añadido

- `mesh-profiler`: perfilado real del nodo (GFLOPS, ancho de banda, disco, red) con
  procedencia declarada por campo y clasificación en tiers.
- `mesh-scheduler`: model zoo con catálogo versionado y selector device-aware.
- `mesh-orchestrator::host_guard`: cesión de recursos al host con histéresis, degradación
  escalonada y pausa.
- `hecate-node zoo` y `hecate-node guard`.

## [0.4.0] - 2026-10-21

### Añadido

- Transporte con pool de pares y `TCP_NODELAY`.
- Partición de grano fino (cabezas de atención y sub-bloques FFN).
- Reparto de expertos MoE con el tronco replicado.
- Crecimiento modular del clúster y JWPL (JEV).

## [0.3.0] - 2026-10-20

### Añadido

- Telomerasa: expansión por LoRA y fusión federada de adaptadores.
- Crecimiento coordinado con la ronda de telomerasa en el orquestador.
- Documentación de arquitectura, protocolo de crecimiento y enrutamiento.

## [0.2.0] - 2026-10-19

### Añadido

- Enrutamiento multi-modelo, failover por réplicas y ciclo de vida de nodos.
- Layout del enjambre y `plan_swarm`.

## [0.1.0] - 2026-10-18

### Añadido

- Arquitectura híbrida Rust + Tokio / Python + PyTorch sobre gRPC.
- Estructura inicial del repositorio con verificación local.
