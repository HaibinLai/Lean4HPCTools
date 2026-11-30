---
name: lowprec-proof
description: "Prove (or refute) what a low-precision kernel promises: FP64 emulation on INT8/FP16 tensor cores (Ozaki splitting, CRT schemes, fixed-point ESC estimates), compensated low-precision accumulation (Kahan in bf16), slice exactness, accumulator range, componentwise error bounds, and mixed-precision iterative-refinement acceptance tests. Core Lean 4 integer-lattice models of floating point, plus a numerical cross-check. Use for Ozaki/ozIMMU/GEMMul8/cuBLAS emulation, bf16/fp16 accumulation, IR convergence contracts, or NaN handling in acceptance tests."
---

# Low-precision kernel proofs

Low-precision kernels that emulate higher precision rest on a few arithmetic claims: a slice is representable, an
accumulation is exact, a reconstruction stays in range, an estimate never underestimates, an error stays below a
bound, an acceptance test rejects what it should.  Each claim has preconditions the implementation may not enforce.
This skill proves the claim under its preconditions and then looks for the inputs where the code does not establish
them — the defects live there (optimi's Kahan step does not enforce |c| ≤ |w|; ozIMMU's auto mode bounds the average
mantissa loss where the error bound needs the maximum; a cuBLAS ADP sentinel is safe only below a threshold).

The modelling patterns and proof shapes are in [lowprec-brief.md](references/lowprec-brief.md).  The Lake project,
`lean-check.sh`, `mutate.py` and the findings register are shared with the [kernel-audit skill](../kernel-audit/SKILL.md)
(`<kernel-audit>/scripts/`, `<kernel-audit>/examples/lean-template/`, where `SliceExact.lean` and `NanFold.lean` are
small worked examples).

## Steps

1. **State the claim from the source of truth**: the paper's lemma, the library's documentation, or the comment the
   kernel cites.  Write down every precondition (exponent range, k bound, rounding mode, no overflow/subnormals).
2. **Read the kernel** and list where each precondition is or is not established: which bound is checked, which is
   assumed, which constant was fitted.  Pin the commit.
3. **Model on the integer lattice** ([brief](references/lowprec-brief.md) §1): values as integer multiples of the
   smallest quantum, representability `Rep p z`, rounding as an abstract nearest function or a concrete `lattice p`.
4. **Prove the positive contract** under the preconditions (exactness, range, bound, soundness), for every size.
5. **Prove the boundary**: that each precondition is necessary (a concrete counterexample when it fails), and evaluate
   whether the implementation's inputs can violate it (`avg_not_max`, `sentinel_iff`, `k1_needs_special_case`).
6. **Cross-check numerically** what Lean does not cover (the floating-point steps, the hardware accumulation order):
   exhaustive GPU checks over small formats, or a fitted model checked against the library's output bit-for-bit.
   Say which parts are proved and which are measured.
7. **Header**: every model file ends its header with *PROVED* and *NOT PROVED / empirical* lists (see brief §4).
8. Run `lean-check.sh` (PASS) and `mutate.py` (all DETECTED); record defects in FINDINGS.csv as in kernel-audit.

## Mixed-precision iterative refinement: what to check (Ginkgo, PETSc)

- **Demotion of the residual**: a correction residual cast to the low precision without scaling underflows to 0 for
  small systems, the correction is 0 and the preconditioned norm 0 passes the test (PETSc P031: CONVERGED_ATOL with
  true relative residual 2e-8).  Prove the flush and its effect; test with b scaled by 1e-37 against b scaled by 1.
- **The low-precision factor is not a fixed linear operator** (it rounds its input): non-flexible Krylov methods
  (GMRES, CG) on top of it accept their recursive residual while the true one stalls (P032: rtol 1e-12, true 1.2e-6;
  FGMRES and Richardson reach 2e-13).  Model: a non-additive M breaks Σ yᵢ M vᵢ = M(Σ yᵢ vᵢ).
- **The norm fed to the acceptance test**: stale (before the last update, `StaleNorm.lean`), unscaled (overflow fakes
  convergence, Ginkgo G002), or NaN compared with `<=` (G001).  Prove the test itself with ESBMC, then the inputs.
- **Conversion helpers** of half / bfloat16 types: check them exhaustively (all 2³² floats); Ginkgo's host
  conversions flush every subnormal (G039) and round double → half twice (G041).
- **Matrix demotion**: entries outside the low-precision range become Inf / 0 with no check (P030).

## Report

For each claim: the statement in the kernel's terms, its preconditions, whether the code establishes each one, the
theorem names, the counterexample for each unenforced precondition with its effect on the result, and what was only
measured.  State the evidence meanings from `<kernel-audit>/references/evidence.md`.
