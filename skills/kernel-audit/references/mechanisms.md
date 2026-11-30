# Defect mechanisms: a reading checklist

Each mechanism recurred across the MAGMA 2.10.0 audit.  For each: what to look for, a grep that finds candidates,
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

## Also check
- Negative increments indexed from the base pointer (reads before x, writes before y: M309).
- Documentation that promises "[in]" for an argument the routine overwrites (hemm_mgpu symmetrizes A, M310).
- Routines that print "not implemented" and return without cleanup (applyQ_v2_m side = Right leaks ~194 MiB, M314).
