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
