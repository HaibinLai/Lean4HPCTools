"""Shared helpers for the Lean4HPCTools scripts.

Exit codes used by every tool:
  0  PASS / READY          the check ran and succeeded
  1  FAIL                  the check ran and found a problem
  2  usage error           wrong arguments
  3  UNAVAILABLE           a required tool (lake, lean, nvcc, ssh ...) is missing; nothing was checked
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PASS, FAIL, USAGE, UNAVAILABLE = 0, 1, 2, 3
ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}


def die(code, msg):
    print(msg)
    sys.exit(code)


def find_lake():
    """lake from $LAKE, PATH, or ~/.elan/bin; None when missing."""
    cand = [os.environ.get("LAKE"), shutil.which("lake"), str(Path.home() / ".elan" / "bin" / "lake")]
    for c in cand:
        if c and Path(c).exists():
            return c
    return None


def require_lake():
    lake = find_lake()
    if lake is None:
        die(UNAVAILABLE, "UNAVAILABLE lake: install elan (https://github.com/leanprover/elan) or set LAKE=/path/to/lake")
    return lake


def run(cmd, cwd=None, timeout=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def project_modules(project):
    """Module names of every .lean file in the project, except the lakefile and .lake/."""
    project = Path(project)
    mods = []
    for f in sorted(project.rglob("*.lean")):
        rel = f.relative_to(project)
        if rel.parts[0] in (".lake", "lake-packages") or rel.name == "lakefile.lean":
            continue
        mods.append((".".join(rel.with_suffix("").parts), rel))
    return mods


ERR = re.compile(r"^(?P<file>[^\n:]+\.lean):(?P<line>\d+):(?P<col>\d+): (?P<kind>error|warning): (?P<msg>.*)$", re.M)


def diagnostics(output):
    return [m.groupdict() for m in ERR.finditer(output)]


DECL = re.compile(r"^\s*(?:@\[[^\]]*\]\s*)?(?P<private>private\s+|protected\s+)?(?:noncomputable\s+)?"
                  r"(?P<kind>theorem|lemma|def|abbrev|instance|structure|inductive|example|#guard|#eval)\b\s*(?P<name>[^\s:(\[{]*)")


def declarations(text):
    """(start line, kind, name, private) for each top-level declaration or command, in order (1-based lines)."""
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        m = DECL.match(line)
        if m:
            out.append((i, m.group("kind"), m.group("name") or m.group("kind"), bool(m.group("private"))))
    return out


def decl_at(decls, line):
    cur = None
    for d in decls:
        if d[0] <= line:
            cur = d
        else:
            break
    return cur
