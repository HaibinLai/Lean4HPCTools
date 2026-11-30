# Defect mechanisms: a reading checklist

Sections 1–9 recurred across the MAGMA 2.10.0 audit; 10–17 were added from the Ginkgo 796a388 and PETSc 3.26.2
audits (FM4HPC `operators/ginkgo/`, `operators/petsc/`).  For each: what to look for, a grep that finds candidates,
how to model it, and an example finding (FM4HPC `operators/magma/FINDINGS.csv`).

Measured distribution (305 counted findings): status handling 39%, wrong numerical result 30%, memory and sizes 22%,
build/API/docs 6%, concurrency 3%.  44% need only normal input; NaN/Inf triggers 7%.  Defects concentrate in glue
code (drivers, format conversion, batched dispatch, status plumbing, complex conventions), not in the core kernels.

## 1. Copied code not adapted to its new convention
- LAPACK argument numbers copied from a shorter signature (`xerbla(-13)` for argument 14); `lda = n` copied into a
  routine whose matrix has `m` rows.
- Complex versions with a wrong conjugate: syr2k given `conj(alpha)` (M306), zlarf applying Hᴴ while documented as H
  (M312), `MAKE(d, 1)` meaning d + i where d was meant (M311), ConjTrans treated as Trans.
- grep: `xerbla`, `info = -`, `CONJ`, `MAKE(`, `ConjTrans`.  Model: `ComplexConj.lean`, argument-number tables.

## 2. Quick returns and edge sizes
- k = 0 or alpha = 0 returning before `C := beta*C`; n = 1, m = 0 (zlarf modifies C for m = 0, M313); tails that are
  not a multiple of 16/32/128.
- grep: `if ( n == 0`, `return`, `% 32`, `/ 64`.  Model: bounded search over sizes 0..2·block.

## 3. Host and device copies out of sync
- CPU–GPU hybrid algorithms that update one copy and read the other (geqp3 column swaps).
- grep: `setmatrix`, `getmatrix`, `_async` near the update.

## 4. Status lost, overwritten or never set
- A callee's return value ignored; a later successful call resetting `info = 0`; an error path that returns without
  setting `*info` (applyQ_v2: info = 0 with wrong eigenvectors, M315).
- grep: calls whose return value is discarded, `*info = 0` after a loop, `return MAGMA_ERR` without `*info`.
  Model: `StatusFlow.lean` (defect theorem + fixed-version contract).

## 5. Workspace and size arithmetic
- Documented lwork smaller than what the code uses (or larger than what it checks: hemv_mgpu lhwork, M316);
  32-bit `int` offsets `j*ld` overflowing.
- grep: `lwork`, `ldwork`, `lhwork`, `int ` offsets in kernels.  Model: inequalities in `Nat`, `iff` on n.

## 6. NaN/Inf slipping through comparisons
- `if (x > tol)` is false for NaN, so the check passes; max-folds that drop NaN; `beta = 0` still reading y.
- grep: `> tol`, `< eps`, `fmax`, `beta *`.  Model: a three-valued number type (finite / inf / nan) with the code's
  comparison.

## 7. Build configuration and platform branches
- HIP vs CUDA branches, ILP64, `long` being 32-bit on Windows, wrappers generated from mis-typed prototypes
  (Fortran wrappers treating host arrays as device handles, M317/M318), files left out of the build (M320).
- grep: `#ifdef`, `MAGMA_ILP64`, `devptr`, build lists (Makefile.src, CMake).

## 8. Hard-coded resource limits
- Shared arrays sized for a fixed thread count (`sum[128]` used by k threads); `<<<1, nrhs>>>` failing for
  nrhs > 1024; gridDim.y/z > 65535 without a chunk loop; chunk loops whose last chunk can be empty or that forget the
  `+i` offset (laswp_vbatched, M299); shared-memory leading dimensions that alias.
- grep: `__shared__`, `<<<`, `dim3 grid`, `65535`, `max_blocks`, loops over `i += chunk`.
  Model: `GridLimit.lean`.  For every chunk loop check three things: the in-chunk offset, an empty last chunk, an
  unchunked dimension above the limit.

