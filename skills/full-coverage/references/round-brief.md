# Brief for one reading round (template)

Copy, fill the `{…}` fields, and give it to **one** agent.  Keep machine names, user paths and credentials out of
anything the agent writes into the repository; tell it what to call the probe machine instead ("the lab machine").

---

# Round {N}: read {LIB} {VERSION}, batches {B..}, started {START}. FINAL REPORT DUE {DEADLINE}.

You are the only agent this round.  Read this file fully first.

## Context
- Records: inventory `{INVENTORY}` (rows {FIRST}–{LAST}; cite existing IDs instead of re-reporting), coverage document
  `{COVERAGE_DOC}`, lists in `{LISTS_DIR}`.  Numbers now: `python3 {SKILL}/scripts/cov_stats.py {CONFIG} -v`
  (text only, may run anywhere).
- Source tree (read-only, pinned version): `{SOURCE_TREE}` on `{READ_HOST}`.  Never modify it.
- Probes run only on `{PROBE_HOST}` in `{WORK_DIR}`; share it ({THREADS} threads at most, check the load first).
  Never build or run probes elsewhere.

## Work, in this order
For each batch, write its fragments as soon as the batch is done, so an interruption loses one batch.
1. {B01} — `{BATCH_DIR}/B01.txt` ({FILES} files, {LINES} lines: {MODULES}).  IDs {ID_BLOCK}.
2. {B02} — …
3. API probes (optional) — for still-untouched public functions (`cov_stats.py -v` lists them): per numeric function
   exact 2^k scaling of the inputs, a NaN input, a boundary input (n = 0, tol = 0); check status codes and results.
If time runs short, stop at a batch boundary; an honest finished subset beats a rushed whole.

## What "read" means
- Display every line of the file (`sed -n 1,400p`, `sed -n 401,800p`, … to the last line).  grep hits, `head`,
  filtered output or "skimmed" are `partial`.
- Generated variants (s/d/c/z precision, p* MPI, deprecated copies): read one variant fully, then `diff -u` the
  others against it, look at every hunk and say what differs.  That is `diff`, not `full`.
- Look for acceptance-logic and numerical defects: stopping tests and tolerances (do they survive exact 2^k scaling
  of the inputs?), NaN/Inf handling (does a NaN pass a `<` test?), status and info codes (dropped, wrong value), the
  wrong quantity tested, overflow/underflow, mixed-precision fallbacks, workspace sizes.

## Marks and wording
- ❌ only when a probe output reproduces the defect (kernel-level only: say so).  Otherwise ⚠️ plus "未查" (not
  checked) or "未追踪" (cause not traced) and the probe that would confirm it.  ✅ no problem; 📄 matches the docs.
- "Bit-identical" / 逐位相同 only where the output shows bits, hex or a hash; otherwise "same to N printed digits".
- Plain short sentences; {LANGUAGE} for coverage and findings text.

## Output (nothing else; no git; do not edit the inventory, the lists or the coverage document)
- Probe directories: `{PROBE_DIR}/<round>_<batch>/` with `run.sh` (paths as placeholders such as `$SRC`, `$BUILD`),
  probe sources and small text results (no binaries, no NUL bytes, < 200 KB).  Delete leftovers you do not use.
- Fragments in `{FRAGMENT_DIR}` (formats: fragments.md): `READ_DEPTH.tsv`, and per batch `<B>_coverage.md`,
  `<B>_findings.md`, `<B>_backfill.tsv`; for the probe step `API_findings.md`, `API_backfill.tsv`.
- Before you finish: `python3 {SKILL}/scripts/fragments.py check {CONFIG} {FRAGMENT_DIR} --ids {ALL_BLOCKS}` must
  print PASS, and `python3 {SKILL}/scripts/privacy.py {PROBE_DIRS} {FRAGMENT_DIR}` must print PASS.

## Never
- Never post issues, comments or patches upstream, or contact maintainers.  Never commit secrets.
- Never write user names, home or temp paths, host names or addresses into the probe directories or fragments.
- Kill only processes you started; leave nothing running when you report.

## Final report (English, ≤ 60 lines)
Per batch: files `full` / `diff` / `partial` / `none` (from READ_DEPTH, not from memory); findings (ID, mark, one
line, evidence file); probes run and what is left on the probe machine (directories, sizes, packages installed).
