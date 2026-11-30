#!/usr/bin/env python3
"""Keep a FINDINGS.csv defect register: one row per independent defect.

  python3 findings.py init     <FINDINGS.csv> [--prefix M]
  python3 findings.py validate <FINDINGS.csv>
  python3 findings.py next     <FINDINGS.csv>
  python3 findings.py add      <FINDINGS.csv> --routines ... --source-file ... --subsystem ... --defect-class ...
                               --trigger ... --impact ... --evidence ... [--lean-theorems ...] [--where-recorded ...]
                               [--id M123]
  python3 findings.py stats    <FINDINGS.csv>
  python3 findings.py find     <FINDINGS.csv> <word> [...]     search routines and source_file before writing a probe

Columns and the controlled vocabularies are in references/findings-schema.md.  `subsystem` is free text (each
library has its own); defect_class, trigger, impact and evidence must use the vocabulary.  The file keeps its
existing line terminator (CRLF or LF).  Writes go through the csv module because fields contain commas.
"""
import argparse
import collections
import csv
import io
import re
import sys
from pathlib import Path

COLUMNS = ["id", "routines", "source_file", "subsystem", "defect_class", "trigger", "impact", "evidence",
           "lean_theorems", "where_recorded"]
VOCAB = {
    "defect_class": ["silent-wrong-result", "missing-check", "memory-safety", "status-lost-or-overwritten",
                     "numerical-method", "wrong-status-value", "build-or-API", "workspace-sizing",
                     "wrong-argument-number", "launch-config", "concurrency-race", "integer-overflow",
                     "performance-only"],
    "trigger": ["normal-input", "singular-or-indefinite", "caller-misuse-or-stale-state", "edge-size",
                "non-finite-input", "large-size", "extreme-scaling", "allocation-failure",
                "build-option-or-backend", "multi-gpu"],
    "impact": ["silent-wrong-result", "crash-or-memory-corruption", "misleading-status", "rejected-valid-call",
               "cosmetic-message", "performance"],
    "evidence": ["gpu-confirmed", "cpu-confirmed", "cpu-and-gpu-confirmed", "gpu-emulated", "reading-only",
                 "not-reproduced", "withdrawn"],
}
# coarse groups used in summaries (status plumbing vs. wrong numbers vs. resources ...)
GROUPS = {
    "status handling": ["missing-check", "status-lost-or-overwritten", "wrong-status-value", "wrong-argument-number"],
    "wrong numerical result": ["silent-wrong-result", "numerical-method"],
    "memory and sizes": ["memory-safety", "workspace-sizing", "launch-config", "integer-overflow"],
    "concurrency": ["concurrency-race"],
    "build / API / docs / performance": ["build-or-API", "performance-only"],
}


def read(path):
    raw = Path(path).read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    rows = list(csv.DictReader(io.StringIO(raw)))
    return rows, eol


def write(path, rows, eol):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator=eol)
        w.writeheader()
        w.writerows(rows)


def check(rows):
    errs, seen = [], set()
    for i, r in enumerate(rows, 2):
        missing = [c for c in COLUMNS if c not in r]
        if missing:
            errs.append(f"line {i}: missing columns {missing}"); continue
        if not re.fullmatch(r"[A-Za-z]+\d+", r["id"]):
            errs.append(f"line {i}: bad id {r['id']!r}")
        if r["id"] in seen:
            errs.append(f"line {i}: duplicate id {r['id']}")
        seen.add(r["id"])
        for c, v in VOCAB.items():
            if r[c] not in v:
                errs.append(f"line {i} {r['id']}: {c} = {r[c]!r} not in the vocabulary")
        for c in ("routines", "source_file", "subsystem", "where_recorded"):
            if not r[c].strip():
                errs.append(f"line {i} {r['id']}: empty {c}")
    return errs


def next_id(rows, prefix="M"):
    nums = [int(re.sub(r"\D", "", r["id"])) for r in rows if re.sub(r"\D", "", r["id"])]
    pre = re.match(r"[A-Za-z]+", rows[-1]["id"]).group(0) if rows else prefix
    width = len(re.sub(r"\D", "", rows[-1]["id"])) if rows else 3
    return f"{pre}{(max(nums) + 1 if nums else 1):0{width}d}"


def stats(rows):
    real = [r for r in rows if r["evidence"] not in ("not-reproduced", "withdrawn")]
    print(f"rows={len(rows)} counted={len(real)} (not-reproduced and withdrawn excluded)")
    for key in ("subsystem", "defect_class", "trigger", "impact", "evidence"):
        c = collections.Counter(r[key] for r in real)
        print(f"\n## {key}")
        for k, v in c.most_common():
            print(f"  {k:40s} {v:4d} {100.0 * v / max(len(real), 1):5.1f}%")
    print("\n## groups")
    for g, cls in GROUPS.items():
        v = sum(r["defect_class"] in cls for r in real)
        print(f"  {g:40s} {v:4d} {100.0 * v / max(len(real), 1):5.1f}%")
    lean = sum(r["lean_theorems"].strip() not in ("", "-", "—") for r in real)
    print(f"\nwith Lean theorems: {lean}/{len(real)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["init", "validate", "next", "add", "stats", "find"])
    ap.add_argument("csv")
    ap.add_argument("words", nargs="*")
    ap.add_argument("--prefix", default="M")
    ap.add_argument("--id")
    for c in COLUMNS[1:]:
        ap.add_argument("--" + c.replace("_", "-"), dest=c, default="")
    a = ap.parse_args()
    p = Path(a.csv)
    if a.cmd == "init":
        if p.exists():
            print(f"FAIL {p} exists"); sys.exit(1)
        write(p, [], "\n"); print(f"READY {p}"); return
    rows, eol = read(p)
    if a.cmd == "validate":
        errs = check(rows)
        for e in errs:
            print("ERROR", e)
        print(f"PASS {len(rows)} rows" if not errs else f"FAIL {len(errs)} problems"); sys.exit(1 if errs else 0)
    if a.cmd == "next":
        print(next_id(rows, a.prefix)); return
    if a.cmd == "stats":
        stats(rows); return
    if a.cmd == "find":
        for r in rows:
            hay = (r["routines"] + " " + r["source_file"]).lower()
            if any(w.lower() in hay for w in a.words):
                print(f"{r['id']} [{r['evidence']}] {r['routines'][:160]} | {r['source_file'][:80]}")
        return
    new = {c: getattr(a, c) for c in COLUMNS[1:]}
    new["id"] = a.id or next_id(rows, a.prefix)
    errs = check(rows + [new])
    if errs:
        for e in errs:
            print("ERROR", e)
        print("FAIL row not added"); sys.exit(1)
    write(p, rows + [new], eol)
    print(f"ADDED {new['id']}")


if __name__ == "__main__":
    main()
