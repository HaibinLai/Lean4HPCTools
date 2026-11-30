# GPU differential probe brief

A probe is a small program that calls the library routine under test on chosen inputs and compares the result with
an independent reference.  Start from `<skill-dir>/examples/probe-template/probe_template.cu`.

## Rules (each one was learned from a probe that gave the wrong verdict)

1. **Reference from the documentation, not from the code or the library's own tester.**  The tester can share the
   bug (MAGMA geam: the tester's reference had the same missing conjugate).  For BLAS conventions follow reference
   BLAS/LAPACK: negative increments start at (n−1)|inc|, `beta = 0` means y is not read, Hermitian diagonals are real.
2. **Guard zones.**  Put a sentinel-filled zone before and after every output buffer and NaN in every zone the routine
   must not read; count guard writes.  An out-of-bounds write is often invisible in the result.
3. **Workspace at exactly the documented minimum**, followed by a guard.  A generous allocation hides overruns; an
   allocation below the documented minimum produces false positives.
4. **Status after the call**: synchronize, then `cudaGetLastError()`.  Print the returned `info` / return value too:
   "info = 0 with a wrong result" is a finding of its own.
5. **One case per process**, one CSV row per case starting with `r<digit>` (`r87,syr2k,...,verdict`).  A crash then
   shows as a MISSING row with its exit code (e.g. 0xC0000005) instead of killing the run.
6. **Error metrics that see NaN**: `max(e, NaN)` silently ignores NaN in C++; check `isnan` separately.
7. **Boundary sweep**: for a size limit, test just below, at, and just above (4,194,176 / 4,194,240 / 4,194,241).
   The Lean instance theorem says which values must fail.
8. **Patch verification**: compile a fixed copy of the source file and link it ahead of the library, rerun the same
   cases, and show the failing rows turn OK.  This separates "the code is wrong" from "the probe is wrong".
9. **Multi-GPU routines** can be tested with ngpu = 1; say that the ngpu > 1 paths were only read.  Single-GPU
   emulation of several devices shares copy engines and can mask races; pageable host memory can mask "host buffer
   reused too early" (use pinned memory).
10. **Fortran wrappers** can be tested from C by passing every argument by reference with the mangled symbol
    (`magmaf_zgels_`), mimicking what a Fortran 77 caller passes.

11. **Start on the CPU path when the library has one** (Ginkgo's reference executor, PETSc without GPU), then run
    the same case list on every backend and diff the rows: backend disagreements are findings of their own.
12. **Print the true residual** ‖b − Ax‖ next to the solver's reported norm and status; "converged with a wrong x"
    is the most common solver defect.
13. **Set every option explicitly** (preconditioner, norm type, initial guess): defaults such as ILU(0) on a
    tridiagonal matrix solve the system in one step and hide the defect.
14. **Rule out the probe first** when a backend crashes or a result is odd: device pointers read on the host,
    duplicate entries in generated matrices, default arguments evaluated in the probe ([debugging.md](debugging.md)).

## Shared machines

Run `gpu_status.sh` before each batch; keep cases small (a few hundred MB, seconds each); do not fill device memory to
force allocation failures on a machine someone else is using — record such findings as reading-only instead.  Delete
what you copied to the host when the audit ends, unless the owner asked to keep the environment.

## Report

The case list, the CSV, the rows that show the defect (quote numbers), the control rows that show the probe is right
(the same call with the defect's trigger removed), and any patch run.
