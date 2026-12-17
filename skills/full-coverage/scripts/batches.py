#!/usr/bin/env python3
"""Split the files that are not yet verified read into reading batches for one agent round.

  python3 batches.py <config.json> --out DIR [--budget LINES] [--prefix B] [--ids E:110:10]

Files are grouped by module (module_depth in the config), modules are kept together where they fit, and each
batch holds at most --budget lines (default 4000; a file larger than the budget gets a batch of its own).
Writes DIR/<prefix>01.txt ... (path<TAB>lines, the format of source_files.txt) and prints one line per batch.
--ids PREFIX:START:SIZE gives every batch its own block of finding IDs (E:110:10 -> B01 E110-E119, B02 E120-E129).
Every file that READ_DEPTH does not mark full (or diff against a full file) is batched, named or not.
Prints READY when batches were written, PASS when nothing is left to read; exit 0 in both cases.
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _cov as C  # noqa: E402


def pack(groups, budget):
    """groups: list of (module, [(path, lines)]) -> list of batches [(path, lines)]."""
    batches, cur, size = [], [], 0
    for _, fl in groups:
        total = sum(n for _, n in fl)
        if cur and size + total > budget:          # start a new batch rather than split a module that fits
            if total <= budget:
                batches.append(cur); cur, size = [], 0
        for p, n in fl:
            if n > budget:
                if cur:
                    batches.append(cur); cur, size = [], 0
                batches.append([(p, n)])
                continue
            if cur and size + n > budget:
                batches.append(cur); cur, size = [], 0
            cur.append((p, n)); size += n
    if cur:
        batches.append(cur)
    return batches


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config")
    ap.add_argument("--out", required=True)
    ap.add_argument("--budget", type=int, default=4000)
    ap.add_argument("--prefix", default="B")
    ap.add_argument("--ids", default=None)
    a = ap.parse_args()
    if a.budget <= 0:
        C.die(C.USAGE, "budget must be positive")
    idp = None
    if a.ids:
        try:
            pre, start, size = a.ids.split(":"); idp = (pre, int(start), int(size))
        except ValueError:
            C.die(C.USAGE, "--ids wants PREFIX:START:SIZE, e.g. E:110:10")
    cfg = C.load_config(a.config)
    r = C.compute(cfg)
    left = [(p, n) for p, n in r["src"] if p not in r["verified"]]
    if not left:
        print(f"PASS nothing left: all {len(r['src'])} files verified read")
        return C.PASS
    groups = collections.OrderedDict()
    for p, n in sorted(left):
        groups.setdefault(C.module(cfg, p), []).append((p, n))
    batches = pack(list(groups.items()), a.budget)
    os.makedirs(a.out, exist_ok=True)
    width = max(2, len(str(len(batches))))
    for i, b in enumerate(batches, 1):
        name = f"{a.prefix}{i:0{width}d}"
        with open(os.path.join(a.out, name + ".txt"), "w", encoding="utf-8") as fh:
            fh.write("".join(f"{p}\t{n}\n" for p, n in b))
        mods = sorted({C.module(cfg, p) for p, _ in b})
        ids = ""
        if idp:
            lo = idp[1] + (i - 1) * idp[2]
            digits = max(3, len(str(lo + idp[2] - 1)))
            ids = f"  IDs {idp[0]}{lo:0{digits}d}-{idp[0]}{lo + idp[2] - 1:0{digits}d}"
        print(f"{name}: {len(b):3d} files {sum(n for _, n in b):7d} lines  {', '.join(mods[:3])}{f' +{len(mods) - 3} more' if len(mods) > 3 else ''}{ids}")
    print(f"READY {len(batches)} batches, {len(left)} files, {sum(n for _, n in left)} lines (budget {a.budget})")
    return C.PASS


if __name__ == "__main__":
    sys.exit(main())
