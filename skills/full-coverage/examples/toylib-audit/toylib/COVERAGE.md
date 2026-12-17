# toylib 1.0: coverage

Scope: `src/`, 5 files, 318 lines; 4 public functions (`toy.h`, `toy_util.h`).
Numbers: `python3 <skill-dir>/scripts/cov_stats.py toylib/coverage.json -v`.

## Reading record

- `src/solve.c` — 120 — iteration and stopping test — 见 T002
- `src/norm.c` — 40 — 2-norm without scaling — 见 T001

## Not covered

- `src/solve_s.c`, `src/util/` (158 lines): not read yet.
- `toy_free`: never named in a record.
