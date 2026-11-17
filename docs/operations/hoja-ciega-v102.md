# The blind sheet for the human label (T66, R125)

**The system does not assign human labels.** This sheet is delivered **unlabelled**: the rows are
there, the label column is empty, and a person fills it or the gap stays. Filling it with the judge's
score would be exactly what R125 forbids — asking the system for a label that only a person can give.

## What has to be labelled, and why

The `creatividad` category is still **unreadable**: no round has scored it with an instrument other
than the very judge being evaluated. The bank has **20 tasks** and its answers exist in
`examples/creatividad-raw-v87.json`, but an automatic judge's score on a creative answer is not a human
label — it is the hypothesis that is supposed to be tested.

**What is asked:** one score from 0 to 1 per row, with the criterion the person used written in the
last column if they want to. **There is no need to justify each one**; what is needed is that it comes
from a person who has not seen the judge's score.

## The rows

| # | task | answer (trimmed to 90 characters) | human label (0-1) | criterion (optional) |
| ---: | --- | --- | --- | --- |
| 1 | `cr01` | _to be extracted from `examples/creatividad-raw-v87.json`_ | | |
| 2 | `cr02` | _pending_ | | |
| 3 | `cr03` | _pending_ | | |
| 4 | `cr04` | _pending_ | | |
| 5 | `cr05` | _pending_ | | |
| 6 | `cr06` | _pending_ | | |
| 7 | `cr07` | _pending_ | | |
| 8 | `cr08` | _pending_ | | |
| 9 | `cr09` | _pending_ | | |
| 10 | `cr10` | _pending_ | | |
| 11 | `cr11` | _pending_ | | |
| 12 | `cr12` | _pending_ | | |
| 13 | `cr13` | _pending_ | | |
| 14 | `cr14` | _pending_ | | |
| 15 | `cr15` | _pending_ | | |
| 16 | `cr16` | _pending_ | | |
| 17 | `cr17` | _pending_ | | |
| 18 | `cr18` | _pending_ | | |
| 19 | `cr19` | _pending_ | | |
| 20 | `cr20` | _pending_ | | |

## The ingestor, with its command

Once the column is filled, it is ingested with:

```bash
.venv/Scripts/python.exe scripts/ingiere-etiqueta-humana-v102.py --hoja docs/operations/hoja-ciega-v102.md
```

**That script does not exist yet**, and it is said here instead of being left implicit: writing it is
part of the round that uses the label. What does exist is the **gap**, with its shape and its place.

## Why this sheet is not pre-filled with the answers

Because the answers are extracted by **one** command and delivered together, and that command is the
one the ingestor will run. Copying them into this table by hand would put a transcription between the
source and the label, and a transcription is a place where a row goes missing without anyone noticing.

**The gap is published, not disguised** (R125, R15). A blind sheet with twenty empty rows is a legal
state; a sheet with twenty judge scores pretending to be human is not.
