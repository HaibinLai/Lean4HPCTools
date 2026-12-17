---
name: full-coverage
description: "Scan a numerical library to a checkable full-coverage standard: every in-scope source file read line by line (with a per-file reading log), every public function touched, every reproduced defect backed by an output file, gaps listed. Use to plan and run multi-round agent reading of a library (LAPACK/ScaLAPACK/ELPA/PETSc/SUNDIALS-style), to write agent briefs, to check and merge what agents return, and to decide whether an audit is complete."
---

# Full coverage: read a whole library, and prove it

An audit that says "we read the library" needs a denominator, a log of what was displayed, and a checker.  This skill
gives the standard, the agent briefs and five scripts.  It was distilled from agent scans of a series of HPC
libraries; each rule below exists because skipping it once produced a wrong number (see "Why" at the end).

The skill directory is `<skill-dir>`; scripts are in `<skill-dir>/scripts/` (Python standard library, text only, no
library tree needed).  They print `PASS`/`FAIL`/`READY`/`UNAVAILABLE` and exit 0/1/2 (usage)/3 (input missing).

## The standard

A library is **complete** when `completeness.py` passes all seven criteria ([standard.md](references/standard.md)):
every listed source file is *verified* read (its `READ_DEPTH` row says `full`, or `diff` against a full file), every
listed public function is touched, the backfill log is consistent, the coverage document has a not-covered section,
every reproduced (❌) row cites an existing output file, every "bit-identical" claim cites a file that shows hex/bits,
and nothing private is in the records.  Report the strict number (verified) next to the loose one (named in records).

## 1. Baseline, once per library

1. Pin the version the audit uses (tag, tarball hash or commit) and decide the scope (directories in, directories out,
   one line of reason each).  Keep the source tree read-only outside the published repository.
2. Extract the denominators into `<lib>/coverage/` (paths relative to the library root):
   `source_files.txt` (`path<TAB>lines`), `public_functions.txt` (`name<TAB>header-or-module`; for C++ classes use
   `Class::method` or a documented coarser unit), optionally `defs.txt` (`name<TAB>defining file`).
3. Write `<lib>/coverage.json` ([config.md](references/config.md)) and run
   `python3 <skill-dir>/scripts/cov_stats.py <lib>/coverage.json -v`.  Write the numbers, the untouched functions by
   kind and the unread files by module into the coverage document, with an estimate of the rounds left.

## 2. Backfill what the records already prove

Records cite `file:line`, class names or option strings rather than file and function names, so the first numbers
are too low.  Convert only what an existing record proves into `coverage/backfill.tsv`
(`kind<TAB>name<TAB>how<TAB>evidence`, how = `cited-line` | `patch` | `probe-call` | `inventory-text`).  A file a
probe merely links is not read; an unsure entry stays out.  Rerun `cov_stats.py` and keep `--no-backfill` output for
the before/after.  Backfill never makes a file *verified*: only a reading log does.

## 3. Reading rounds

1. `python3 <skill-dir>/scripts/batches.py <lib>/coverage.json --out <round-dir> --budget 4000 --ids E:110:10`
   splits the unverified files into batches by module and gives each batch an ID block.  4000 lines is a starting
   point: set it from the reading log of the first round.  Claims of 20,000+ lines per batch have not survived the
   reading-log check.
2. Brief **one** agent per round from [round-brief.md](references/round-brief.md): the batches in order, the ID blocks,
   the deadline, where the source and the machine for probes are, and the fragment formats
   ([fragments.md](references/fragments.md)).  The agent writes fragments after each batch, so an interruption loses
   one batch, and it does not touch the inventory, the lists or git.
3. A candidate defect becomes ❌ only when a probe output reproduces it; otherwise ⚠️ with "not checked" or "cause not
   traced".  Say "bit-identical" only where the output shows bits, hex or a hash.

## 4. Check and merge each round

1. `python3 <skill-dir>/scripts/fragments.py check <lib>/coverage.json <fragment-dir> --ids E110-E119,E120-E129`
   must PASS: coverage lines match the lists, every read file has a `READ_DEPTH` row, `read` backfill only for full
   files, names exactly as listed, new IDs inside the blocks, ❌ rows cite existing outputs, no NUL bytes, no private
   strings.
2. Check the reading log against the agent's command log: a `full` row needs commands that displayed every line
   (`sed -n 1,400p` … to the end, not `grep`, not `head`).  Downgrade to `partial` what the commands do not cover.
3. Re-read every cited source line of a new ❌/⚠️ row yourself and open its output file.  Agent reports are leads.
4. Move aside probe sources that never ran (their calls would count as executed), then
   `fragments.py merge ... --label "<round>"`: backfill and READ_DEPTH rows are appended; paste
   `merged_inventory_rows.md` and `merged_coverage.md` into the inventory and the coverage document.
5. Rerun `cov_stats.py`, update the numbers and the not-covered section, run
   `python3 <skill-dir>/scripts/privacy.py --patterns <private-list> <changed files>` and commit.

## 5. Close

`python3 <skill-dir>/scripts/completeness.py <lib>/coverage.json` passes, the Lean directory passes kernel-audit's
`lean_check.py`, and the report gives verified and named counts separately.  If the user accepts less than complete
(for example GPU back ends without hardware), the not-covered section says so and the report does not claim the
standard.

## Why these rules

- An agent reported 123 files read; its command log showed 1 file displayed in full, 38 never opened.  Hence
  `READ_DEPTH` with the displayed ranges, checked against commands, and the verified count as the only "read" number.
- Name matching counts a file as read when a record merely mentions it: on one library it said 323 of 389 files
  while 11 were verified.  `cov_stats.py` prints both.
- Six agents in parallel exhausted a shared usage quota mid-round and left half-written probes.  One agent, fragments
  per batch, stop at a batch boundary.
- Unrun probe sources made functions "executed"; crash logs with NUL bytes broke text tools; two agents picked the
  same IDs.  Hence the move-aside rule, the NUL check and the ID blocks.
- Decimal output printed to three digits was reported as bit-identical.  Hence the hex rule and the `bits` criterion.
