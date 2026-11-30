#!/usr/bin/env python3
"""Mutation testing for Lean defect models: does each theorem actually depend on the transcribed code?

  python3 mutate.py <lake-project-dir> <Model/Name.mutations> [...]

A .mutations file sits next to its model (Model/Name.lean) and holds blocks

    ## <label>
    - <old line(s), must occur exactly once in the model>
    + <new line(s)>

Each block is applied to a copy of the model, which is compiled with `lake env lean`.  Verdicts:
  DETECTED  some theorem, example or #guard fails; the failing declarations are listed
  MISSED    the mutated model still compiles: no property notices the change
  INVALID   the old text is not found exactly once, or the error lies in a def/structure/instance
            (the mutation broke the transcription itself rather than a property)
A final UNCOVERED line lists public theorems that no mutation breaks (usually corollaries of another theorem:
acceptable, but say so in the report).  The original model must compile cleanly first.
Exit codes: 0 all DETECTED, 1 any MISSED / INVALID or the original fails, 2 usage, 3 UNAVAILABLE.
"""
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from _common import FAIL, PASS, USAGE, decl_at, declarations, diagnostics, require_lake, run

PROPERTY_KINDS = {"theorem", "lemma", "example", "#guard"}


def parse(path):
    blocks, cur = [], None
    for raw in Path(path).read_text().splitlines():
        if raw.startswith("## "):
            cur = {"label": raw[3:].strip(), "old": [], "new": []}
            blocks.append(cur)
        elif cur is not None and raw.startswith("- "):
            cur["old"].append(raw[2:])
        elif cur is not None and raw.startswith("+ "):
            cur["new"].append(raw[2:])
        elif cur is not None and raw in ("-", "+"):
            cur["old" if raw == "-" else "new"].append("")
    return blocks


def compile_text(lake, proj, name, text):
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / name
        f.write_text(text)
        code, out = run([lake, "env", "lean", str(f)], cwd=proj, timeout=600)
    diags = [d for d in diagnostics(out) if d["kind"] == "error" or "sorry" in d["msg"]]
    return code, out, diags


def main():
    if len(sys.argv) < 3:
        print(__doc__); sys.exit(USAGE)
    proj = Path(sys.argv[1]).resolve()
    lake = require_lake()
    bad = 0
    for mf in sys.argv[2:]:
        mf = Path(mf).resolve()
        model = mf.with_suffix(".lean")
        if not model.exists():
            print(f"FAIL no model {model}"); bad += 1; continue
        text = model.read_text()
        decls = declarations(text)
        code, out, diags = compile_text(lake, proj, model.name, text)
        if code != 0 or diags:
            print(out[-3000:]); print(f"FAIL original model {model.name} does not compile cleanly"); bad += 1; continue
        public = {d[2] for d in decls if d[1] in ("theorem", "lemma") and not d[3]}
        broken_any = set()
        print(f"== {mf.name}")
        for b in parse(mf):
            old, new = "\n".join(b["old"]), "\n".join(b["new"])
            n = text.count(old) if old else 0
            if n != 1:
                print(f"INVALID  {b['label']}: old text occurs {n} times"); bad += 1; continue
            # keep line numbers comparable: report failures by the declaration enclosing the error line
            mtext = text.replace(old, new, 1)
            mdecls = declarations(mtext)
            code, out, diags = compile_text(lake, proj, model.name, mtext)
            hit = []
            for d in diags:
                dd = decl_at(mdecls, int(d["line"]))
                hit.append(dd if dd else (0, "?", "?", False))
            if not hit:
                print(f"MISSED   {b['label']}"); bad += 1; continue
            if any(h[1] not in PROPERTY_KINDS for h in hit):
                where = sorted({f"{h[1]} {h[2]}" for h in hit if h[1] not in PROPERTY_KINDS})
                print(f"INVALID  {b['label']}: error inside {', '.join(where)} (the mutation breaks the transcription)")
                bad += 1; continue
            names = sorted({h[2] if h[1] != "#guard" else f"#guard@{h[0]}" for h in hit})
            broken_any |= {h[2] for h in hit}
            print(f"DETECTED {b['label']}: {', '.join(names)}")
        unc = sorted(public - broken_any)
        if unc:
            print(f"UNCOVERED {', '.join(unc)}  (no mutation breaks these proofs; fine for corollaries, report it)")
    print("PASS all mutations detected" if bad == 0 else f"FAIL {bad} mutations missed or invalid")
    sys.exit(PASS if bad == 0 else FAIL)


if __name__ == "__main__":
    main()
