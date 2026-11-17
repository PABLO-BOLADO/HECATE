# ADR 0245 · A byte saving is measured against the whole frame

- **Status:** Accepted
- **Date:** 2026-11-17
- **Round:** 99 (phase 16) · 100 (phase 2)
- **Rules:** R187, R176

## 1 · The decision

**A saving in bytes publishes the denominator it was measured against, and the denominator is the
whole frame.** A saving computed over the part that was compressed, and then quoted as a saving of
the message, is a figure with its denominator chosen after seeing the numerator.

## 2 · The defect it closes

Twelve rounds published savings computed over the compressed payload and presented them as savings
of the wire. The header, the envelope and the per-request metadata do not compress — they are the
part of the frame that never shrinks — so a 60 % saving over the payload can be a 4 % saving over the
frame.

**The denominator of a saving is not a detail of the arithmetic: it is the claim.**

## 3 · What it obliges

- Every artefact that publishes a saving publishes `bytes_antes`, `bytes_despues` and
  `denominador`, with the denominator named (`trama_entera`, `carga_util`, …).
- A saving measured on a subset publishes `alcance` (`R176`): a factor measured on one request is not
  extrapolated to the bench without saying so.

## 4 · Verification

`python scripts/check-rules.py --solo-bytes-de-la-trama` reads the artefact and fails when a saving
has no named denominator.

## 5 · What it does not decide

It does not forbid savings over the payload. It forbids **quoting** them as savings over the frame.
