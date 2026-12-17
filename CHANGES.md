# Changes

## Unreleased

- `full-coverage` checked against 33 library configs of a real audit.  New config keys for C++ and multi-variant
  libraries: `qualified_names`, `min_name_len`, `precision_prefixes`, `stem_prefixes`/`stem_suffixes`,
  `findings_csv`, `skip_source_copies`, `defs_file`; `finding_mark` is a regex.  Names in Lean files count as touched.
- `completeness.py`: legend/tally rows (first cell starts with a mark) are not findings; expectations
  ("应当逐位相同", "should be bit-identical") are not bit-identical claims; the default not-covered heading also
  accepts 未覆盖 / 没碰过 / 没读 / untouched / not read.
- `bits` criterion: a bare hex string needs at least one letter a-f, so a 16+ digit decimal integer no longer counts
  as hex evidence; a decimal printed to 17 significant digits now does.
- Self-tests for the new keys and the bits rule.

## 0.2.0 (2026-12-16)

- New skill `full-coverage`: the full-coverage standard (every source file verified read through a per-file
  `READ_DEPTH` log, every public function touched, ❌ rows backed by output files, gaps listed), a brief template for
  one-agent reading rounds, and fragment formats.
- Tools in `skills/full-coverage/scripts/`: `cov_stats.py` (config-driven coverage numbers; named / claimed /
  verified file counts), `batches.py` (reading batches with ID blocks), `fragments.py` (check and merge a round's
  fragments), `completeness.py` (seven PASS/FAIL criteria), `privacy.py` (pre-publication scan).
- Example audit `skills/full-coverage/examples/toylib-audit` and self-tests for every new tool.

## 0.1.0 (2026-11-29)

- Skills `kernel-audit`, `lowprec-proof`, `setup`, distilled from the MAGMA 2.10.0 audit (FM4HPC).
- Tools: `lean_check.py` (build + per-theorem axiom audit), `mutate.py`, `findings.py`, `coverage.py`,
  `gpu_status.sh`, `run_cases.sh`, `remote_probe.sh`, Windows `build_probe.bat` / `run_list.ps1`.
- Examples: Lean models GridLimit, ComplexConj, StatusFlow, SliceExact, NanFold with mutations; CUDA probe template.
- `tests/run_tests.sh` self-test.
