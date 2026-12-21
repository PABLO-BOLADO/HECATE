# Evidence the report cites that is not kept in the repo

Inventory written on 2026-12-21 during the cleanup of commit `dc5fdd3f` (`v4.22.0`, round 104).
It declares what
[`docs/benchmarks/tissue-through-the-binary.md`](../benchmarks/tissue-through-the-binary.md)
publishes without a stored run, so a reader does not mistake a table for something that can be
recomputed from the tree. Nothing here deletes or rewrites the report: the sections that lack a
run file are marked in place with a line that points to this inventory.

## What is kept

- `examples/tissue-runs/` holds **136 data files** plus its `README.md`.
- The `README.md` table lists **24 files** covering the earlier tables (sections 3 to 25.2,
  2026-11-xx to 2026-12-01, the last dated file is `join-leave-bank-45.json`).
- **112 of the 136 files are not listed** in that table.
- **28 of the 150 report sections** cite a stored run file: sections 2, 3, 4, 5, 6, 7, 9, 11, 12,
  13, 14, 15, 16, 19, 47, 48, 50, 55, 56, 66, 69, 71, 74, 77, 81, 82, 84 and 85.

## What is not kept

### Runs of the report

**122 of the 150 sections cite no stored run**:

§23.1, §23.8, §23.10, §23.17–§23.18, §23.20–§23.46, §23.49, §23.51–§23.54, §23.57–§23.65,
§23.67–§23.68, §23.70, §23.72–§23.73, §23.75–§23.76, §23.78–§23.80, §23.83, §23.86–§23.150.

Every section from 23.86 to 23.150 is in that list: the last 65 sections of the report have no
stored run at all. Those sections state their results in prose and in tables, and the text is the
only record in the tree.

### Run hashes cited in §23.143

The report cites run hashes `02869bfe…`, `a2fc27e6…`, `cc3d9f6d…`, `095d7bb9…` and `0a6486e1…`.
A search of every text file in the tree finds each of them **only in the report itself**. They do
not match any artifact in `examples/`, so the runs cannot be looked up.

### Decision records

The report mentions the "three apart" / "outside models" / blind-audit decisions about 90 times.
No file in the tree records those decisions (who was asked, what was asked, what came back). They
were decisions taken outside the repo; they are not reproducible from the tree.

The action cell of §23.129 (§23.129 is one of the sections without a stored run) has an older
artifact, `examples/tissue-runs/action-cell.json`, but its `_about` says it is for the **report
section 26**, dated 2026-11-23, a different run. The bank of 100 actions of §23.129 is not in
`examples/` either.

### Outside the repo

Checked on 2026-12-21: `C:\Users\josep\Projects\hecate-head\examples\tissue-runs` holds the same
136 data files (no extra), `hecate-719` holds 4 fewer, and a bounded search of `%TEMP%` found no
run files. The missing runs are not recoverable from those directories.

## What a reader can and cannot claim

- With a file in `examples/tissue-runs/` cited by the section: the table can be recomputed from
  the stored answers.
- Without one: the section is a published result whose evidence is not in the repo. It is not
  reproducible from the tree. To replace the missing evidence, the measurement has to be run
  again with the eGPU and its output committed (phase 5 of
  [`saneamiento-2026-12.md`](saneamiento-2026-12.md)).
