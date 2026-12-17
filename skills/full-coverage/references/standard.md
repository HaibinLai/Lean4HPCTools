# The full-coverage standard

Three deliverables per library, each checkable from text in the repository.

1. **Every in-scope source file read.**  Denominator: `coverage/source_files.txt`.  A file is *verified* read when
   the reading log (`coverage/*READ_DEPTH*.tsv`, later rows win) says
   - `full`: every line of the file was displayed (for example `sed -n 1,400p`, `sed -n 401,800p`, … to the last line;
     column 3 lists the ranges or commands), or
   - `diff`: the file is a generated variant (precision s/d/c/z, MPI p-variant, deprecated copy) of a file that is
     itself `full`, every hunk of the diff was looked at, and column 3 names the base file and says what differs
     (types only, or a real difference such as another tolerance or a missing check).
   `partial` (grep hits, head, filtered output, some ranges) and `none` do not count.
2. **A public-function table**: for every name in `coverage/public_functions.txt`, whether it is touched (named in a
   record), executed (called by a probe that ran), in a reproduced finding, and covered by a Lean model.  The standard
   asks for every function touched; executed, finding and Lean are reported, not required.
3. **A not-covered section** in the coverage document: what is still unread or untouched and why (no hardware, out
   of scope, generated code), with line counts.

## Evidence rules

- ❌ (reproduced) needs an output file from a probe run, cited in the row.  A reading-only defect is ⚠️ with
  "not checked" / "cause not traced" and the probe that would confirm it.  ✅ means read and no problem seen; 📄
  means the behaviour matches the documentation.
- "Bit-identical" (逐位相同) only when the cited output shows bits, hex (`%a`, `0x…`), a hash, or decimals printed
  to 17 significant digits (`%.17g`, `%.16e`).  A long decimal integer is not hex.  Otherwise say "same to N printed
  digits".
- A backfill row (`coverage/backfill.tsv`) records what a record proves by name:
  | how | evidence | effect |
  |---|---|---|
  | `cited-line` | a row cites `file:line` | file named, the function containing the line touched |
  | `patch` | a patch in the records changes the file/function | named, touched |
  | `probe-call` | a probe that ran calls the function (or selects exactly one implementation by option string) | touched and executed; the file is *not* thereby read |
  | `inventory-text` | a row discusses the class/algorithm's logic by name | named, main entry points touched |
  | `read` | a reading round displayed the file (file rows only) | claimed read; verified only with a `full`/`diff` READ_DEPTH row |
  Never add a row because a function is linked into a probe binary or "was probably read".

## Three file numbers

`cov_stats.py` prints, per module and in total:
- **named**: a record names the file or its stem, the file defines a touched function, or a backfill row names it.
  This was the old "lower bound"; it overcounts reading.
- **claimed**: a backfill `file` row exists.
- **verified**: the reading log says `full` or `diff`.  Only this number may be called "read" in a paper or README.

## The seven criteria of `completeness.py`

| Criterion | Passes when |
|---|---|
| files | every listed file is verified read |
| functions | touched ≥ `--min-touched` percent (default 100) |
| backfill | every row well formed, names exactly as listed, no file claimed read while READ_DEPTH says partial/none |
| gaps | the coverage document has a heading matching `not_covered_heading` |
| evidence | every inventory line with the ❌ mark cites an existing file or non-empty `dir/` (a summary row that only points at other rows inherits their evidence) |
| bits | every bit-identical claim in the inventory or coverage document cites a file that shows hex/bits/hash |
| privacy | no built-in or configured private pattern in the lists, inventory, coverage document or records |

The checker cannot tell whether a `full` row is true.  That is the coordinator's job (SKILL.md section 4, step 2):
compare the rows with the commands the agent ran.
