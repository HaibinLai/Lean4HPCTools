# Bounded model checking of library source with ESBMC

ESBMC (SMT-based bounded model checker for C/C++) unrolls loops up to a bound, treats `nondet_*()` inputs as all
values (doubles include NaN, ±Inf, subnormals; IEEE semantics in the SMT floating-point theory) and checks user
assertions plus automatic memory-safety properties.  "VERIFICATION SUCCESSFUL" is a solver-checked proof for every
input within the bound; "VERIFICATION FAILED" prints a counterexample.

## Harness from verbatim source lines
1. Pick the decision logic or the loop nest of the routine (tens of lines, not the whole file).
2. Write a template: stand-in types with the same member names as the library's (matrix views, accessors, the solver
   object with only the fields used), macros reduced to no-ops (`PetscCall(x)` → `(x)`, logging → `0`), and
   `@@VERBATIM <file>:<a>-<b>@@` lines where the library code goes.  Copy small helper macros verbatim too (e.g.
   `PetscMax`), because their NaN behaviour matters.
3. `python3 <skill-dir>/scripts/verbatim.py build <src> <template> <harness>`; `verbatim.py check` re-verifies later.
4. Properties as `#if PROP == n` blocks in `main`: inputs from `nondet_*`, preconditions with `__ESBMC_assume`, the
   claim with `assert`.  Typical claims: soundness (a converged reason implies the documented test), NaN safety,
   progress, equality with a specification computed in the same order, memory safety without input validation.
5. `bash <skill-dir>/scripts/esbmc_run.sh <harness> <unwind> 1,2,3` (or `windows/run_esbmc.bat`).  Keep unwinding
   assertions on: a FAIL on "unwinding assertion" means the bound is too small, not a defect.
6. Example: `<skill-dir>/examples/esbmc-template/` (a toy acceptance test: property 2 fails with rnorm = NaN).

## What worked (Ginkgo, PETSc)
- Ginkgo reference batch Ell SpMV: equal to the specification for every placement of padding and every double
  (1 row × 3 slots, 15 s); the CUDA kernel's loop body run with `threadIdx.x = 0, blockDim.x = 1` fails with the
  padding counterexample (G066) and passes when padding is assumed to be at the end.
- Ginkgo reference Csr SpMV: equal to the in-order sum for every valid 3 × 3 structure with ≤ 6 entries (21 s);
  without the column-range assumption, an array-bounds failure at the verbatim line `sum += val * b_vals(col, j)`.
- PETSc `KSPConvergedDefault`: soundness, NaN safety and progress proved for all doubles; a label counterexample
  (`rnorm == atol` reported as RTOL, P029).

## Pitfalls
- Cost: double multiplications behind symbolic array indices are expensive for z3 (2 × 3 Ell did not finish in 30
  minutes).  Shrink one dimension; argue independence (rows are independent) instead of growing the bound.
- Spec order: compute the specification in the same summation order as the code, or floating-point
  non-associativity produces spurious counterexamples; state that the order is part of the specification.
- Symbolic `nondet_int` sizes need `__ESBMC_assume` ranges that keep array indices in bounds; otherwise the first
  failure is the harness's own out-of-bounds access.
- Windows release build: only z3; no `--timeout`; its `<cmath>` model does not parse (test NaN as `x != x`);
  single-letter macros clash with its STL headers; pass all `-D` options in one quoted argument to a .bat; stop the
  calling script, not only `esbmc.exe`.
- macOS release build links Homebrew's z3, LLVM and Boost dynamically; the Windows and Linux builds are
  self-contained.
- CUDA code is checked as sequential C++ (one thread, or a loop over threads): races and the memory model are not.
