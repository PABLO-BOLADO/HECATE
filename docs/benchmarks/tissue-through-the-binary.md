# The tissue against its best cell, asked through the binary

> **What this document answers:** is the tissue better than its best cell at answering?
>
> **How:** real engines, the running nodes, tasks whose answers are computed, the best single cell
> given the same room to work, the generations paid, and a paired test. Rules are chosen on one bank
> and reported on another that was not looked at.
>
> **Command:** `python scripts/measure-tissue.py --bank <bank> --out <file>`
> **Machine:** Core Ultra 7 255H, 64 GB, RTX PRO 500 (6 GB), Windows 11. Engines: `llama.cpp` with
> CUDA, every layer on the GPU, greedy decoding, context 3 072.

## 1. Why the earlier figures do not answer the question

Every earlier comparison of tissue against cell (59 against 61 of 140, the "four axes", the capacity
item `capacidad_solo_tejido`) had two properties that make it unusable for this question.

**It was not a measurement of the product.** The rule under test was a Python function applied to
answers stored by other scripts. The node was not asked.

**Its bank cannot tell a tissue from a cell.** `examples/judge-tasks.json`, 140 tasks:

| what | how many | why it cannot be scored |
| --- | ---: | --- |
| creativity | 20 | "invent a name for a black cat" expects the string `noche` |
| tool use | 20 | expects `calculator 12` from nodes that have no calculator |
| debugging | 20 | expects one phrasing of a cause (`falta el argumento`) |
| code | 20 | expects a template (`const NOMBRE: tipo = valor;`) |
| maths, knowledge, reasoning | 60 | checkable, and easy enough that every 3 B cell is right |

Its comparison accepts containment in **both** directions: the answer `12` is right against
`calculator 12`, and `144 divided by 12 is 12.` is wrong. "71 tasks solved by no cell" was largely a
property of that comparison.

For continuity, the same bank asked through the binary with the first tissue path
(three cells, 1 070 s, 1 383 generations):

| arm | right of 140 |
| --- | ---: |
| `llama-3.2-3b` alone | 60 |
| `qwen2.5-3b` alone | 61 |
| `qwen2.5-coder-1.5b` alone | 52 |
| tissue that chooses | 63 |
| tissue that synthesizes | 64 |
| union of the three cells | 70 |

Three more than the best cell, 8 tasks gained and 5 lost, exact sign test p = 0,58. Not a result:
the instrument cannot see one.

## 2. The bank that replaces it

`scripts/build-verifiable-bank.py` generates tasks from a seed and **computes** each answer when it
generates the task. Nobody writes an expected answer. Eight families of 25: multi-step arithmetic,
word problems, sequences, number theory, string manipulation, ordering puzzles, code tracing, time
and units. Each task declares how it is judged (the last number stated; the option settled on; a
whole word; an `HH:MM`), and the judge has a self-test against answers of the shapes real cells
produce.

| bank | seed | use |
| --- | --- | --- |
| `examples/bank-verifiable.json` | 20261119 | **development**: rules are chosen looking at it |
| `examples/bank-verifiable-test.json` | 20261120 | **test**: asked once, after the rules are frozen |

## 3. What the development bank showed

Pool: `llama-3.2-3b`, `qwen2.5-3b`, `qwen2.5-coder-1.5b`, all multipotential. 200 tasks.

### 3.1 How a cell is asked matters more than anything the tissue did

The node sends a system instruction, "Responde de forma breve y directa", and the bank's prompt ends
with "Give only the final answer". Asked instead to work the task out step by step and mark the
conclusion, with the node's whole ceiling of 512 tokens:

| cell | in one line | step by step |
| --- | ---: | ---: |
| `llama-3.2-3b` | 69 | 131 |
| `qwen2.5-3b` | 41 | 135 |
| `qwen2.5-coder-1.5b` | 35 | 84 |
| union of the three | 95 | 173 |

A fair comparison therefore gives the best single cell the same room the tissue's synthesizer has.
Every figure below is against the best **step-by-step** cell.

### 3.2 The first tissue path (ten arms, 4 614 s)

| arm | right of 200 | generations per task |
| --- | ---: | ---: |
| best cell, step by step (`qwen2.5-3b`) | 135 | 1,00 |
| tissue asked in one line, chooses | 68 | 2,00 |
| tissue asked in one line, synthesizes | 114 | 2,81 |
| tissue asked step by step, chooses | 127 | 2,00 |
| tissue asked step by step, synthesizes | **138** | 2,48 |

Three more than the best cell (21 gained, 18 lost, p = 0,75): **no difference shown.** And three
defects of the path, found in the rows:

1. **The tissue asked two cells, not three, in 199 of 200 requests.** Its "measured competence" came
   from the node's quality table, which for a prompt outside the judge's own bank is filled by a
   judge that scores without a reference. That figure put one cell below the recruitment floor.
2. **Agreement is worth what the independence of those who agree is worth.** With the three worked
   answers side by side:

   | what the three cells did | right |
   | --- | ---: |
   | all three agreed | 44 of 45 |
   | two of **different families** agreed against the third | 60 of 74 |
   | two of the **same family** (the two Qwen) agreed against the third | 11 of 20 |
   | all three differed: at least one right | 46 of 61 |
   | all three differed: the best single cell right | 22 of 61 |

3. **On disagreement the synthesizer was right in 38 of 94.** It was shown the candidates'
   conclusions and nothing else, so it could only solve the task again alone.

What was changed, each with its test (commit `c9eb0f5`): no cell carries a competence that was not
checked; a group of coinciding answers counts one voice per model family, and two voices settle an
answer without a synthesis; the synthesizer is shown how each candidate got there.

What the table also says and no rule fixes: **the three cells together know 173 of the 200 answers
and the best of them knows 135.** That gap is the room a tissue has. Most of it is in the tasks
where the cells disagree and one of them is right.
