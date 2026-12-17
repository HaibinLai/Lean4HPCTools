#!/usr/bin/env python3
"""Coverage numbers of one library audit, from text only (no library tree needed).

  python3 cov_stats.py <config.json> [-v] [--no-backfill]

Public functions (denominator: public_functions.txt):
  touched   named anywhere in the records (docs, code globs) or by a backfill func entry
  executed  named in a probe program or script (code globs), or a backfill func entry with how=probe-call
  finding   named in a record line that carries the reproduced-defect mark (default ❌), or in find_list
  lean      a finding that a Lean file or the finding line names
Source files (denominator: source_files.txt), three numbers that answer different questions:
  named     a record names the file (or its stem), it defines a touched function, or a backfill file entry
            says so.  Loose: a file can be named without being read.
  claimed   a backfill `file` entry exists (what an agent claimed)
  verified  READ_DEPTH says `full` (every line displayed), or `diff` against a `full` file.  The standard counts this.
--no-backfill prints the numbers from the records alone.  -v lists untouched functions and unverified files.
Exit 0 after printing (1 if backfill.tsv has malformed or unknown entries).
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _cov as C  # noqa: E402


def main(argv):
    args = [a for a in argv if not a.startswith("-")]
    if len(args) != 1 or any(a not in ("-v", "--no-backfill") for a in argv if a.startswith("-")):
        C.die(C.USAGE, __doc__)
    cfg = C.load_config(args[0])
    r = C.compute(cfg, use_backfill="--no-backfill" not in argv)
    verbose = "-v" in argv
    P, T, E, F, L, pub = r["P"], r["T"], r["E"], r["F"], r["L"], r["pub"]
    lab = cfg["label"]
    for p in r["problems"]:
        print(f"  {p}")
    print(f"[{lab}] public functions {len(P)}: touched {len(T)}, executed {len(E)}, in a finding {len(F)}, lean {len(L)}")
    by = collections.defaultdict(lambda: [0] * 5)
    for n in P:
        b = by[pub[n]]
        b[0] += 1; b[1] += n in T; b[2] += n in E; b[3] += n in F; b[4] += n in L
    print(f"  {'header/module':30s} {'total':>5s} {'touch':>5s} {'exec':>5s} {'find':>5s} {'lean':>5s}")
    for h, b in sorted(by.items(), key=lambda x: (-x[1][0], x[0])):
        print(f"  {h:30s} {b[0]:5d} {b[1]:5d} {b[2]:5d} {b[3]:5d} {b[4]:5d}")
    U = sorted(set(P) - T)
    if verbose and U:
        print("  untouched:")
        for h in sorted({pub[n] for n in U}):
            print(f"    {h}: " + " ".join(n for n in U if pub[n] == h))

    tot = collections.defaultdict(lambda: [0] * 7)
    for p, n in r["src"]:
        x = tot[C.module(cfg, p)]
        x[0] += 1; x[1] += n
        x[2] += p in r["read"]; x[3] += p in r["claimed"]; x[4] += p in r["verified"]
        x[5] += n if p in r["read"] else 0; x[6] += n if p in r["verified"] else 0
    print(f"[{lab}] source files (named / claimed / verified of total; lines named, verified)")
    A = [0] * 7
    for d, x in sorted(tot.items()):
        print(f"  {d:34s} files {x[2]:4d} {x[3]:4d} {x[4]:4d} /{x[0]:4d}   lines {x[5]:7d} {x[6]:7d} /{x[1]:7d}")
        A = [a + y for a, y in zip(A, x)]
    print(f"  {'total':34s} files {A[2]:4d} {A[3]:4d} {A[4]:4d} /{A[0]:4d}   lines {A[5]:7d} {A[6]:7d} /{A[1]:7d}")
    left = sorted(((n, p) for p, n in r["src"] if p not in r["verified"]), reverse=True)
    print(f"  not verified: {len(left)} files, {sum(n for n, _ in left)} lines"
          + ("" if verbose else " (list with -v)"))
    claimed_partial = sorted(r["claimed"] & r["depthpartial"])
    if claimed_partial:
        print(f"  claimed read but READ_DEPTH says partial/none: {len(claimed_partial)} files")
    if verbose:
        for n, p in left:
            tag = r["depth"].get(p, ("",))[0] or ("named" if p in r["read"] else "")
            print(f"    {n:6d} {p}" + (f"   [{tag}]" if tag else ""))
    return C.FAIL if r["problems"] else C.PASS


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
