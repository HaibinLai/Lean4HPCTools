# Working on this repository

- Skills live in `skills/<name>/SKILL.md`; long material goes to `references/`, runnable helpers to `scripts/`,
  templates to `examples/`.  A SKILL.md says what to do and links the rest; keep it short.
- Scripts: Python standard library or bash only.  Print `PASS` / `FAIL` / `READY` / `UNAVAILABLE` lines and exit
  0 / 1 / 2 (usage) / 3 (tool missing).  Never treat exit 3 as a pass.
- Lean examples: core Lean only, pinned in `examples/lean-template/lean-toolchain`; no `sorry`, `axiom` or
  `native_decide`.  Every model has a `.mutations` file whose mutations are all DETECTED.
- Before committing run `bash tests/run_tests.sh` (needs `lake` on PATH or `LAKE=`); it must print `PASS all self-tests`.
- This repository is public: no host names, user paths, credentials, or unfiled vendor bug reports.
