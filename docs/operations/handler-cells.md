# Cells whose model does not write text: segmentation, concept, action

A cell of this kind runs its model in the data plane, behind the handlers sidecar
(`python/hecate/handlers/sidecar.py`). The node speaks to the sidecar; the tissue speaks to the
node, as to any other cell. Run on this laptop on 2026-11-19, on the processor.

## What the machine needs

| type | model | Python libraries |
| --- | --- | --- |
| segmentation (`SAM`) | `facebook/sam2.1-hiera-tiny`, about 150 MB | `torch`, `torchvision`, `transformers`, `Pillow` |
| concept (`LCM`) | `cointegrated/SONAR_200_text_encoder`, 3 GB | `torch`, `transformers` |
| action (`LAM`) | `openvla/openvla-7b`, about 15 GB | the same as segmentation, and the holder's acceptance of the model's own code (`HECATE_HANDLER_TRUST_REMOTE_CODE=1`) |

`pip install -e ".[cells]"` installs the libraries. A model is downloaded the first time its type
is asked for. `HECATE_HANDLER_SAM`,
`HECATE_HANDLER_LCM` and `HECATE_HANDLER_LAM` name another model of the same type.

## Start a cell

```bash
hecate-node up --cell segmentation --token "$TOKEN" --ingress-seed laptop=http://<ip>:8080
hecate-node up --cell concept      --token "$TOKEN" --ingress-seed laptop=http://<ip>:8080
```

One command, as for a text cell: it starts the sidecar with the Python of the repository's
environment (`--python` or `HECATE_PYTHON` names another; `HECATE_TREE` says where the repository
is when the binary is not inside it), waits for it, and serves. The cell declares by its kind what
it reads and what it answers: a segmentation cell reads pictures and answers a `mask`, a concept
cell answers a `vector`, an action cell reads pictures and answers an `action`. It announces
itself to the cell it was given the address of, like any other.

Stopping the cell stops the sidecar. A cell that is killed leaves it running; the next `up` of
the same cell stops it first.

By hand it is two commands, and a second cell of another type can share the sidecar:

```bash
PYTHONPATH=python python -m hecate.handlers.sidecar --port 8791
hecate-node serve --node-id seg --model sam2.1-hiera-tiny     --backend py_torch --backend-endpoint http://127.0.0.1:8791/SAM     --ingress 0.0.0.0:8090 --listen 127.0.0.1:17090 --layers 0-11
```

The last segment of `--backend-endpoint` is the type. A seed that describes such a cell says
what it answers: `--ingress-seed seg=http://host:8090,sam2.1-hiera-tiny,modality:mask+vision`.

## Ask

The tissue is asked as one thing, through any node, for **the kind of answer wanted**:
`"modalities": ["mask"]`, `["vector"]` or `["action"]` in the standard chat request. It finds the
cell that produces it; the caller does not name a model. A segmentation is asked with a picture
and a point (`x, y` as fractions of the picture; the centre when no point is given):

```json
{"model": "hecate", "modalities": ["mask"], "messages": [{"role": "user", "content": [
    {"type": "text", "text": "0.5, 0.5"},
    {"type": "image_url", "image_url": {"url": "data:image/png;base64,…"}}]}]}
```

From a terminal: `hecate-node ask --want vector "A sentence."`, and with a picture
`hecate-node ask --image photo.png --want mask "0.5, 0.5"` (`--json` shows the mask).
The name of a model instead of `hecate` asks for that model, as for any cell.

The message of the reply is a sentence about the answer (`The mask covers 12876 of 65536
pixels …`). The answer itself is beside it, under `hecate.output`:

| type | `hecate.output` |
| --- | --- |
| segmentation | `{"kind": "texto_y_mascara", "mask": [[value, length], …]}` — run-length pairs, row by row |
| concept | `{"kind": "vector", "vector": […]}` — the mean vector of the sentences sent |
| action | `{"kind": "accion", "action": [dx, dy, dz, droll, dpitch, dyaw, gripper]}` |

`python scripts/measure-cells.py segmentation|concept --node …` asks the tissue tasks whose
answer is known and counts the right ones.

A question in words is never sent to one of these cells, and a request for a mask is never sent
to a cell that writes: the reply lists who was left out and why (`cannot_read`,
`cannot_produce`). A tissue with no cell that produces what is wanted answers `422` and says so.

## Limits

- **The picture has to travel inside the request** (a `data:` URL). A handler cell does not go
  out to fetch an address, and says so.
- **A mask, a vector or an action is not composed.** When several cells produce the kind
  wanted and disagree, the tissue defers to one of them; it does not merge two masks.
- **A request that wants something other than text speaks version 3 of the contract between
  nodes.** A node of an earlier version refuses it instead of answering in words.
- **The action cell has not been run**: a 7 000-million-parameter model on the processor of this
  laptop, and code published with the model that the holder has to accept first.
- **One sidecar holds every model it has loaded in memory**, and serves one request of a type at
  a time.
