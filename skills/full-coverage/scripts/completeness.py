#!/usr/bin/env python3
"""Is a library audit complete?  Checks the full-coverage standard and prints one PASS/FAIL line per criterion.

  python3 completeness.py <config.json> [--min-touched PCT] [--allow TEXT ...] [--show N]

  files      every file in source_files.txt is verified read (READ_DEPTH full, or diff against a full file)
  functions  at least --min-touched percent (default 100) of public_functions.txt is touched
  backfill   every backfill row is well formed and names listed functions/files; no file is claimed read while
             READ_DEPTH says partial or none
  gaps       the coverage document exists and has a section on what is not covered (not_covered_heading)
  evidence   every inventory line with the reproduced mark (default ❌) cites an existing evidence file
  bits       every bit-identical claim in the inventory or coverage document cites a file that shows hex/bits/hash
  privacy    no privacy pattern in the lists, inventory, coverage document or record files (--allow TEXT skips
             lines containing TEXT, for known harmless hits)
Exit 0 when every criterion passes, 1 otherwise, 3 when the config or lists are missing.
Lean proofs are checked separately: kernel-audit's lean_check.py on the project's Lean directory.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _cov as C  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config")
    ap.add_argument("--min-touched", type=float, default=100.0)
    ap.add_argument("--allow", action="append", default=[])
    ap.add_argument("--show", type=int, default=10)
    a = ap.parse_args()
    cfg = C.load_config(a.config)
    r = C.compute(cfg)
    res = []

    def report(name, ok, msg, items=()):
        res.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {name:9s} {msg}")
        for x in list(items)[:a.show]:
            print(f"       {x}")
        if len(items) > a.show:
            print(f"       ... {len(items) - a.show} more")

    src = r["src"]
    miss = sorted(((n, p) for p, n in src if p not in r["verified"]), reverse=True)
    report("files", not miss, f"{len(src) - len(miss)}/{len(src)} files verified read, "
           f"{sum(n for n, _ in miss)} lines not verified"
           + (f" ({len(r['read'] - r['verified'])} more are only named in records)" if miss else ""),
           [f"{n:6d} {p}  [{r['depth'].get(p, ('no READ_DEPTH row',))[0]}]" for n, p in miss])

    P, T = r["P"], r["T"]
    pct = 100.0 * len(T) / len(P) if P else 100.0
    report("functions", pct >= a.min_touched, f"{len(T)}/{len(P)} public functions touched ({pct:.1f}%, "
           f"need {a.min_touched:g}%); executed {len(r['E'])}, in a finding {len(r['F'])}, lean {len(r['L'])}",
           sorted(set(P) - T))

    bad = list(r["problems"]) + [f"{p}: claimed read, READ_DEPTH says {r['depth'][p][0]}"
                                 for p in sorted(r["claimed"] & r["depthpartial"])]
    report("backfill", not bad, f"{len(C.load_backfill(cfg))} rows, {len(bad)} problems", bad)

    doc = cfg.get("coverage_doc")
    docp = C.at_root(cfg, doc) if doc else None
    heading = re.compile(r"^#+\s.*(" + cfg.get("not_covered_heading", C.NOT_COVERED) + ")", re.M)
    if not docp or not os.path.isfile(docp):
        report("gaps", False, f"coverage document {doc or '(coverage_doc not set)'} missing")
    else:
        report("gaps", bool(heading.search(C.rd(docp))), f"{doc} " + ("has" if heading.search(C.rd(docp)) else "lacks")
               + " a not-covered section")

    inv = cfg.get("inventory")
    invp = C.at_root(cfg, inv) if inv else None
    mark = cfg.get("finding_mark", "❌")
    noev, bitlines = [], []
    if not invp or not os.path.isfile(invp):
        report("evidence", False, f"inventory {inv or '(inventory not set)'} missing")
    else:
        first = re.compile(r"^\|\s*([^|]+?)\s*\|")
        id_rx = re.compile(cfg.get("id_regex", r"[A-Z]{0,4}\d{1,4}"))
        rows = []
        for i, line in enumerate(C.rd(invp).split("\n"), 1):
            if line.startswith("|") and re.search(mark, line):
                m = first.match(line)
                if m and m.group(1).startswith(C.MARKS):   # legend or tally row ("| ❌ 已复现 | 21 行 |")
                    continue
                rows.append((i, m.group(1) if m else "", line, bool(C.cited_paths(cfg, line, invp))))
        has_ev = {rid for _, rid, _, ok in rows if ok}
        for i, rid, line, ok in rows:
            # a summary row that only points at other rows ("❌ E006、E009") inherits their evidence
            refs = {t for t in re.findall(r"\b[A-Za-z]+\d+\b", line) if t != rid and id_rx.fullmatch(t)}
            if not ok and not (refs & has_ev):
                noev.append(f"{inv}:{i} {rid}")
        report("evidence", not noev, f"{len(rows)} {mark} rows, {len(noev)} without an existing evidence file", noev)
    for p in [x for x in (invp, docp) if x and os.path.isfile(x)]:
        for i, line in enumerate(C.rd(p).split("\n"), 1):
            if C.BIT_CLAIM.search(line) and C.bit_claim_problem(cfg, line, p):
                bitlines.append(f"{C.rel(cfg, p)}:{i}")
    report("bits", not bitlines, f"{len(bitlines)} bit-identical claims without hex/bits/hash in a cited file", bitlines)

    scan = [x for x in (invp, docp) if x and os.path.isfile(x)]
    scan += [os.path.join(cfg["_lists"], f) for f in sorted(os.listdir(cfg["_lists"]))]
    scan += C.files(cfg, cfg.get("docs", []) + cfg.get("code", []))
    hits = C.privacy_hits(C.privacy_patterns(cfg), sorted(set(scan)), a.allow)
    report("privacy", not hits, f"{len(set(scan))} files scanned, {len(hits)} hits",
           [h.replace(cfg["_root"] + os.sep, "") for h in hits])

    ok = all(res)
    print(f"{'PASS' if ok else 'FAIL'} {cfg['label']}: {sum(res)}/{len(res)} criteria of the full-coverage standard")
    return C.PASS if ok else C.FAIL


if __name__ == "__main__":
    sys.exit(main())
