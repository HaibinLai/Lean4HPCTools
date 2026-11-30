#!/usr/bin/env python3
"""Compare two runs of the same case list (e.g. before and after a patch), case by case.

  regr_compare.py <cases.txt> <before.csv> <after.csv> [--ignore REGEX]

The CSVs are the output of run_cases.sh / run_list.ps1 for the same case list ("exit,row" per case, a crash as
"exit,MISSING,case", LIST_DONE at the end); rows are paired with the cases in list order.  --ignore removes matching
text (timings, addresses, run-to-run noise you have explained) before comparing.  Prints one line per changed case
and a summary.  PASS when nothing changed, FAIL otherwise (a patch is expected to change some rows: read the list and
explain every change).  Exit 0 / 1 / 2 (usage).
"""
import re
import sys


def cases(path):
    out = []
    for line in open(path, errors="replace"):
        c = re.sub(r"#.*", "", line).strip()
        if c:
            out.append(c)
    return out


def rows(path):
    out = []
    for i, line in enumerate(open(path, errors="replace")):
        line = line.rstrip("\n")
        if i == 0 and line.startswith("exit"):
            continue
        if line == "LIST_DONE" or not line:
            continue
        out.append(line)
    return out


def main(argv):
    args = [a for a in argv[1:]]
    ignore = None
    if "--ignore" in args:
        k = args.index("--ignore")
        if k + 1 >= len(args):
            print(__doc__); return 2
        ignore = re.compile(args[k + 1])
        del args[k:k + 2]
    if len(args) != 3:
        print(__doc__)
        return 2
    cl, before, after = cases(args[0]), rows(args[1]), rows(args[2])
    if len(before) != len(cl) or len(after) != len(cl):
        print(f"FAIL row counts differ from the case list: cases {len(cl)}, before {len(before)}, after {len(after)}")
        return 1
    norm = (lambda s: ignore.sub("", s)) if ignore else (lambda s: s)
    changed = 0
    for c, b, a in zip(cl, before, after):
        if norm(b) != norm(a):
            changed += 1
            print(f"CHANGED {c}\n    before: {b[:200]}\n    after:  {a[:200]}")
    if changed == 0:
        print(f"PASS {len(cl)} cases identical")
        return 0
    print(f"FAIL {changed} of {len(cl)} cases changed")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
