# The adaptive harness: how much of a fragment to run

The NCM fragment is fixed. The hardware it runs on is not. The harness is the layer in between:
on every call it decides **how** the fragment runs — how many blocks, how many code stages, at
what precision, with which adapters — and reports what it decided.

It lives in `python/hecate/ncm_transformer/harness.py` and is reached through the data plane's
`Forward` RPC when the node is started with `--harness`.

## 1. Why it exists

A swarm is heterogeneous by design. A Jetson Orin Nano and a 6 GB laptop GPU can both hold a
fragment, but they cannot both afford the same work per token. Without a layer that adapts, the
only options are "run everything" (the small node becomes the bottleneck of the pipeline) or
"run a smaller model" (the small node serves different answers, and the pipeline stops being one
model). The harness offers a third: same weights, less work, **and it says so**.

## 2. The two knobs, and why they are two

```python
harness.forward(activations, depth_levels=2, code_levels=1, target_latency_ms=8.0)
```

| Knob | What it changes | Does it save compute? |
| --- | --- | --- |
| `depth_levels` | Blocks of the transformer executed | **Yes**, proportional to blocks skipped |
| `code_levels` | Code stages reconstructed | Depends on the head — see below |

`depth_levels` calls `NcmLayerFragment.forward_depth(activations, blocks)`, which stops after
the requested block. It is **not** `forward_levels`: there, `levels` is the granularity of the
checkpoints and every block is executed anyway, so `levels=1` costs exactly what `levels=N`
costs. That distinction cost a round of tests; it is pinned by
`test_forward_levels_no_ahorra_y_forward_depth_si`.

`code_levels` was measured rather than assumed. In `NcmCodeHead` — the parallel head — the
projection computes `num_stages × codebook_size` logits **always**, in one matmul: asking for
one stage still pays the whole matmul and only the decoding of the upper stages is saved. In
`NcmConditionedCodeHead` — the chained head — prediction is saved, because each level depends on
the previous one and can stop. The policy declares which of the two it is saving.

**Truncating depth is an approximation.** The output equals `forward()` only when
`blocks == num_layers`. `HarnessOutput.reason` and `HarnessOutput.degraded` state it per call;
nothing in the harness pretends a truncated answer is a complete one.

## 3. The three policies

| Policy | Depth | Code stages | Precision | For |
| --- | --- | --- | --- | --- |
| `throughput` | 1 block | 1 | `int4` | The node is the pipeline's bottleneck |
| `balanced` | By VRAM: `<6 GB` → 1, `<12 GB` → half, `≥12 GB` → all | By VRAM | `int4` / `int8` / `fp16` | Default |
| `quality` | All blocks | All stages | `fp32` | The node has headroom |

Explicit arguments beat the policy, which is what lets a planner or a test force a value. With
no code head the precision is `fp32` and the reason says so: quantising nothing and reporting
`int4` would be a false metadata field.

## 4. Precision is applied, then given back

`fp32` changes nothing. `fp16` casts the head. `int8` and `int4` **simulate the numeric effect**
with symmetric per-tensor scale rounding — they do not use an integer kernel, because PyTorch on
CPU does not have one for these shapes and pretending otherwise would be worse than not doing it.

Precision is a context manager that **restores the weights on exit**. Without that, one
`throughput` call would leave the model rounded to four bits permanently and the next `quality`
call would be measuring the damage of the previous one. The property is pinned by a test.

## 5. What the harness announces (so the planner can use it)

The policy depends on the node's hardware, so the node is the only one that knows it, and the
direction of the information is **node → control plane**:

```
dataplane Profile()  →  NodeProfile.harness_policy  →  discover_profiles()  →  plan_swarm
```

`--adaptation-policy` is the *input* to that flow, not its output: it is read by whoever starts
the data plane. `NodeProfile::returns_approximations()` is true only for `throughput` — `balanced`
adapts by VRAM and `quality` executes everything, so in neither of the two does a node return
less than it claims.

## 6. What it does NOT do

- **It does not do the NCM of the paper.** No per-level codebooks with different granularity, no
  nested dropout, no coarse-to-fine *generation*. It truncates depth and reconstructs fewer
  stages. See `docs/research/03-ncm-injection-points.md` for the audit that established this.
- **It does not write to `--tap`.** The tap lives in the Rust ingress
  (`crates/core/hecate-node/src/ingress.rs`), records prompt/response/quality pairs, has no
  activation field, and its loop into Telomerase has been closed since `v3.2.0`. The harness
  **returns** captured activations in its own output; writing a second tap from the data plane
  in another format would be inventing a competing contract.
- **It does not decide placement.** Which node holds which layers is `plan_swarm`'s job
  (`crates/core/mesh-scheduler`). The harness decides how a fragment that is *already placed*
  runs.
- **It does not add an RPC.** `Forward` was already the only call on the critical path and its
  `ForwardRequest` needed nothing new. A `ForwardGenerate` would have touched the proto, both
  stub sets and the Rust worker to add no capability.
- **It does not promise latency it cannot measure.** `decide(target_latency_ms=…)` needs
  `calibrar()` first. The fragment configuration does not declare a per-layer cost, so without
  calibration the harness ignores the budget and says so in `reason` rather than inventing a
  number.

## 7. Using it

```bash
python -m hecate.dataplane --layers 0-5 --d-model 128 \
    --harness --adaptation-policy throughput
```

| Flag | Meaning |
| --- | --- |
| `--harness` | Adapt the fragment inside `Forward`. Off by default. |
| `--adaptation-policy` | `throughput`, `quality` or `balanced`. |
| `--harness-depth` | Blocks to execute, forced. Overrides the policy. |
| `--harness-budget-ms` | Per-hop latency budget. Ignored until calibrated. |

Off by default on purpose: `Forward` behaves exactly as before, and a node only opts into
approximating.

## 8. Measuring it

Measured through gRPC on one machine, with `d_model=128`, `d_ff=256`, 64 tokens and 6 blocks:

| Configuration | Latency |
| --- | --- |
| `throughput` (1 block) | 0.98 ms |
| Forced `depth_levels=1` | 1.16 ms |
| `quality` (6 blocks) | 4.47 ms |
| No harness | 6.43 ms |

Read those as **minimum of 20 calls**, not as a mean. On a desktop with a sync client and an
antivirus, the same requests jitter between 1 ms and 39 ms, and the median of the full-depth
configuration came out at 12.25 ms against a 4.47 ms minimum. The tests use the minimum and
compare against half of the slow case, never against an absolute threshold.

## 9. Related

- [`docs/research/03-ncm-injection-points.md`](../research/03-ncm-injection-points.md) — the four
  claims the design rested on, and which of them were false.
- [`docs/architecture/pipeline.md`](pipeline.md) — how `Forward` is called along the pipeline.
- [`docs/ncm.md`](../ncm.md) — the tokenizer and the code heads, with the text recovery figure.
- `crates/core/mesh-profiler` — measures what a node can actually do.
- `crates/core/mesh-scheduler/src/model_zoo.rs` — which variants fit a measured profile.
- `python/hecate/telomerase` — where adapters come from, which the harness injects.
