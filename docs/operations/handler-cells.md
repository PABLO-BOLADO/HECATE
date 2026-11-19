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

A model is downloaded the first time its type is asked for. `HECATE_HANDLER_SAM`,
`HECATE_HANDLER_LCM` and `HECATE_HANDLER_LAM` name another model of the same type.

## Start the sidecar, then one node per type

```bash
PYTHONPATH=python python -m hecate.handlers.sidecar --port 8791

hecate-node serve --node-id seg --model sam2.1-hiera-tiny \
    --backend py_torch --backend-endpoint http://127.0.0.1:8791/SAM \
    --modality vision --role specialist:segmentation \
    --ingress 0.0.0.0:8090 --listen 127.0.0.1:17090 --layers 0-11 --timeout-ms 600000

hecate-node serve --node-id concept --model sonar-200-text-encoder \
    --backend py_torch --backend-endpoint http://127.0.0.1:8791/LCM \
    --role specialist:concept \
    --ingress 0.0.0.0:8092 --listen 127.0.0.1:17092 --layers 0-11 --timeout-ms 600000
```

The last segment of `--backend-endpoint` is the type. `--timeout-ms` is long because the first
request loads the model. Any other cell learns of these two the usual way: a seed
(`--ingress-seed seg=http://host:8090,sam2.1-hiera-tiny,role:specialist:segmentation,modality:vision`)
or their announcement.

## Ask

A cell of this kind is asked for **by the name of its model**, through any node, with the
standard chat API. A segmentation is asked with a picture and a point (`x, y` as fractions of
the picture; the centre when no point is given):

```json
{"model": "sam2.1-hiera-tiny", "messages": [{"role": "user", "content": [
    {"type": "text", "text": "0.5, 0.5"},
    {"type": "image_url", "image_url": {"url": "data:image/png;base64,…"}}]}]}
```

The message of the reply is a sentence about the answer (`The mask covers 12876 of 65536
pixels …`). The answer itself is beside it, under `hecate.output`:

| type | `hecate.output` |
| --- | --- |
| segmentation | `{"kind": "texto_y_mascara", "mask": [[value, length], …]}` — run-length pairs, row by row |
| concept | `{"kind": "vector", "vector": […]}` — the mean vector of the sentences sent |
| action | `{"kind": "accion", "action": [dx, dy, dz, droll, dpitch, dyaw, gripper]}` |

`python scripts/measure-cells.py segmentation|concept --node … --model …` asks tasks whose
answer is known and counts the right ones.

## Limits

- **The picture has to travel inside the request** (a `data:` URL). A handler cell does not go
  out to fetch an address, and says so.
- **`"model": "hecate"` does not reach these cells.** They are specialists of a niche no question
  is classified into, so the tissue never recruits them on its own: the caller names the model.
- **When the tissue composes an answer, an output is not carried.** It travels only when a cell
  is asked for by its model.
- **The action cell has not been run**: a 7 000-million-parameter model on the processor of this
  laptop, and code published with the model that the holder has to accept first.
- **One sidecar holds every model it has loaded in memory**, and serves one request of a type at
  a time.
