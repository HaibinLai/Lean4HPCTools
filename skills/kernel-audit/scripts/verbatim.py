#!/usr/bin/env python3
"""Build a verification harness whose code under test is copied verbatim from the library source.

  verbatim.py build <src-root> <template> <out>   replace every line  @@VERBATIM <rel-path>:<a>-<b>@@  in the template
                                                  with lines a..b of <src-root>/<rel-path>, between marker comments that
                                                  record the path, the range and a sha256 of the copied text
  verbatim.py check <src-root> <harness>          re-read every marked block from the source and compare (detects a
                                                  harness edited by hand or a source tree that moved on)

The harness is the input of a bounded model checker (ESBMC, CBMC) or of a test; only the code around the markers
(stand-in types, macros, the property) is hand-written, and the report should say so.  Markers use /* */ so the
harness stays valid C and C++.  Prints PASS / FAIL lines; exit 0 / 1 / 2 (usage).
"""
import hashlib
import re
import sys
from pathlib import Path

MARK = re.compile(r"^\s*@@VERBATIM\s+(\S+):(\d+)-(\d+)@@\s*$")
BEGIN = re.compile(r"^/\* BEGIN VERBATIM (\S+):(\d+)-(\d+) sha256=([0-9a-f]{16}) \*/$")


def lines_of(root, rel, a, b):
    text = (Path(root) / rel).read_text(errors="replace").split("\n")
    if not (1 <= a <= b <= len(text)):
        raise ValueError(f"{rel}:{a}-{b} is outside the file ({len(text)} lines)")
    return "\n".join(text[a - 1:b])


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()[:16]


def build(root, template, out):
    res = []
    n = 0
    for line in Path(template).read_text().split("\n"):
        m = MARK.match(line)
        if not m:
            res.append(line)
            continue
        rel, a, b = m.group(1), int(m.group(2)), int(m.group(3))
        body = lines_of(root, rel, a, b)
        res += [f"/* BEGIN VERBATIM {rel}:{a}-{b} sha256={digest(body)} */", body, "/* END VERBATIM */"]
        n += 1
    Path(out).write_text("\n".join(res))
    print(f"PASS wrote {out} with {n} verbatim block(s)")
    return 0


def check(root, harness):
    text = Path(harness).read_text().split("\n")
    bad = 0
    blocks = 0
    i = 0
    while i < len(text):
        m = BEGIN.match(text[i])
        if not m:
            i += 1
            continue
        rel, a, b, h = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
        j = i + 1
        while j < len(text) and text[j] != "/* END VERBATIM */":
            j += 1
        body = "\n".join(text[i + 1:j])
        blocks += 1
        try:
            src = lines_of(root, rel, a, b)
        except (OSError, ValueError) as e:
            print(f"FAIL {rel}:{a}-{b}: {e}")
            bad += 1
            i = j + 1
            continue
        if digest(body) != h:
            print(f"FAIL {rel}:{a}-{b}: harness text was edited (hash {digest(body)} != marker {h})")
            bad += 1
        elif src != body:
            print(f"FAIL {rel}:{a}-{b}: the source no longer has these lines (source hash {digest(src)})")
            bad += 1
        i = j + 1
    if blocks == 0:
        print("FAIL no verbatim blocks found")
        return 1
    if bad == 0:
        print(f"PASS {blocks} verbatim block(s) match the source")
    return 1 if bad else 0


def main(argv):
    if len(argv) == 5 and argv[1] == "build":
        try:
            return build(argv[2], argv[3], argv[4])
        except (OSError, ValueError) as e:
            print(f"FAIL {e}")
            return 1
    if len(argv) == 4 and argv[1] == "check":
        return check(argv[2], argv[3])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
