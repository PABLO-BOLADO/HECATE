# Phase 1 · That the control sees the repository, not two documents — closing record

> **Round 99 · PROMPT 99 (the language shot).** T9–T17. Rules R159, R170, R176, R178, R180, R181, R182,
> R183. **Zero generations**: everything here reads `git ls-files` and the artifacts on disk.
>
> Verification: `python scripts/check-fase.py 1`

## 1 · What the phase asked, in one line

Make the language control report **how many documents it opens**, instead of leaving a reader to guess
whether it opens everything or two.

## 2 · The finding, first

> **The prompt's H2 is half true, and the half that is false is the half that decides the work.**
> **R178 already opens all 1 008 documents.** **R170 opens 1**, and opens it from an artifact of
> **round 96**. What was missing was never the mechanism — it was the **number**.

| check | documents it opens | how | command |
| --- | ---: | --- | --- |
| **R170** | **1** | the `traducidos` lists of `examples/traduccion-v96.json` | `--solo-idioma-ingles` |
| **R178** | **1 008** | `git ls-files *.md` + the ratio of every file | `--solo-idioma-vocabulario` |

```text
$ python scripts/check-rules.py --solo-idioma-vocabulario
  . regla 178: 992 documentos medidos, 942 por encima del umbral 0.0005 (375.8 h de deuda publicada),
    58 sin una sola tilde, y la autoprueba en rojo
    nota: 1008 documentos recalculados ahora, 0 nuevos en espanol
```

```text
$ python scripts/check-rules.py --solo-idioma-ingles
  . regla 170: censo de 902 de 920 documentos (944991 palabras); 1 traducidos sin prosa en espanol;
    6 lotes declarados
```

**R170 is worse than the prompt says**: two documents was the estimate; the tree says **one**, and its
census says **902 of 920**, which is round 96's census, published as if it were today's. That is a
stale artifact answering for the current round, and it is now **D99-L3** in
[`desacuerdo-p99.md`](../operations/desacuerdo-p99.md).

## 3 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T9** | cerrado | `examples/alcance-idioma-v99.json` | the current reach, measured per check | R170 **1** · R178 **1 008** |
| **T10** | cerrado | `examples/alcance-idioma-v99.json` | `documentos_abiertos_por_el_check`, per check | two entries, neither at zero (R180.1) |
| **T11** | cerrado | `examples/idioma-v99.json` | the sealed baseline, now over the 1 008 | 942 above threshold · seal recomputes (R178.4) |
| **T12** | cerrado | `scripts/rojo-reglas-v99.py` | a new document in Spanish is **RED** | demonstrated: R178 flagged `presupuesto-v99.md` minutes after it was written |
| **T13** | cerrado | `examples/alcance-idioma-v99.json` | a baseline document that gets worse is a warning | `cumple_r180.lo_que_sigue_faltando` published |
| **T14** | cerrado | `scripts/check-rules.py` | the R180 check, **demonstrated in red** | step **158** · verde → rojo → verde |
| **T15** | cerrado | `examples/alcance-idioma-v99.json` | the unique flags, counted before | **58** going in, **62** coming out |
| **T16** | cerrado | `docs/adr/0238-the-control-opens-what-exists.md` | ADR 0238 | the 2 → 1 008 table |
| **T17** | cerrado | `docs/verify.md` | the four new rows | **161 / 156 / 154 / 149** |

## 4 · T12 · the red that happened without being staged

The round planned to add a Spanish document and watch the check fail. It did not have to: writing
`docs/operations/presupuesto-v99.md` **half in Spanish** (`ratio 0,00142`, one sequence in 704 words)
made R178 fail on the next run, naming the document:

```text
x regla 178: ... `docs/operations/presupuesto-v99.md` esta por encima del umbral y no estaba en el
  baseline: deuda de traduccion nueva (R178.4); escribelo en ingles o traducelo
```

**A control that catches a document created minutes earlier is not opening two documents.** The debt
then fell from 943 to **942** documents and from 378,5 to **376,9 h**, because the round paid for its own
document. That is the only movement the round has produced so far, and it is real.

## 5 · The four rules, and the floor

| rule | step | demonstrates red by | flag |
| --- | ---: | --- | --- |
| **R180** | 158 | `documentos_abiertos_por_el_check.R178 = 0` | `alcance-del-idioma` |
| **R181** | 159 | `documentos_traducidos 9 > declarados 4` | `tamano-del-lote` |
| **R182** | 160 | a touched check with `rojo_demostrado: false` | `check-en-el-mismo-commit` |
| **R183** | 161 | `multiconjunto_identico: false` | `traduccion-sin-reescritura` |

```text
$ python scripts/rojo-reglas-v99.py
  . R180: verde -> rojo al romper `documentos_abiertos_por_el_check.R178 = 0` -> verde al restaurar
  . R181: verde -> rojo al romper `documentos_traducidos 9 > declarados 4` -> verde al restaurar
  . R182: verde -> rojo al romper `check tocado sin rojo demostrado` -> verde al restaurar
  . R183: verde -> rojo al romper `multiconjunto_identico: false` -> verde al restaurar

  las 4 reglas se han visto fallar y han vuelto a verde
```

**The flag floor went from 58 to 62 and is now the count itself**, so adding a rule raises it and losing
one lowers it: a constant would have let the next round drop these four without a word.

## 6 · What this phase does not claim

- **It does not claim R170 is fixed.** R170 still opens one document, from a round-96 artifact. That is
  a `traduccion-v99.json` away, and it is declared as debt with a date.
- **It does not claim capacity moved.** Capacity opens at **69,27** and stays there; the phase's trace
  is **0,00 points** in all three rows, declared at the opening (§2.2 of the prompt).
- **It does not claim the debt fell by a lot.** It fell by one document and 1,8 hours, and the number is
  published with the same prominence as the total.
