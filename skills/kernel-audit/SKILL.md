---
name: kernel-audit
description: "Audit a numerical library (GPU BLAS/LAPACK-style dense, batched, sparse and mixed-precision kernels, or sparse solver libraries such as Ginkgo and PETSc on CPU and GPU) for defects: read the code, model each candidate defect in core Lean 4 (a general theorem plus a concrete instance), confirm it with a GPU differential probe, and record it in a FINDINGS.csv register. Use for kernel bug hunting, MAGMA/cuSOLVER/cuBLAS-style library audits, Lean models of launch configuration, status propagation, workspace sizes, complex conventions, stopping criteria, or low-precision kernels; bounded model checking of the source with ESBMC."
---

# Kernel audit: Lean models + GPU differential tests

Find defects in a numerical GPU library and leave evidence a maintainer can check: a source citation, a Lean theorem
that states the defect for every size, and a GPU run that reproduces it.  The method was developed on MAGMA 2.10.0
(319 findings, public in FM4HPC `operators/magma/FINDINGS.csv`) and extended on Ginkgo 796a388 (69 findings,
`operators/ginkgo/`) and PETSc 3.26.2 (33 findings, `operators/petsc/`).

The skill directory is `<skill-dir>`.  Scripts are in `<skill-dir>/scripts/`, templates in `<skill-dir>/examples/`.
All scripts print `PASS`/`FAIL`/`READY`/`UNAVAILABLE` lines and exit 0 / 1 / 2 (usage) / 3 (tool missing); treat
3 as "not checked", never as a pass.

## 0. Set up once per target library

1. Keep the library source read-only in a scratch directory; record its version or commit.
2. Create the audit layout in the user's repository (ask where if unclear):
   - `lean/` Lake project: copy `lakefile.lean` and `lean-toolchain` from `<skill-dir>/examples/lean-template/`;
     models go to `lean/Model/<Name>.lean` with `<Name>.mutations` beside them;
   - `FINDINGS.csv`: `python3 <skill-dir>/scripts/findings.py init FINDINGS.csv`;
   - `probes/`, `cases/`, `results/<round>/` for GPU work.
3. Run `bash <skill-dir>/scripts/lean-check.sh lean` (expects PASS) and, when a GPU host is used,
   `bash <skill-dir>/scripts/gpu_status.sh [--host <h>]` (expects READY).  The [setup skill](../setup/SKILL.md) covers
   missing tools.

## 1. Pick targets

- Measure what is left: `python3 <skill-dir>/scripts/coverage.py --root <lib> --header ... --sources ... --findings
  FINDINGS.csv --docs ... --probes ...` lists public functions never named and source files never read.
- Work in rounds of one code family (e.g. "batched BLAS", "two-stage eigensolver back transformation", "Fortran
  wrappers").  Read whole files: the defect is often in a caller or a sibling copy.
- Use [mechanisms.md](references/mechanisms.md) as the reading checklist; each mechanism lists what to grep for.
- To read many files, delegate: one agent per family (for a solver library: stopping-test framework, solver
  implementations, preconditioners and factorizations, formats and conversions, mixed precision), each told the files, the checklist, the register to
  deduplicate against, and to report `file:line`, the public routine, the mechanism with quoted code, a concrete
  triggering input with expected vs actual, single-GPU testability and confidence.  Agents report; they do not edit.

## 2. Triage every candidate yourself

- Re-read the quoted lines in the source.  Subagent reports are leads, not evidence.
- Deduplicate: `python3 <skill-dir>/scripts/findings.py find FINDINGS.csv <routine> <file>`; search both the file
  name and the routine name (rows are registered under either).
- An extension of a known defect to new routines is added to the existing row (`routines`, `source_file`,
  `where_recorded`), not a new row.  A new mechanism or a worse impact (e.g. a read becomes an out-of-bounds write)
  is a new row that cites the old one.
- Drop candidates that need an impossible input, dead code (no header, no caller), or pure style.

## 3. Model each defect in Lean

Follow [lean-brief.md](references/lean-brief.md).  In short: transcribe the arithmetic or status flow with the
code's own constants and division, keep a bounded `#guard` search, prove a general theorem (usually an `iff` that
pins down exactly when the defect occurs) and a `decide` instance whose numbers are the ones the GPU run will print.
Then:

```shell
bash <skill-dir>/scripts/lean-check.sh lean --log lean/axioms.txt      # PASS: no sorry, axioms ⊆ {propext, Classical.choice, Quot.sound}
python3 <skill-dir>/scripts/mutate.py lean lean/Model/<Name>.mutations   # every mutation DETECTED
```

For low-precision emulation kernels (Ozaki splitting, exact accumulation, CRT, error-bound contracts) use the
[lowprec-proof skill](../lowprec-proof/SKILL.md).

## 4. Confirm on the GPU

Follow [probe-brief.md](references/probe-brief.md): reference from the documentation, guard zones, exact-size
workspace, one case per process, `cudaGetLastError` after the sync, and a patch build to show the fix.

- Check the GPU first (`gpu_status.sh`); on a shared machine keep cases small and stop if it becomes busy.
- Run with `run_cases.sh` (Linux), `remote_probe.sh` (Linux over ssh) or `windows/run_list.ps1`.
- Fix the probe, not the verdict: when a row looks wrong, check the probe's reference and arguments first
  (a NaN that the error metric ignores, a workspace below the documented minimum, a wrong `ld`).  Rerun the
  corrected cases into a second CSV and say which rows it supersedes.

## 4b. Debug what you cannot explain, then patch and regress

- Crashes, odd backend differences and run-to-run differences are leads: follow [debugging.md](references/debugging.md)
  (crash reporter, operation and vendor API logs, Guard Malloc, `determinism.sh`).
- When a root cause is found, patch, rebuild incrementally, and regress the full case list on every backend with
  `regr_compare.py` ([regression.md](references/regression.md)); explain every changed row.

## 4c. Stronger evidence than a model

[verification-ladder.md](references/verification-ladder.md) lists what each level proves: repaired-logic theorems,
executable conformance of the Lean models against the compiled library, exhaustive checks of finite functions,
small-scope exhaustive checks, and bounded model checking of the library's own lines with ESBMC
([esbmc.md](references/esbmc.md), `verbatim.py`, `esbmc_run.sh`, `examples/esbmc-template/`).

## 5. Record

- One row per defect: `python3 <skill-dir>/scripts/findings.py add FINDINGS.csv --routines ... --evidence gpu-confirmed
  --lean-theorems ... --where-recorded "results/<round>/TRIAGE.md, <csv>"`; columns and vocabularies are in
  [findings-schema.md](references/findings-schema.md).  `findings.py validate` must PASS.
- One `results/<round>/TRIAGE.md` per round ([template](references/triage-template.md)): per defect the cases and the
  measured numbers, then what was read and found clean, then the Lean theorem names.
- Keep counts in one place (`findings.py stats`, `coverage.py`); documents quote them, they do not recount by hand.
- Never publish unfiled vendor reports or private host names; ask before pushing anything.

## 6. Report

Lead with what goes wrong for a caller, in the library's terms: routine, input, expected vs actual, `file:line`,
evidence level ([evidence.md](references/evidence.md)), and the Lean theorem name.  Then a table per round, what is
still unchecked (multi-GPU paths tested with one GPU, emulated callers, reading-only rows), and the commands to
rerun: `lean-check.sh`, `mutate.py`, the case list.
