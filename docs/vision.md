# Vision

> A short, stable document. It says **what this is, what it is not, and where it is going**. It
> publishes no figures of its own: it cites the document that measures each one. If this document
> contradicts a measurement, the measurement wins and this document is corrected.
>
> Section 1 is the holder's vision, approved by him point by point on 2026-11-20. It is not
> reworded, shortened or reinterpreted without his explicit consent.

---

## 1. What HECATE is

**HECATE adds local AIs together into a larger AI: the tissue.**

1. **Every piece of hardware has its own local AI**, different on purpose and fitted to its
   machine, whatever the model, the capacity or the manufacturer.
2. **Every cell gets the most out of its hardware** (GPU, CPU, NPU), but leaves headroom and does
   not get in the way of whoever is using the machine.
3. **When they connect, the cells form one larger AI, the tissue**, greater in knowledge,
   resources and intelligence than any one of them. "Larger" refers to the tissue as a whole,
   not to a model physically split across machines.
4. **Every node is hybrid:** a local AI with its own local output, as usual, and at the same time
   a server of the tissue. The tissue using it does not interrupt the local AI.
5. **The tissue is asked as one AI from any node.**
6. **More hardware = more intelligence, more resilience and more stability.**
7. **No cloud:** it uses the infrastructure that already exists in homes and companies, over any
   network (Ethernet, WiFi, LoRa, Bluetooth).
8. **Every cell declares a role:** specialist of a niche, multipotential, or reserve.
9. **A heterogeneous pool is indispensable:** MoE, dense, vision, action, concept, segmentation
   and any other type. A remote API counts as a cell. Nothing is out of scope.
10. **Adding a cell cannot make the tissue worse.** If it does, the work is to gather that cell's
    strengths until it does not.
11. **It is not a router, nor "the best of all":** the tissue draws the best from every cell —
    the best experts, the best dense model, the fastest decision.
12. **It activates only the experts and models each question needs**, without asking all of them
    and without duplicating experts.
13. **It learns with federated adapters:** every cell learns locally, the tissue merges what was
    learnt, and the data never leaves its machine.
14. **Superior by construction (R82):** by sum, because it contains everything its cells have,
    and by interstice, through what is born of coordinating them. What is measured is how much
    of that superiority shows today, through the binary, and a negative result is published.
15. **Frontier technology:** recent papers, compression and communication between nodes,
    speculative decoding, and GPU, CPU and NPU at the same time.
16. **Software first, made ready ("4×4") on this machine; then the hardware** (Jetson, Radxa,
    ThinkPads).

## 2. What HECATE is not

- **Not a router, nor "the best of all"** (point 11).
- **Not an ensemble that asks every cell and votes.** It activates only what each question needs
  (point 12).
- **No central node.** It is asked from any node (point 5) and any node can be lost (point 6).
- **Not a cloud service** (point 7).
- **Not a claim that hardware exists.** What has not run on a second machine is said to be
  unrun.

## 3. Where it is

The state of the project is the list of things that can be run. Every milestone comes from the
points of section 1
([ADR 0274](adr/0274-the-holders-vision-and-r82-restored.md) keeps the state of each):

| # | milestone | points |
| --- | --- | --- |
| 1 | The tissue is asked from any node, and every node keeps its own local output | 4, 5 |
| 2 | Roles change who answers | 8 |
| 3 | The tissue activates only the experts and models each question needs | 12 |
| 4 | A heterogeneous pool of every type, a remote API included, and adding a cell does not make the tissue worse | 9, 10 |
| 5 | Federated adapters on the tissue's path | 13 |
| 6 | One command starts a cell that gets the most out of GPU, CPU and NPU, with headroom | 1, 2 |
| 7 | Nodes find and trust each other over any network | 7 |
| 8 | Frontier: compression between nodes, speculative decoding, streaming | 15 |
| 9 | Two physical nodes; more hardware gives more | 6, 16 |

Software first (point 16): the tissue is made to work on one machine, with real engines, before
the second node is connected. Hardware is connected when the holder decides.

## 4. How it is asked

```text
hecate-node up                                   # this machine becomes a cell
hecate-node ask --node http://host:8080 "…"      # ask the tissue, through any node
hecate-node tissue --node http://host:8080       # what the tissue can be asked for
```

Any client of the standard chat API can do the same: `POST /v1/chat/completions` with
`"model": "hecate"` asks the tissue; any other model name asks for that model, wherever it lives.

## 5. How the work is judged

One question per round: **what does the binary do now that it did not do before, and how was that
measured through the binary?**

- A measurement of the tissue goes through the running nodes, on tasks whose answers are computed
  or checkable. What the tissue answers is compared with what each of its cells answers alone,
  with what it cost and a paired test, to measure how much of its superiority shows (point 14).
- The rule under test is chosen on one bank and reported on another that was not looked at.
- A figure computed over stored answers is not a measurement of the product.
- New technology enters last: first what exists is made to work and is measured, then it is made
  faster, then it is extended.
