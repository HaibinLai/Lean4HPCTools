# Changes

## 0.1.0 (2026-11-29)

- Skills `kernel-audit`, `lowprec-proof`, `setup`, distilled from the MAGMA 2.10.0 audit (FM4HPC).
- Tools: `lean_check.py` (build + per-theorem axiom audit), `mutate.py`, `findings.py`, `coverage.py`,
  `gpu_status.sh`, `run_cases.sh`, `remote_probe.sh`, Windows `build_probe.bat` / `run_list.ps1`.
- Examples: Lean models GridLimit, ComplexConj, StatusFlow, SliceExact, NanFold with mutations; CUDA probe template.
- `tests/run_tests.sh` self-test.
