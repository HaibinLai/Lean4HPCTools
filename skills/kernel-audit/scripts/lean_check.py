#!/usr/bin/env python3
"""Build a Lake project of kernel models and audit it.

  python3 lean_check.py <lake-project-dir> [--log axioms.txt] [--allow-native] [--modules A.B,C.D]

Checks, in order:
  1. `lake build` succeeds;
  2. no declaration uses `sorry`;
  3. no `axiom` is declared in the project's modules;
  4. every theorem (including private helpers) depends only on propext, Classical.choice and Quot.sound.
     `native_decide` (Lean.ofReduceBool, or the auxiliary axiom newer Lean versions add) fails unless --allow-native.
Prints one AXIOMS line per offending theorem, a per-module count and `PASS <n> theorems in <m> modules`.
--log writes `<module> <theorem>: [axioms]` for every theorem, sorted, so a diff shows exactly what changed.
Exit codes: 0 PASS, 1 FAIL, 2 usage, 3 UNAVAILABLE (no lake).
"""
import argparse
import collections
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from _common import ALLOWED_AXIOMS, FAIL, PASS, USAGE, diagnostics, project_modules, require_lake, run

AUDIT = r'''import Lean
{imports}
open Lean Elab Command
#eval show CommandElabM Unit from do
  let env ← getEnv
  let mods : Array Name := #[{mods}]
  for (n, ci) in env.constants.map₁.toList do
    if let some idx := env.getModuleIdxFor? n then
      let m := env.header.moduleNames[idx.toNat]!
      if mods.contains m then
        let user := (privateToUserName? n).getD n
        let priv := if isPrivateName n then "private" else "public"
        -- declarations written in the source have ranges; Lean-generated lemmas (eq_1, mk.inj, _proof_ ...) do not
        if let some r ← findDeclarationRanges? n then
          match ci with
          | .thmInfo _ =>
            let ax ← collectAxioms n
            IO.println s!"AXIOMS\t{{m}}\t{{user}}\t{{priv}}\t{{r.range.pos.line}}\t{{",".intercalate (ax.toList.map toString)}}"
          | .axiomInfo _ => IO.println s!"AXIOMDECL\t{{m}}\t{{user}}"
          | _ => pure ()
'''


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--log")
    ap.add_argument("--allow-native", action="store_true")
    ap.add_argument("--modules", help="comma-separated module names to audit (default: all project modules)")
    a = ap.parse_args()
    proj = Path(a.project).resolve()
    if not (proj / "lakefile.lean").exists() and not (proj / "lakefile.toml").exists():
        print(f"usage: {proj} has no lakefile"); sys.exit(USAGE)
    lake = require_lake()

    code, out = run([lake, "build"], cwd=proj)
    diags = diagnostics(out)
    errors = [d for d in diags if d["kind"] == "error"]
    sorries = [d for d in diags if "declaration uses 'sorry'" in d["msg"] or "declaration uses `sorry`" in d["msg"]]
    if code != 0 or errors:
        print(out[-6000:])
        print(f"FAIL lake build ({len(errors)} errors)"); sys.exit(FAIL)
    for d in sorries:
        print(f"SORRY {d['file']}:{d['line']}")

    mods = [m for m, _ in project_modules(proj)]
    if a.modules:
        mods = [m for m in mods if m in a.modules.split(",")]
    if not mods:
        print("FAIL no modules found"); sys.exit(FAIL)
    src = AUDIT.format(imports="\n".join(f"import {m}" for m in mods), mods=", ".join(f"`{m}" for m in mods))
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "Audit.lean"
        f.write_text(src)
        code, out = run([lake, "env", "lean", str(f)], cwd=proj)
    if code != 0:
        print(out[-4000:]); print("FAIL axiom audit did not run"); sys.exit(FAIL)

    rows, axdecls = [], []
    for line in out.splitlines():
        p = line.split("\t")
        if p[0] == "AXIOMS" and len(p) == 6:
            rows.append((p[1], p[2], p[3], [x for x in p[5].split(",") if x]))
        elif p[0] == "AXIOMDECL":
            axdecls.append((p[1], p[2]))
    # native_decide: Lean.ofReduceBool (older Lean) or an auxiliary `<thm>._native.native_decide.ax_*` axiom (4.2x+)
    native = lambda x: x == "Lean.ofReduceBool" or "._native.native_decide." in x
    allowed = set(ALLOWED_AXIOMS)
    bad = [(m, n, ax) for m, n, _, ax in rows
           if [x for x in ax if x not in allowed and not (a.allow_native and native(x))]]
    axdecls = [(m, n) for m, n in axdecls if not native(n)]
    for m, n in axdecls:
        print(f"AXIOM-DECLARED {m} {n}")
    for m, n, ax in sorted(bad):
        tag = "NATIVE_DECIDE" if all(native(x) or x in allowed for x in ax) else "AXIOMS"
        print(f"{tag} {m} {n}: {ax}")
    per = collections.Counter(m for m, *_ in rows)
    for m in mods:
        print(f"  {m:40s} {per.get(m, 0):4d} theorems")
    if a.log:
        Path(a.log).write_text("".join(f"{m} {n}: [{', '.join(ax)}]\n" for m, n, _, ax in sorted(rows)))
        print(f"wrote {a.log} ({len(rows)} lines)")
    if sorries or bad or axdecls:
        print(f"FAIL {len(sorries)} sorry, {len(bad)} theorems with extra axioms, {len(axdecls)} declared axioms")
        sys.exit(FAIL)
    extra = " + native_decide" if a.allow_native else ""
    print(f"PASS {len(rows)} theorems in {len(mods)} modules; axioms within {{{', '.join(sorted(allowed))}}}{extra}")
    sys.exit(PASS)


if __name__ == "__main__":
    main()
