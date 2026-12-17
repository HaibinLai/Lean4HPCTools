#!/usr/bin/env python3
"""Scan files that will be published for user paths, private addresses and credentials.

  python3 privacy.py [--patterns FILE] [--config config.json] [--allow TEXT ...] PATH [PATH ...]

PATH may be a file or a directory (scanned recursively, files under 3 MB).  Built-in patterns: home and temp
directories of macOS/Linux/Windows, private IPv4 ranges, private keys, common token prefixes.  --patterns adds one
regular expression per line (put project-specific names there, outside the published tree); the config's
privacy_patterns list is added too.  --allow TEXT skips lines that contain TEXT.
Typical use before a commit:  git diff --cached --name-only | xargs python3 privacy.py --patterns ~/.private-patterns
Exit 0 PASS (no hit), 1 FAIL (hits listed), 3 when a pattern file is missing.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _cov as C  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--patterns")
    ap.add_argument("--config")
    ap.add_argument("--allow", action="append", default=[])
    a = ap.parse_args()
    if a.patterns and not os.path.isfile(a.patterns):
        C.die(C.UNAVAILABLE, f"UNAVAILABLE pattern file {a.patterns}")
    cfg = C.load_config(a.config) if a.config else None
    rx = C.privacy_patterns(cfg, a.patterns)
    todo = []
    for p in a.paths:
        if os.path.isdir(p):
            for dp, dn, fn in os.walk(p):
                dn[:] = [x for x in dn if x not in (".git", ".lake")]
                todo += [os.path.join(dp, f) for f in fn if os.path.getsize(os.path.join(dp, f)) < 3e6]
        elif os.path.isfile(p):
            todo.append(p)
    hits = C.privacy_hits(rx, sorted(todo), a.allow)
    for h in hits:
        print(f"FAIL {h}")
    print(f"{'PASS' if not hits else 'FAIL'} privacy: {len(todo)} files, {len(hits)} hits")
    return C.FAIL if hits else C.PASS


if __name__ == "__main__":
    sys.exit(main())
