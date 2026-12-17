# Changes

## 0.2.0 (2026-12-16)

- New skill `full-coverage`: the full-coverage standard (every source file verified read through a per-file
  `READ_DEPTH` log, every public function touched, ❌ rows backed by output files, gaps listed), a brief template for
  one-agent reading rounds, and fragment formats.
- Tools in `skills/full-coverage/scripts/`: `cov_stats.py` (config-driven coverage numbers; named / claimed /
  verified file counts), `batches.py` (reading batches with ID blocks), `fragments.py` (check and merge a round's
  fragments), `completeness.py` (seven PASS/FAIL criteria), `privacy.py` (pre-publication scan).
- Example audit `skills/full-coverage/examples/toylib-audit` and self-tests for every new tool.

## 0.1.0 (2026-11-29)

- Skills `kernel-audit`, `lowprec-proof`, `setup`, distilled from the MAGMA 2.10.0 audit (FM4HPC).
- Tools: `lean_check.py` (build + per-theorem axiom audit), `mutate.py`, `findings.py`, `coverage.py`,
  `gpu_status.sh`, `run_cases.sh`, `remote_probe.sh`, Windows `build_probe.bat` / `run_list.ps1`.
- Examples: Lean models GridLimit, ComplexConj, StatusFlow, SliceExact, NanFold with mutations; CUDA probe template.
- `tests/run_tests.sh` self-test.
