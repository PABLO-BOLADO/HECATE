# A small tissue on one machine: two local cells and a remote one in reserve

Run on this laptop on 2026-11-19 (Core Ultra 7, 64 GB, RTX PRO 500 with 6 GB). It is the tissue of
[section 12 of the report](../benchmarks/tissue-through-the-binary.md): every cell has its own AI,
two of them on the machine and one at a remote service, and it is asked as one thing.

## What it needs

- `llama-server` built with the accelerator, and two models that fit together in its memory
  (here `Llama-3.2-3B-Instruct-Q4_K_M` and `qwen2.5-3b-instruct-q4_k_m`: 2,1 GB each loaded).
- A remote service that speaks the chat API, its address, the name of its model there, and its
  key **in an environment variable**. A key is never written on a command line or in a file of
  this repository.

## Start the three cells

```bash
export HECATE_LLAMA_SERVER=<path to llama-server>
export TOKEN=<one long random string>          # the token of this tissue
export SERVICE_KEY=<the key of the remote service>

# the first local cell: the door most questions will come through
hecate-node up --model <dir>/Llama-3.2-3B-Instruct-Q4_K_M.gguf --node-id llama \
    --ingress 0.0.0.0:8080 --listen 127.0.0.1:17010 --tissue choose --token "$TOKEN"

# the second local cell: it is told where the first is, and nothing else
hecate-node up --model <dir>/qwen2.5-3b-instruct-q4_k_m.gguf --node-id qwen \
    --ingress 0.0.0.0:8081 --listen 127.0.0.1:17011 --tissue choose --token "$TOKEN" \
    --ingress-seed http://127.0.0.1:8080

# the remote cell: no engine is started; it is a reserve unless told otherwise
hecate-node up --cell remote --node-id far \
    --backend-endpoint https://<service>/v1 --backend-model <its name there> \
    --backend-key-env SERVICE_KEY \
    --ingress 0.0.0.0:8082 --listen 127.0.0.1:17012 --token "$TOKEN" \
    --ingress-seed http://127.0.0.1:8080
```

Each cell announces itself to the one it was told about and learns the others through it. `up`
prints what it found, what it serves and how fast it generates.

## Ask it

```bash
export HECATE_TOKEN="$TOKEN"
hecate-node tissue --node http://127.0.0.1:8080          # the three models, each with its node
hecate-node ask    --node http://127.0.0.1:8080 "A train leaves at 9:40 and arrives at 13:05. How many minutes?"
hecate-node ask    --node http://127.0.0.1:8080 --think "…"     # the cells work it out first
hecate-node ask    --node http://127.0.0.1:8080 --stream --model llama-3.2-3b-instruct "…"
```

What happens to a question asked of the tissue:

1. the two local cells answer it, at once;
2. if they say the same, that is the answer, and nothing left the machine;
3. if they do not, the remote cell is asked. An answer two of the three give is taken; with
   three different answers the tissue defers to the cell that has been right most often on the
   answers somebody checked;
4. the line under the answer says which of these happened, who answered and what it cost.

If the remote service is unreachable the tissue answers from its own two cells, without waiting
for it (`tests/tissue_composes.rs`,
`the_tissue_still_answers_when_the_cell_held_in_reserve_is_gone`).

## Teach it, measure it, load it

```bash
# a request that carries the right answer teaches the tissue which cell to trust
curl -s http://127.0.0.1:8080/v1/completions -H "Authorization: Bearer $TOKEN" \
     -d '{"prompt": "What is 17 plus 25?", "referencia": "42"}'

# what it learnt (kept under ~/.hecate/ and shared between the cells)
curl -s http://127.0.0.1:8080/health -H "Authorization: Bearer $TOKEN"

# sustained load: what the tissue serves, and how long an answer takes
python scripts/measure-load.py --node http://127.0.0.1:8080 --clients 8 --requests 64 --work --token "$TOKEN"
```

With `--tissue-spread-after <n>` on the door, beyond `n` questions in hand each new one goes to
one local cell in turn instead of to both: the two engines then serve twice what one does, and a
cell that doubts its own answer still makes the tissue ask the other.

## What it did on this machine

| | |
| --- | --- |
| right answers on 200 checkable tasks | the tissue 192; its best local cell 136; the remote cell alone 198 |
| questions that never left the machine | 93 of 200 |
| under eight callers, every cell asked every question | 41 requests a minute |
| under eight callers, `--tissue-spread-after 1` | 79 to 83 a minute (both cells on the accelerator) |

**How the two local cells share a 6 GB accelerator.** `up` reads from each model file what its
context will cost and gives the cell as many engine slots as fit inside its share of the free
memory (`--memory-share`, one half by default): here one slot each, both on the accelerator. A
machine that runs **one** cell and nothing else is better served by `--memory-share 0.9`: the
cell then takes four slots and serves 201 requests a minute where two cells with one slot each
serve 83 between them. On one machine a second cell buys a second model, not capacity.

## What this tissue is and is not

It is the product at the size of one machine: the same commands start the cells of two machines,
with the address of the other machine in the seed
([`second-node.md`](second-node.md)). What it measured is in section 12 of the report. It has not
run across two machines.
