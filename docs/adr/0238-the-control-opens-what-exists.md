# ADR 0238 · The control opens what the repository has, not what an artifact declares

- **Status:** Accepted
- **Date:** 2026-11-16
- **Round:** 99 (phase 1, T9, T10, T14, T16)
- **Rules:** R159, R176, R178, R180

## 1 · The decision

**The artifact of the round publishes `documentos_abiertos_por_el_check` with one entry per check, and
the number is recounted from `git ls-files` rather than believed.** R180 makes it a rule: a control that
opens zero documents, or that publishes a count the tree does not reproduce, is red.

## 2 · Why, and the measurement that changed the round

The prompt's H2 said, flatly:

```text
R170 y R178 leen LOS DOCUMENTOS QUE EL ARTEFACTO DECLARA TRADUCIDOS, y el artefacto declara 2.
Los otros 941 no se abren nunca.
```

Measuring it turned the claim inside out:

| check | opens | how | command |
| --- | ---: | --- | --- |
| **R170** | **1** | the union of the `traducidos` lists in `examples/traduccion-v96.json` | `--solo-idioma-ingles` |
| **R178** | **1 008** | `_idioma_por_vocabulario()` → `_documentos_en_espanol()` → `git ls-files *.md`, ratio of every file | `--solo-idioma-vocabulario` |

```text
$ python scripts/check-rules.py --solo-idioma-vocabulario
  . regla 178: 992 documentos medidos, 942 por encima del umbral 0.0005 (375.8 h de deuda publicada),
    58 sin una sola tilde, y la autoprueba en rojo
    nota: 1008 documentos recalculados ahora, 0 nuevos en espanol
```

**R178 is not blind.** It never was. And **R170 is worse than the prompt says**: it opens one document,
not two, and it opens it from an artifact of **round 96**, because `traduccion-v99.json` does not exist
and `_doc_de_la_ronda` falls back. Its census prints *"902 de 920 documentos"* as if it were today's.

**So the missing piece was never the mechanism.** It was the **number**: nobody published how many
documents each check opens, so a reader could not tell a control that opens everything from a control
that opens one. That is R159 with a different label — an artifact that exists and is not read.

## 3 · What it obliges, and what it does not

1. `documentos_abiertos_por_el_check` names **each check** and none of the values is zero.
2. The R178 number **is recounted** in the check with `git ls-files *.md`. An artifact that believes
   itself has not measured anything.
3. `documentos_declarados_traducidos` exists, so there is something to compare the reach against.
4. The two census denominators travel together: `docs_count` (`docs/**/*.md`) and the census (every
   tracked `.md`). **They are not forced to agree** — that would be choosing the denominator after
   seeing the numerator (R176).

**It does not oblige R170 to open more.** That is a translation ticket, not a rule. Widening a check
whose census is three rounds old would widen the wrong census; the ticket that fixes R170 is a
`traduccion-v99.json`, and it is declared as debt with a date.

## 4 · The proof that it bites

`python scripts/rojo-reglas-v99.py --solo R180` sets `documentos_abiertos_por_el_check.R178 = 0`,
requires the rule to go **red**, restores the artifact and requires it to go **green** again:

```text
  . R180: verde -> rojo al romper `documentos_abiertos_por_el_check.R178 = 0` -> verde al restaurar
```

A check nobody has seen fail is indistinguishable from a check that does nothing, and this repository
has paid for that lesson three times.
