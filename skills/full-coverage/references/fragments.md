# Fragment files of a reading round

The agent writes these into one fragment directory per round (outside the published tree or in a scratch
directory the coordinator names), batch by batch.  `fragments.py check` validates them; `fragments.py merge` moves
them into the records.  Names: `<B>` is the batch name from `batches.py` (B01, B02, …); `API` for a probe-only batch.

## `READ_DEPTH.tsv` (one per round, required when any file was read)

```
path<TAB>status<TAB>what was displayed
src/solve/check_tol.c	full	sed -n 1,320p; sed -n 321,612p (612 lines)
src/solve/check_tol_s.c	diff	diff -u against src/solve/check_tol.c: 14 hunks, types and the eps constant only
src/kernels/block_template.c	partial	macro table 60-470; driver 1340-1420; kernel bodies never displayed
src/gpu/rocm/solver.cpp	none	not opened (no AMD GPU; out of time)
```

Status: `full` (every line displayed), `diff` (variant compared hunk by hunk against a `full` file named in column 3),
`partial`, `none`.  Write the row from the commands actually run, not from memory; the coordinator compares it with
the command log.  Every file of the batch gets a row, including the ones not finished.

## `<B>_coverage.md`

One line per file of the batch, in the form `coverage_stats` and the coverage document use:

```
- `src/solve/check_tol.c` — 612 — stopping test of the iterative solver: relative residual against tol·‖b‖ — 见 T012
- `src/solve/check_tol_s.c` — 598 — single-precision copy; differs only in types and eps — 无问题
- `src/kernels/block_template.c` — 9911 — SIMD Householder kernels; only the driver was read — 疑点：kernel bodies 未查
```

The separator is ` — ` (em dash with spaces), the line count must match `source_files.txt` (±1), and the verdict
is one of: no problem, `见 <ID>` (see finding), or a doubt marked not checked.

## `<B>_findings.md`

A markdown table, one row per new finding or per extra evidence for an old one:

```
| ID | mark | file:line | short description | evidence |
|---|---|---|---|---|
| T012 | ❌ 静默 | `src/solve/check_tol.c:88` | `!(r > tol)` accepts a NaN residual; returns success | `experiments/toylib/nan_tol/result.txt` |
| T013 | ⚠️ | `src/solve/check_tol.c:140` | tolerance not scaled under 2^k scaling; cause 未追踪 | probe would be: scale A and b by 2^-600 |
| T003 | ❌ | `src/solve/norm.c:51` | 补证据: also reproduced with 4 processes | `experiments/toylib/mpi4/result.txt` |
```

IDs come from the block the brief assigns (`batches.py --ids`); a row about an existing ID says 补证据 (extra evidence).
A ❌ row must cite an output file that exists in the repository (probe directory with `run.sh`, small text results
without NUL bytes and without private paths).  `findings_columns` in the config sets another column count (for
inventories with more columns); `merge` joins the evidence into the description cell for the 4-column inventory form
`| ID | mark | location | description<br>证据：evidence |` unless `--keep-columns`.

## `<B>_backfill.tsv`

```
file<TAB>src/solve/check_tol.c<TAB>read<TAB>COVERAGE.md reading record
func<TAB>toy_solve_tol<TAB>probe-call<TAB>experiments/toylib/nan_tol/probe.c:31
```

`file … read` only for files whose READ_DEPTH row is `full` or `diff`.  `func … probe-call` only for functions a
probe called in a run whose output is in the repository; the evidence cites the probe file.  Names exactly as in
the lists (`fragments.py check` rejects anything else).
