# Pool v103 · twelve cells that declare type, architecture, brand and runtime

**Prompt 103-bis · T14, T15, T19, T22** · source: `examples/pool-v103.json`, written by
`python scripts/pool-v103.py --escribe` and validated by `python scripts/pool-v103.py --valida`.
**0 generations.**

## The counts

| count | value | field of the JSON |
| --- | ---: | --- |
| cells | 12 | `celulas` |
| types of model | 8 | `tipos` |
| architectures | 7 | `arquitecturas` |
| brands | 8 | `marcas` |
| mixtures of experts | 3 | `moe` |
| remote cells | 1 | `remotas` |
| verified today | 4 | `verificadas` |
| one cell per model (R173) | true | `cumple_r173` |

The pool this replaces, `examples/pool-v101.json`, declared seven cells with three fields each
—file, model, family— and counted "seven models of three families". All seven were dense language
models and four were the same family. It had no field in which to say so.

## The twelve cells

| cell | brand | type | architecture | runtime | role | state |
| --- | --- | --- | --- | --- | --- | --- |
| `llama-3.2-3b` | meta | LLM | dense | `llama_cpp` | generadora | `verificada` |
| `qwen2.5-coder-1.5b` | alibaba | LLM | dense | `llama_cpp` | generadora | `verificada` |
| `smollm2-135m` | huggingface | SLM | dense | `llama_cpp` | generadora | `verificada` |
| `olmoe-1b-7b` | allenai | MoE | moe | `llama_cpp` | generadora | `declarada_con_ruta` |
| `granite-3.0-3b-a800m` | ibm | MoE | moe | `llama_cpp` | generadora | `declarada_con_ruta` |
| `qwen1.5-moe-a2.7b` | alibaba | MoE | moe | `llama_cpp` | generadora | `declarada_con_ruta` |
| `qwen2.5-vl-3b` | alibaba | VLM | vision_language | `llama_cpp` | generadora | `declarada_con_ruta` |
| `MiniMax-M3.1-Flash` | minimax | LLM | dense | `openai_compatible` | generadora | `declarada_con_ruta` |
| `all-MiniLM-L6-v2` | sentence-transformers | MLM | encoder | `encoder` | verificadora | `verificada` |
| `sam2-hiera-tiny` | meta | SAM | vision | `py_torch` | generadora | `declarada_con_ruta` |
| `openvla-7b` | openvla | LAM | vision_action | `py_torch` | generadora | `declarada_con_ruta` |
| `sonar-lcm` | meta | LCM | concept | `py_torch` | generadora | `declarada_con_ruta` |

## What `verificada` means here, and why only four cells have it

A cell is `verificada` when this repository has already run it: the three language models kept from
pool v101, measured on the bank in earlier rounds, and the sentence encoder, which is the judge that
scores every answer the node evaluates. Being written in this file verifies nothing.

The other eight are `declarada_con_ruta`. None is out of scope: each publishes the four fields of its
route —`fecha`, `criterio`, `que_pasa_si_falla`, `coste`— and the validator refuses a declared cell
that lacks any of them. If the date passes without the cell running, it closes `falsado` with its
table. That is a queue with a clock, not an exclusion.

| route date | cells | what has to happen |
| --- | --- | --- |
| 2026-11-25 | the three MoE | the GGUF is on disk, its expert counts are read from its metadata, and it answers the 140 tasks of the sealed bank |
| 2026-12-09 | the VLM, the remote cell, SAM, LAM, LCM | three smoke tasks answered through the cell's own adapter |

## The four cells that left, and why

More than half of the seven were removed. Each removal is redundancy in family and size, not a
judgement of the model:

| removed | why |
| --- | --- |
| `smollm2-360m` | same family and architecture as `smollm2-135m`, which already is the cost floor |
| `qwen2.5-0.5b` | same family as three other cells; neither the floor nor the ceiling |
| `qwen2.5-3b` | same size class as `llama-3.2-3b`, which holds the quality ceiling |
| `qwen2.5-coder-0.5b` | same family and competence as `qwen2.5-coder-1.5b`, at a third of the size |

Their measurements stay where earlier rounds published them; nothing dated is rewritten.

## What a cell must have to be in the pool (R205)

Every cell declares a runtime, and its type has to be one that runtime can serve:

| runtime | types it serves | how |
| --- | --- | --- |
| `llama_cpp` | LLM, SLM, MoE, VLM | a GGUF answering text; a VLM through `--mmproj` |
| `openai_compatible` | LLM, SLM, MoE, VLM | a chat API, with a key read from an environment variable |
| `encoder` | MLM | the embedding sidecar the judge already uses |
| `py_torch` | SAM, LAM, LCM | one handler per type, in `python/hecate/handlers/` |

A handler is two functions: `preparar` turns what the tissue has into what the model takes, and
`traducir` turns what the model returns into an output that always carries a text. A cell whose type
has no handler for its runtime makes the validator fail, and the message names the pair that is
missing, for example `llama_cpp:SAM`.

## What is not measured yet, and says so

A value nobody has measured is `null` in the JSON and is listed under the cell's `sin_medir`; it is
never a zero. Today that covers the bytes on disk and the graphics memory of every cell that is not
downloaded. The parameter counts of the nine cells that are not MoE are nominal: they come from each
model's own name or card.

The three MoE are on disk and their figures are **read from the files**, not from a catalogue
(`examples/expertos-v103.json`, `python scripts/expertos-v103.py --lee`):

| cell | experts | per token | shared | layers with MoE | parameters | active per token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `olmoe-1b-7b` | 64 | 8 | 0 | 16 | 6 919 161 856 | 1 282 017 280 |
| `granite-3.0-3b-a800m` | 40 | 8 | 0 | 32 | 3 374 295 552 | 958 376 448 |
| `qwen1.5-moe-a2.7b` | 60 | 4 | 1 | 24 | 14 315 784 192 | 2 689 173 504 |

Active parameters are the total minus the routed experts a token does not use. Granite's name says
800 M active and its file gives 958 M: the name counts the expert layers and the file also carries
the embeddings and the attention every token goes through. The shared expert of the Qwen model is
declared by no metadata key; it is found in the tensors.

Being on disk does not make the three `verificada`: none has answered a task yet.

The remote cell declares the **names** of two environment variables, `HECATE_MINIMAX_BASE_URL` and
`HECATE_MINIMAX_API_KEY`, and no value. A key is never written in a file of this repository.
