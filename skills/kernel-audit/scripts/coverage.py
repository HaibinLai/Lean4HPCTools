#!/usr/bin/env python3
"""How much of a library an audit has touched: public functions and source files.

  python3 coverage.py --root <library-root> --header include/foo.h [--header ...]
                      --sources 'src/*.cu' [--sources ...] [--func-regex REGEX]
                      [--findings FINDINGS.csv] [--docs 'audit/**/*.md' ...] [--probes 'probes/**/*.c*' ...]
                      [--precision-map]

Public functions = names matched by --func-regex (group 1) in the headers.  Default regex: `\\b(\\w+)\\s*\\(` filtered
to names that also appear as a definition in some source file.
  in findings : named in FINDINGS.csv (routines or source_file)
  lean        : named in a FINDINGS.csv row whose lean_theorems is filled
  probed      : called by a probe program (--probes)
  touched     : any of the above, or named in an audit document (--docs)
A source file counts as read when an audit document or FINDINGS.csv names it (file name, any letter case) or it
defines a touched function.  --precision-map maps the s/d/c/z (and ds/zc, [sdcz]) variants of a name to its z form,
as in LAPACK-style libraries generated from one precision; --bare-prefix magma_ also counts `zgetrf_gpu` or
`[zcds]getrf` written without the prefix.  Prints the unread files, largest first.
"""
import argparse
import collections
import csv
import glob
import os
import re


def files(root, patterns):
    out = []
    for p in patterns:
        out += [f for f in glob.glob(os.path.join(root, p), recursive=True) if os.path.isfile(f)]
    return sorted(set(out))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--header", action="append", default=[])
    ap.add_argument("--sources", action="append", default=[])
    ap.add_argument("--func-regex", default=None)
    ap.add_argument("--findings")
    ap.add_argument("--docs", action="append", default=[], help="globs relative to the current directory")
    ap.add_argument("--probes", action="append", default=[], help="globs relative to the current directory")
    ap.add_argument("--precision-map", action="store_true")
    ap.add_argument("--bare-prefix", action="append", default=[],
                    help="also count a bare name (zgetrf_gpu, [zcds]getrf) as <prefix><name>, e.g. magma_")
    a = ap.parse_args()

    srcs = files(a.root, a.sources)
    src_text = {f: open(f, errors="ignore").read() for f in srcs}
    rx = re.compile(a.func_regex or r"\b([A-Za-z_]\w*)\s*\(")
    pub = {}
    for h in a.header:
        for n in rx.findall(open(os.path.join(a.root, h), errors="ignore").read()):
            pub.setdefault(n, os.path.basename(h))
    if not a.func_regex:  # keep only names some source file defines at the start of a line
        defined = set()
        for t in src_text.values():
            defined |= set(re.findall(r"^\s*(?:\w[\w\s\*]*\s)?([A-Za-z_]\w*)\s*\([^;]*$", t, re.M))
        pub = {n: h for n, h in pub.items() if n in defined}
    P = set(pub)

    bare = re.compile(r"^(\[[sdcz]+\]|ds|zc|[sdcz])([a-z][a-z0-9_]{2,})$")

    def canon(name):
        out = set()
        for pre in a.bare_prefix:
            m = bare.match(name) if a.precision_map else None
            w = (("zc" if m.group(1) in ("ds", "zc") else "z") + m.group(2)) if m else name
            out |= {pre + w} & P
        return out | canon_full(name)

    def canon_full(name):
        if not a.precision_map:
            return {name} & P
        m = re.match(r"^(\w*?_)(\[[sdcz]+\]|ds|zc|[sdcz])([a-z0-9_]+)$", name)
        if not m:
            return {name} & P
        pre = "zc" if m.group(2) in ("ds", "zc") else "z"
        c = m.group(1) + pre + m.group(3)
        return {x for x in (c, c[:-2] if c.endswith("_q") else c) if x in P}

    word = re.compile(r"[A-Za-z_][\w\[\]]*")

    def names(text):
        out = set()
        for w in set(word.findall(text)):
            out |= canon(w)
        return out

    F, L = set(), set()
    ftext = ""
    if a.findings:
        for r in csv.DictReader(open(a.findings, encoding="utf-8")):
            if r.get("evidence") == "withdrawn":
                continue
            s = names(r["routines"] + " " + r["source_file"]); F |= s
            ftext += r["routines"] + " " + r["source_file"] + "\n"
            if r.get("lean_theorems", "").strip() not in ("", "-", "—"):
                L |= s
    G = set()
    for f in files(".", a.probes):
        if os.path.getsize(f) < 3e6:
            G |= names(open(f, errors="ignore").read())
    docs = "".join(open(f, errors="ignore").read() for f in files(".", a.docs))
    T = F | G | L | names(docs)

    print(f"public functions {len(P)}: touched {len(T & P)}, probed {len(G)}, in findings {len(F)}, lean {len(L)}")
    by = collections.defaultdict(lambda: [0, 0, 0, 0])
    for n in P:
        b = by[pub[n]]; b[0] += 1; b[1] += n in T; b[2] += n in G; b[3] += n in L
    print(f"  {'header':24s} {'total':>5s} {'touched':>7s} {'probed':>6s} {'lean':>5s}")
    for h, b in sorted(by.items(), key=lambda x: -x[1][0]):
        print(f"  {h:24s} {b[0]:5d} {b[1]:7d} {b[2]:6d} {b[3]:5d}")

    stems = {s.lower() for s in re.findall(r"([A-Za-z][\w\-]+)\.(?:cpp|cu|c|cuh|h|hpp|f90|F90)\b", docs + ftext)}
    tot = collections.defaultdict(lambda: [0, 0, 0, 0]); left = []
    for f, t in src_text.items():
        d = os.path.relpath(os.path.dirname(f), a.root); b = os.path.basename(f)
        n = t.count("\n")
        k = b.rsplit(".", 1)[0].lower() in stems or bool(names(t) & T & {x for x in P if re.search(r"^\s*(?:\w[\w\s\*]*\s)?" + re.escape(x) + r"\s*\(", t, re.M)})
        x = tot[d]; x[0] += 1; x[1] += n; x[2] += k; x[3] += n if k else 0
        if not k:
            left.append((n, os.path.join(d, b)))
    print("\nsource files read")
    A = [0] * 4
    for d, x in sorted(tot.items()):
        print(f"  {d:24s} files {x[2]:4d}/{x[0]:4d}   lines {x[3]:7d}/{x[1]:7d}"); A = [p + q for p, q in zip(A, x)]
    print(f"  {'total':24s} files {A[2]:4d}/{A[0]:4d}   lines {A[3]:7d}/{A[1]:7d}")
    left.sort(reverse=True)
    print(f"not read: {len(left)} files, {sum(n for n, _ in left)} lines")
    for n, f in left[:60]:
        print(f"  {n:6d} {f}")


if __name__ == "__main__":
    main()
