# `coverage.json`

One JSON file per library (or per sub-library when one directory holds several).  `root` and `lists` are relative
to the directory of the config file; every other path and glob is relative to `root` (`**` matches any depth).

```json
{
  "label": "toylib",
  "root": "..",
  "lists": "coverage",
  "docs": ["toylib/**/*.md", "experiments/toylib/**/*"],
  "code": ["experiments/toylib/**/*.c", "experiments/toylib/**/*.sh"],
  "lean": ["lean/Toylib/**/*.lean"],
  "exclude": ["experiments/toylib/unrun/**"],
  "inventory": "toylib/INVENTORY.md",
  "coverage_doc": "toylib/COVERAGE.md",
  "evidence_dirs": ["experiments/toylib"],
  "module_depth": 2,
  "id_regex": "T\\d{3}",
  "findings_columns": 5
}
```

| Key | Default | Meaning |
|---|---|---|
| `label` | config directory name | printed in front of every number |
| `root` | `.` | repository root for all other paths |
| `lists` | `coverage` | directory with `public_functions.txt`, `source_files.txt`, `defs.txt`, `backfill.tsv`, `*READ_DEPTH*.tsv`; never counted as a record |
| `docs` | `[]` | record files searched for names (inventory, notes, probe outputs) |
| `code` | `[]` | probe programs and scripts; a name here counts as executed.  Files with the basename of a library source (patched copies) are skipped |
| `lean` | `[]` | Lean files; a finding named here counts as Lean-covered |
| `exclude` | `[]` | globs removed from docs/code/lean (probes that never ran, build trees) |
| `inventory` | — | defect inventory (markdown table); needed by `completeness.py` and the ID check of `fragments.py` |
| `coverage_doc` | — | coverage document; excluded from records, needs a not-covered heading |
| `evidence_dirs` | `[]` | where short evidence names (`results_r4.txt`, `k2stage/x.txt`) are looked up |
| `module_depth` | 2 | path components that form a module in the tables and in batching |
| `case_insensitive` | false | fold case when matching names (Fortran) |
| `precision_family` | false | treat `sgetrf`/`dgetrf`/`cgetrf`/`zgetrf` (and `p?` variants) as one family; `?getrf` and `[sd]getrf` in records match |
| `aliases` | `[]` | `[regex, replacement]` rules; each rule is applied to the name and to every alias found so far, and a record naming any alias touches the function (e.g. `["_(double|float)$", ""]` maps typed variants to the generic name) |
| `finding_mark` | `❌` | mark of a reproduced defect in record lines |
| `find_list`, `lean_find_list` | — | explicit function lists where the records carry no marks |
| `read_copies` | — | directory of archived source copies; a listed file with the same basename counts as named |
| `id_regex` | `[A-Z]{0,4}\d{1,4}` | finding IDs |
| `findings_columns` | 5 | columns of a findings fragment row |
| `evidence_join` | `证据：` | text placed before the evidence when `fragments.py merge` joins it into the description cell |
| `not_covered_heading` | `尚未覆盖\|[Nn]ot covered` | regex for the heading of the not-covered section |
| `privacy_patterns` | `[]` | extra regexes for the privacy scan.  Do not put real names in a published config; use `privacy.py --patterns <file outside the repo>` |

The repository's own records decide the numbers, so keep `docs` and `code` narrow: a global glob makes every library
look touched by every other library's notes.