## 9. Concurrency and memory model
- Hand-offs between queues without events, rotating buffers reused too early, warp reductions without
  synchronisation, host buffers rewritten before an async copy finished.
- Test with real multi-GPU when possible; one GPU emulating several can mask these.

## 10. Stopping tests and their inputs (iterative solvers)
- The test itself may be right while its input is wrong: unscaled `sqrt(dot(x, x))` overflows for |x| ≈ 1e154 and
  underflows for 1e-170, so ‖b‖ = Inf gives a spurious divergence and ‖b‖ = 0 a fake convergence with x = 0 (Ginkgo
  G002, PETSc P002); a norm taken before the last update (G033, `StaleNorm.lean`); `rnorm` passed as 0 on
  iterations that skip the norm (P012); NaN compared with `<=` never stops (G001).
- Prove the test for all doubles with ESBMC (PETSc `KSPConvergedDefault` is sound and NaN-safe), then audit what
  feeds it.  grep: `ComputeNorm`, `rnorm =`, `converged(`, `check(`, `ttol`, `rtol *`.

## 11. Solution update versus tested residual
- The reported residual belongs to an iterate the solver does not return: right preconditioning without unwinding
  (PETSc BCGSL returns x0 + y instead of x0 + B y, P013), the unwind applied to the initial guess too (CGS / TFQMR /
  TCQMR / IBCGS, P016), a correction applied twice after the break (Chebyshev 4th kind, P018), a stopped column
  still moved (Ginkgo IDR G008, GMRES multi-rhs G009), a stale saved guess added to a later solve (P017).
- Probe: always print the *true* residual ‖b − Ax‖ next to the reported one.

## 12. Exact convergence, breakdown and degenerate inputs
- Lucky breakdown divides 0 by 0 (Ginkgo G012, IDR m_kk = 0; PETSc GMRES `tt < hapbnd` misses tt = 0, P021);
  absolute thresholds that are not scale-invariant (SYMMLQ 1e-18 → x = 0 for b = 1e-10, P019; IDR 10·eps·nr, P027;
  PCSVD 1e-12 in single precision, P028); dead checks (`abs(x) < 0.0`, P024).
- Inputs: A = I, A = 2I, b = 0, an exact initial guess, A = 1e-16 I, b = 1e-10.

## 13. Workspace used before it is written
- A workspace vector created fresh and passed as the *output* of an operation that reads it: an iterative-solver
  preconditioner uses its output as initial guess (Ginkgo G068); intermediate multigrid levels never zeroed when the
  pre-smoother is null (G032).  Symptom: different results in different processes; see debugging.md.

## 14. Host / device and type-layout assumptions
- `std::complex<T>*` reinterpreted as `cuDoubleComplex*` (alignment 8 vs 16, G036); host code reading device memory
  (G059); kernels that `break` at the first padding entry where the host code skips it (Ell, G050 / G066); 0-row
  matrices dividing by the row count on the device only (G053); strategy data computed from all-zero row pointers
  when the matrix is filled in place (G054).

## 15. Conventions for zero scalars and duplicates
- `beta = 0` must overwrite (NaN·0 = NaN otherwise); scalar 0 is often special-cased while a row of zeros is not
  (Ginkgo G043, G022); duplicate triplets summed by one format and overwritten by another (G035).

## 16. Option and state handling
- Static counters left incremented by error exits (PETSc `level`, P001); objects installed twice freed and reused
  (P010); NULL contexts dereferenced by setters (P011); range checks done after an int64 → size_t conversion (Ginkgo
  G062); options parsed into a context that a later option replaces; settings sticky after the first setup (P007).

## 17. Low-precision factors inside high-precision solvers
- See the lowprec-proof skill: unscaled demotion of residuals (P031), a nonlinear low-precision preconditioner under a
  non-flexible Krylov method (P032), float conversion helpers that flush subnormals or round twice (G039, G041).

## Also check
- Negative increments indexed from the base pointer (reads before x, writes before y: M309).
- Documentation that promises "[in]" for an argument the routine overwrites (hemm_mgpu symmetrizes A, M310).
- Routines that print "not implemented" and return without cleanup (applyQ_v2_m side = Right leaks ~194 MiB, M314).
