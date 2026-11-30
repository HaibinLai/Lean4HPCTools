# Changes

## 0.2.0 (2026-11-30)

- From the Ginkgo 796a388 and PETSc 3.26.2 audits (FM4HPC `operators/ginkgo/`, `operators/petsc/`).
- kernel-audit now covers sparse-solver libraries on CPU and GPU.
  - New sections 4b (debug, patch, regress) and 4c (stronger evidence).
  - New references: `verification-ladder.md`, `esbmc.md`, `debugging.md`, `regression.md`.
  - mechanisms.md has new sections 10–17: stopping-test inputs, solution versus tested residual, exact convergence
    and breakdown, workspace read before write, host/device layout, zero scalars and duplicates, option state, and
    low-precision factors.
  - probe-brief.md has new rules 11–14.
- lowprec-proof: a checklist for mixed-precision iterative refinement (residual demotion, nonlinear low-precision
  preconditioner under non-flexible Krylov, stale or unscaled norms, exhaustive checks of conversion helpers).
- setup: ESBMC, Guard Malloc, building dependencies inside the library's scratch tree.
- Tools: `verbatim.py`, `esbmc_run.sh`, `windows/run_esbmc.bat`, `regr_compare.py`, `determinism.sh`,
  `windows/win_crash.hpp`.  `findings.py` accepts evidence `cpu-and-gpu-confirmed`.
- Examples: Lean model `StaleNorm` with mutations (all detected); `examples/esbmc-template/`, whose three properties
  were checked with ESBMC 8.8 (1 and 3 proved, 2 refuted with rnorm = NaN).
- `tests/run_tests.sh` covers the new tools (ESBMC properties when `ESBMC` is set, UNAVAILABLE otherwise).

## 0.1.0 (2026-11-29)

- Skills `kernel-audit`, `lowprec-proof`, `setup`, distilled from the MAGMA 2.10.0 audit (FM4HPC).
- Tools: `lean_check.py` (build + per-theorem axiom audit), `mutate.py`, `findings.py`, `coverage.py`,
  `gpu_status.sh`, `run_cases.sh`, `remote_probe.sh`, Windows `build_probe.bat` / `run_list.ps1`.
- Examples: Lean models GridLimit, ComplexConj, StatusFlow, SliceExact, NanFold with mutations; CUDA probe template.
- `tests/run_tests.sh` self-test.
