# The ceilings, recomputed — verdict

> Round 99 · generated from `examples/techos-v99.json`.
> Regenerate with `python scripts/techos-v99.py --veredicto`

## The verdict

**`fragil`.** The software ceiling crosses both R38 and condition A, so the work that is missing is
**payable without buying a machine**. What is not measurable is **how much of that sum is
simultaneous**: every item is measured with the rest still, and raising one usually costs tokens or
quality in another. The ceiling is an upper bound, not a plan.

## The three numbers that matter

| | value |
| --- | ---: |
| capacity today | **70,44** |
| missing for R38 (70,92) | **0,48** |
| missing for condition A (80,00) | **9,56** |

## The two ceilings

| ceiling | total | crosses 70,92 | crosses 80,00 |
| --- | ---: | :---: | :---: |
| software | **87,6674** | yes | yes |
| hardware | **73,7733** | yes | no |

**The gap runs the other way (13,8941).** The software ceiling is above the hardware one because the
only item that needs hardware is `nodos_fisicos` (3,3333), and the card that would have paid the most
— `throughput` — **is already inside the capacity both ceilings start from**.

## The composition, with the contract as it is

| path | capacity | wirable? |
| --- | ---: | :---: |
| best wirable (`corroborada+marcador`) | **71,2192** | no: destroys 7 of 11 existing hits |
| the one that preserves all (`confianza+marcador`) | **72,5853** | no: the contract lacks `confianza` |

**Both roads are closed for different reasons, and the reasons are the result.** The first pays R38 and
breaks R172; the second breaks nothing and needs a field.

## The one thing that is not measurable

**The simultaneity of the margins.** The formula adds up 25 items measured independently and does not
model that they compete for the same tokens. Publishing `87,6674` as a destination would be a promise
nobody measured; publishing it as a bound, with the caveat, is what this document does.
