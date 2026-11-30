# Debugging crashes, wrong results and nondeterminism

Steps that turned "unexplained" rows into root causes (Ginkgo G036, G059, G068 were found and patched this way).

## A crash on Windows
1. Include `<skill-dir>/scripts/windows/win_crash.hpp` in the probe and link `dbghelp.lib`: the report names the
   faulting module, the nearest exported symbol and the stack.  Exit codes: 0xC0000005 access violation,
   0xC0000094 integer division by zero, 0xC0000409 stack buffer overrun / abort.
2. An access violation at address 0xffffffffffffffff is a general-protection fault (often an aligned SIMD load from
   a misaligned address), not a wild pointer.
3. Use the library's own operation log when it has one (Ginkgo: a `Stream` logger on the executor prints every
   operation launch; the last launched-but-not-completed operation is the culprit).
4. Use the vendor library's API log to compare the library's call with a direct call:
   `CUBLAS_LOGINFO_DBG=1 CUBLAS_LOGDEST_DBG=stderr CUBLASLT_LOG_LEVEL=5` prints every argument, descriptor, pointer
   and stream.  If sizes and descriptors agree, compare pointer addresses (alignment) and modes.
5. Reproduce the difference in a ten-line program that calls the vendor library directly (G036: alpha or beta at
   8 mod 16 crashes `cublasZgemm` for m = 1 and `cublasZgemv`; at 0 mod 16 it works).  Then the cause is proved.

## Alignment of host scalars
`std::complex<double>` has alignment 8; `cuDoubleComplex` / `double2` has alignment 16.  Reinterpreting the
address of a local `std::complex<double>` as `cuDoubleComplex*` is undefined behaviour and crashes when the
vendor code uses an aligned load.  Fix: `alignas(16)` on the locals.  Lean: an 8-aligned slot need not be
16-aligned; a 16-aligned slot is both.

## Host code reading device memory
A logger or printer that makes a host copy and then reads the original (`tmp = clone(master, mtx)` followed by
`mtx->at(i, j)`) works on CPU executors and crashes on GPU ones (G059).  Probes can make the same mistake (reading
`get_conditioning()` or a batch log array on the host when it lives on the device): rule out the probe first.

## Memory errors on macOS
`DYLD_INSERT_LIBRARIES=/usr/lib/libgmalloc.dylib` (Guard Malloc, ships with macOS) puts every allocation on its own
page: out-of-bounds writes and use-after-free crash at the access.  It found PETSc P005 (CG writes `d[0]` of a
zero-length array) and P010 (a convergence context freed and reused).  Run the same case without it as the control.

## Nondeterminism means uninitialised memory (or a race, or a seed)
1. A deterministic routine on fixed input must print the same output in every process:
   `bash <skill-dir>/scripts/determinism.sh 6 <probe> <case args>`.
2. If it varies, split the computation (inner solver alone, one object reused, fresh objects each time) to find the
   part that varies; workspaces created fresh are the usual suspect.
3. macOS often returns zero pages, which hides the defect (`MallocPreScribble=1` does not always help); Windows heaps
   show it.  G068: Gmres / CbGmres / Gcr / Idr apply an iterative-solver preconditioner into never-written
   workspace, and the inner solver uses it as its initial guess: 5 distinct results in 6 runs, 2 of them NaN.
4. Control: set the inner solver's initial guess to zero; all runs become identical.

## Probe artefacts seen in practice
- Duplicate triplets in generated matrices: CSR keeps both (SpMV sums), Dense keeps one: convert only duplicate-free
  data (and the difference is itself a defect, G035).
- Default arguments evaluated in the caller: `CudaExecutor::create` picked managed memory because the *probe* was
  compiled without NDEBUG.
- zsh does not split `$var`; use `${=var}` or arrays when a case line holds several arguments.
- cmd splits `-DN=3` at `=`; quote defines passed to .bat files.
- Default preconditioners hide solver defects: an ILU(0) of a tridiagonal matrix is an exact LU, so every Krylov
  method converges in one step; set the preconditioner explicitly in every case.
