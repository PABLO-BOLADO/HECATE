# Every cell of a machine, with one command

A machine is not one cell. It may have an accelerator, a processor and a neural processor, room
for a text model on each, a vision model, a model behind a handler; and, while a tissue has few
machines, cells whose model is reached over a network. `hecate-node up --cells <file>` starts all
of them, one after the other, as one tissue.

```sh
hecate-node up --cells cells.json --models-dir <dir> --engine <llama-server> --token "$TOKEN"
```

## The file

```json
{
  "cells": [
    { "name": "text", "up": ["--model", "qwen2.5-3b-instruct", "--role", "multipotential"] },
    { "name": "npu",  "up": ["--cell", "npu", "--model", "/models/ov/phi-3.5-mini-instruct-int4-cw-ov"] },
    { "name": "far",  "up": ["--cell", "remote",
                             "--backend-endpoint", "https://api.example.com/v1",
                             "--backend-model", "some-model",
                             "--backend-key-env", "EXAMPLE_API_KEY"] }
  ]
}
```

Each cell has a `name` and, in `up`, what `hecate-node up` would be given for it, as it would be
typed. [`examples/cells.example.json`](../../examples/cells.example.json) is a longer one.

## A specialist says what its niche covers

A cell that declares `--role specialist:<niche>` can add `--niche-covers "<words>"`: what the
niche covers, in its own words. A question that uses two of those words is taken for that niche.
The specialist is always asked such a question; it is left alone with it once enough of its
answers to that kind of question were checked against a reference, and until then other cells
propose beside it.

A specialist whose cell was **taught facts** adds `--taught-questions <file>`: the questions it
was taught with, as a JSON list. A cell taught a fact with one question says it to that question
and to no other wording, so when another cell needs the fact for a sum this node puts to its
cell the taught question the question asks again, word for word. The file stays in this node:
nothing publishes it. Without it the specialist answers the questions of its niche and hands
nothing to other cells.

## A cell that stops in the middle of its answer

A node that reads an answer as it is written waits for it until the timeout of the whole
answer. `--stream-idle-seconds <s>` adds a second limit: once the first piece has arrived, a
writer that says nothing for that many seconds is taken for lost and the answer ends as an
error. The silence before the first piece is not counted (an engine reads its prompt, or
waits its turn), and the timeout of the whole answer stays what it was. There is no limit
unless the option is given: nothing has measured yet how long a well engine can be silent on
a machine short of memory, so choose the number with room.

## A remote service that is busy

A cell that is a model behind a service of another party can be told to wait: 429 when it
is asked faster than its plan allows, 503 or 529 when the service cannot serve for a
moment. The node's client sends the same request again by itself: after the seconds the
service gives in `Retry-After`, or else after 1, 2 and 4 s, three times at most and never
past the timeout of the cell. The requests sent at once wait for the same moment and are
sent a little apart after it. If the service is still busy after that, the cell has failed
that request and the tissue asks another cell at once; the cell says it was busy
(`error.kind = "busy"`), which is not counted as a failure of a cell that broke: it is left
alone for a second, then two, four and so on up to half a minute while it goes on saying
so, and asked as before from its first answer; `/health` lists it under `peers_degraded`
while it is left alone. A service that asks
to be left alone for longer than the timeout of the cell is left alone for what it says, a
minute at most: the requests of that time fail at once, without being sent. There is
nothing to set: it holds for any such service.

A model that thinks before it answers can spend the whole room it is given (`max_tokens`)
and write nothing. The cell says so ("the model used its N tokens and did not answer"); the
task goes to another cell, and the cell is not set aside for it as a cell that cannot be
reached is. A cell that gives nothing but such answers, six in a row with the default
threshold (twice `--peer-failure-threshold`), is left alone for half a minute and then asked
again; `/health` lists it under `peers_degraded`. If it happens often, the room is too small
for that model.

## What the command adds

| what | given when the file does not say |
| --- | --- |
| `--node-id` | the cell's `name` |
| `--ingress` | a door of its own: `0.0.0.0:8080` for the first cell, `8081` for the second, … |
| `--listen` | `127.0.0.1:17010`, `17011`, … |
| `--ingress-seed` | for every cell but the first, the door of the first: the cells are one tissue |

What is typed after `--cells <file>` goes to every cell: the token of the tissue, the engine, the
directory of the models. What the file says for a cell wins over both.

The cells are started **one after the other**: each reads how much memory is free before it
places its model, and two starting at once would both count the same memory. A cell that does not
start is said and the others go on. `Ctrl-C` stops them all, with their engines.

## Adding a cell and taking one out while the tissue runs

A tissue is not stopped to change its cells.

```text
hecate-node up --cells cells.json --without coder     # the tissue, without one of its cells
hecate-node up --cells cells.json --only coder        # later: that cell is added to it
hecate-node leave --node http://127.0.0.1:8087        # a cell is told to leave
```

`--only a,b` starts the cells of the file with those names and `--without a,b` every cell but
those. A cell has the same door and ports as when the whole file is started, and is told where
the first cell is: started later, it finds the tissue and is asked from then on, at any door.
On another machine a cell is added the same way any cell is started: `hecate-node up` with
`--ingress-seed` and the address of any cell of the tissue.

`hecate-node leave` tells one cell to go. It says so to every cell it knows, which stop asking
it at once, and stops with its engine. A cell that is stopped without a word (a crash, a cable)
is found out: after three questions that failed against it, it is asked last, as before; and
when it has not been heard of for a minute (`--peer-ttl-s`) and does not answer its health, it
is taken out of the tissue. `/health` lists both under `tissue.composition`: `down` and `left`.
A cell that comes back under its name with the same model is the cell it was: what was checked
of it was kept.

A node that asks for a token asks for it here as on every route. Without a token, anyone who
reaches a cell's door can tell it to leave, as they can ask it anything else.

## Cells reached over a network

The project is for local models. A cell whose model is a remote service exists for when a tissue
has few machines and is being worked on: it is asked like any other cell, and the tissue works
without it.

**Nothing about a service is written in the program.** Its address, the name of its model and
the **name** of the environment variable that holds its key are in the file; the key itself is
in the environment of whoever starts the cells, and in no file. A file with the addresses of
one's own services is one's own: keep it out of a public repository.

## What has not been done

The command has started cells on one machine. It does not restart a cell that stops, and it does
not write the file for a machine by looking at its hardware: that is `hecate-node up` without
`--cells`, for one cell.
