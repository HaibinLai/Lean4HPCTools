"""Shared logic of the full-coverage scripts (Python standard library only).

A library audit is described by one JSON config (see ../references/config.md).  Paths in the config:
  root, lists          relative to the config file's directory
  everything else      relative to root (globs use ** for any depth)
The lists directory holds the denominators and the reading evidence:
  public_functions.txt  name<TAB>header-or-module           (every public function in scope)
  source_files.txt      path<TAB>lines                      (every source file in scope)
  defs.txt              name<TAB>defining file              (optional)
  backfill.tsv          kind<TAB>name<TAB>how<TAB>evidence  (what the records prove, by name)
  *READ_DEPTH*.tsv      path<TAB>full|diff|partial|none<TAB>what was displayed
Exit codes: 0 PASS, 1 FAIL, 2 usage, 3 input missing (nothing was checked).
"""
import collections
import csv
import glob
import json
import os
import re
import sys

PASS, FAIL, USAGE, UNAVAILABLE = 0, 1, 2, 3
MARKS = ("❌", "⚠️", "✅", "📄")
HOW = ("cited-line", "patch", "probe-call", "inventory-text", "read")
DEPTH = ("full", "diff", "partial", "none")
STEM_SUFFIXES = ("_def", "_decl", "_impl", "_spec", "_internal")
NOT_COVERED = r"尚未覆盖|未覆盖|没碰过|没读|[Nn]ot covered|[Uu]ntouched|[Nn]ot read"
DEFS_FILES = ("defs.txt", "definitions.txt", "function_defs.txt")
CSV_SKIP = ("withdrawn", "reading-only", "rejected", "not-reproduced", "not-run")
BIT_CLAIM = re.compile(r"逐位相同|逐位不变|bit-identical|bitwise[- ]identical|bit-for-bit", re.I)
BIT_EXPECT = re.compile(r"(应当|应该|预期|should\s+be|would\s+be|expected\s+to\s+be)\s*$", re.I)
# What shows every bit of a double: 0x hex or a hex-float, a hex digest (at least one letter a-f, so a long decimal
# integer is not taken for hex), a 32+ digit 0/1 string, a hash name, or a decimal printed to 17 significant digits
# (%.17g / %.16e round-trip a double exactly).
BIT_SHOWN = re.compile(r"0x[0-9a-fA-F]{6,}|0x[0-9a-fA-F](?:\.[0-9a-fA-F]+)?p[+-]?\d+|\b(?![0-9]+\b)[0-9a-f]{16,}\b"
                       r"|\b[01]{32,}\b|sha256|sha1|md5", re.I)
DEC17 = re.compile(r"(?<![\w.])[-+]?(\d+)\.(\d+)(?:[eE][-+]?\d+)?(?![\w.])")


def shows_bits(text):
    if BIT_SHOWN.search(text):
        return True
    for m in DEC17.finditer(text):
        if len((m.group(1) + m.group(2)).lstrip("0")) >= 17:
            return True
    return False
EVID_EXT = r"(?:txt|log|csv|tsv|out|err|json|c|cc|cpp|cu|h|f|f90|F90|py|sh|jl|m|patch|diff|md|lean)"
PATH_TOK = re.compile(r"(?<![\w/.-])((?:\.\./|\./)*[\w.+-]+(?:/[\w.+-]+)*\." + EVID_EXT + r")(?::\d[\d\-–,]*)?(?![\w])")
LINK = re.compile(r"\]\(([^)\s]+)\)")
DIR_TOK = re.compile(r"`((?:\.\./|\./)*[\w.+-]+(?:/[\w.+-]+)*/)`")
# Generic patterns for files that will be published.  Written with a character class so that this list does not
# match itself when a project greps its own tree for the same strings.
PRIVACY = [r"/U[s]ers/[^/\s]+", r"/h[o]me/[A-Za-z0-9_.-]+/", r"/r[o]ot/", r"/p[r]ivate/(tmp|var)/",
           r"[A-Za-z]:\\U[s]ers\\", r"\b(10\.\d{1,3}|172\.(1[6-9]|2\d|3[01])|192\.168)\.\d{1,3}\.\d{1,3}\b",
           r"BEGIN [A-Z ]*PRIVATE KEY", r"\bgh[pousr]_[A-Za-z0-9]{20,}", r"\bsk-[a]nt-[A-Za-z0-9_-]{10,}",
           r"\bAKIA[0-9A-Z]{16}\b"]


def die(code, msg):
    print(msg)
    sys.exit(code)


def rd(p):
    with open(p, errors="ignore", encoding="utf-8") as fh:
        return fh.read()


def load_config(path):
    if not os.path.isfile(path):
        die(UNAVAILABLE, f"UNAVAILABLE config {path}")
    try:
        cfg = json.loads(rd(path))
    except json.JSONDecodeError as e:
        die(USAGE, f"FAIL config {path}: {e}")
    base = os.path.dirname(os.path.abspath(path))
    cfg["_config"] = os.path.abspath(path)
    cfg["_root"] = os.path.normpath(os.path.join(base, cfg.get("root", ".")))
    cfg["_lists"] = os.path.normpath(os.path.join(base, cfg.get("lists", "coverage")))
    cfg.setdefault("label", os.path.basename(base))
    for need in ("public_functions.txt", "source_files.txt"):
        if not os.path.isfile(os.path.join(cfg["_lists"], need)):
            die(UNAVAILABLE, f"UNAVAILABLE {need} in the lists directory {cfg.get('lists', 'coverage')}")
    return cfg


def at_root(cfg, p):
    return os.path.join(cfg["_root"], p)


def rel(cfg, p):
    return os.path.relpath(p, cfg["_root"])


def tsv(path, ncol):
    """Rows of a tab-separated file with at least ncol fields; '#' lines and blank lines skipped.
    Returns (lineno, fields, raw) triples; rows with fewer fields are returned with fields=None."""
    out = []
    if not os.path.isfile(path):
        return out
    for i, raw in enumerate(rd(path).split("\n"), 1):
        line = raw.rstrip("\r")
        if not line.strip() or line.startswith("#"):
            continue
        f = line.split("\t")
        out.append((i, f if len(f) >= ncol else None, line))
    return out


def load_lists(cfg):
    L = cfg["_lists"]
    pub = {}
    for _, f, _ in tsv(os.path.join(L, "public_functions.txt"), 2):
        if f:
            pub.setdefault(f[0], f[1])
    src = []
    for _, f, _ in tsv(os.path.join(L, "source_files.txt"), 2):
        if f:
            src.append((f[0], int(f[1])))
    defs = collections.defaultdict(set)
    dname = cfg.get("defs_file") or next((n for n in DEFS_FILES if os.path.isfile(os.path.join(L, n))), DEFS_FILES[0])
    for _, f, _ in tsv(os.path.join(L, dname), 2):
        if f:
            defs[f[1]].add(f[0])
    return pub, src, defs


def backfill_path(cfg):
    return os.path.join(cfg["_lists"], "backfill.tsv")


def load_backfill(cfg, path=None):
    return tsv(path or backfill_path(cfg), 4)


def depth_files(cfg, d=None):
    d = d or cfg["_lists"]
    return sorted({f for pat in ("*READ_DEPTH*.tsv", "*read_depth*.tsv") for f in glob.glob(os.path.join(d, pat))})


def load_depth(cfg, extra=()):
    """path -> (status, what was displayed); later files and later lines win."""
    out = {}
    for p in list(depth_files(cfg)) + list(extra):
        for _, f, _ in tsv(p, 2):
            if f:
                out[f[0]] = (f[1].strip(), f[2] if len(f) > 2 else "")
    return out


def verified(depth):
    """Files whose reading is verified: `full`, or `diff` against a file that is itself `full`."""
    full = {p for p, (s, _) in depth.items() if s == "full"}
    out = set(full)
    for p, (s, seen) in depth.items():
        if s == "diff" and any(q in seen for q in full if q != p):
            out.add(p)
    return out


def files(cfg, pats):
    out = set()
    for p in pats:
        out |= {f for f in glob.glob(at_root(cfg, p), recursive=True) if os.path.isfile(f) and os.path.getsize(f) < 3e6}
    skip = {os.path.abspath(cfg["_config"])}
    if cfg.get("coverage_doc"):
        skip.add(os.path.abspath(at_root(cfg, cfg["coverage_doc"])))
    ex = set()
    for p in cfg.get("exclude", []):
        ex |= {os.path.abspath(f) for f in glob.glob(at_root(cfg, p), recursive=True)}
    lists = os.path.abspath(cfg["_lists"]) + os.sep
    return sorted(f for f in out if os.path.abspath(f) not in skip | ex and not os.path.abspath(f).startswith(lists))


# ---- names --------------------------------------------------------------------------------------------------------
class Names:
    """Token matching of public-function names in record text, with case folding, precision families, aliases,
    C++ qualified names (`Class::method`) and a minimum length for bare names."""
    TOK = re.compile(r"%?[A-Za-z_][A-Za-z0-9_]*(\s*\()?")
    TOKQ = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z_~][A-Za-z0-9_]*)*(\s*\()?")

    def __init__(self, cfg):
        self.ci = bool(cfg.get("case_insensitive"))
        pre = cfg.get("precision_prefixes")
        if pre is None and cfg.get("precision_family"):
            pre = ["", "p"]
        self.prefixes = sorted({self.norm(x) for x in (pre or [])}, key=len, reverse=True)
        alt = "|".join(re.escape(x) for x in self.prefixes if x)
        self.famrx = re.compile(r"^(" + alt + r"|)[sdcz](\w+)$", re.I if self.ci else 0) if self.prefixes else None
        self.patrx = re.compile(r"\b(" + alt + r"|)(?:\?|\[[sdczSDCZ]+\])([A-Za-z]\w+)") if self.prefixes else None
        self.rules = [(re.compile(a), b) for a, b in cfg.get("aliases", [])]
        self.qual = bool(cfg.get("qualified_names"))
        self.short = int(cfg.get("min_name_len", 0))

    def norm(self, s):
        return s.lower() if self.ci else s

    def fam(self, n):
        if not self.famrx:
            return n
        m = self.famrx.match(n)
        if not m or (m.group(1) == "" and "" not in self.prefixes):
            return n
        return m.group(1) + "?" + m.group(2)

    def tokens(self, text):
        s = set()
        for m in (self.TOKQ if self.qual else self.TOK).finditer(text):
            t = self.norm(m.group(0).rstrip("( \t\n"))
            parts = t.split("::")
            s.update(parts)
            if len(parts) > 1:
                s.add(t)
                s.update(parts[i] + "::" + parts[i + 1] for i in range(len(parts) - 1))
                s.add("::" + parts[-1])
            if m.group(1):
                s.add(parts[-1] + "(")
        if self.famrx:
            s |= {self.fam(t) for t in s}
            s |= {self.norm(a + "?" + b) for a, b in self.patrx.findall(text)}
        return s

    def keys(self, n):
        ks = [n]
        for rx, rep in self.rules:   # each rule applies to every key found so far
            for k in list(ks):
                k2 = rx.sub(rep, k)
                if k2 != k and k2 not in ks:
                    ks.append(k2)
        return [self.fam(self.norm(k)) for k in ks]

    def hit(self, n, toks):
        for k in self.keys(n):
            if "::" in k:
                if k in toks:
                    return True
                c, m = k.rsplit("::", 1)
                if len(m) >= 4 and m in toks and c.split("::")[-1] in toks:
                    return True
            elif k in toks and (len(k) > self.short or "::" + k in toks or k + "(" in toks):
                return True
        return False

    def hits(self, names, units):
        """Names hit in any of the token sets in units (a qualified name needs class and method in one unit)."""
        return {n for n in names if any(self.hit(n, u) for u in units)}


# ---- the numbers --------------------------------------------------------------------------------------------------
def compute(cfg, use_backfill=True):
    pub, src, defs = load_lists(cfg)
    N = Names(cfg)
    docs_f, code_f, lean_f = (files(cfg, cfg.get(k, [])) for k in ("docs", "code", "lean"))
    srcbase = {os.path.basename(p) for p, _ in src}
    # copies of library sources kept with the records (patched files) are records, not calls
    if cfg.get("skip_source_copies", True):
        code_f = [f for f in code_f if os.path.basename(f).replace(".orig", "") not in srcbase]
    docs_t = [rd(f) for f in docs_f]
    code_t = [rd(f) for f in code_f]
    lean_t = [rd(f) for f in lean_f]
    mark = re.compile(cfg.get("finding_mark", "❌"))
    bad = [l for f, t in zip(docs_f, docs_t) if f.endswith((".md", ".csv")) for l in t.split("\n") if mark.search(l)]
    rows_lean = []
    if cfg.get("findings_csv") and os.path.isfile(at_root(cfg, cfg["findings_csv"])):
        with open(at_root(cfg, cfg["findings_csv"]), errors="ignore", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                u = " ".join(v or "" for v in r.values())
                docs_t.append(u)
                if any(x in (r.get("evidence") or "") for x in CSV_SKIP):
                    continue
                bad.append(u)
                if (r.get("lean_theorems") or "").strip() not in ("", "-", "—"):
                    rows_lean.append(u)
    bad_lean = [l for l in bad if re.search(r"lean", l, re.I)] + rows_lean
    doc_text = "".join(docs_t)
    if N.qual:   # class and method must appear in the same file (records) or line (findings)
        U = lambda ts: [N.tokens(t) for t in ts]
    else:        # one token set per group is equivalent and much faster
        U = lambda ts: [N.tokens("\n".join(ts))]
    Ud, Ue, Ub, Ubl, Ul = U(docs_t), U(code_t), U(bad), U(bad_lean), U(lean_t)
    P = sorted(pub)
    E = N.hits(P, Ue)
    F = N.hits(P, Ub)
    if "find_list" in cfg:
        F = set(cfg["find_list"]) & set(P)
    L = N.hits(F, Ubl + Ul)
    if "lean_find_list" in cfg:
        L = set(cfg["lean_find_list"]) & set(P)
    T = N.hits(P, Ud + Ue + Ul) | E | F   # a name in a Lean file is a record too
    srcset = {p for p, _ in src}
    BFT, BFE, BFF, problems = set(), set(), set(), []
    if use_backfill:
        for ln, f, raw in load_backfill(cfg):
            if f is None:
                problems.append(f"backfill.tsv:{ln}: fewer than 4 tab-separated fields")
                continue
            kind, name, how = f[0], f[1], f[2]
            if how not in HOW:
                problems.append(f"backfill.tsv:{ln}: how '{how}' not in {'/'.join(HOW)}")
            if kind == "func":
                if name not in pub:
                    problems.append(f"backfill.tsv:{ln}: unknown func {name}")
                    continue
                (BFE if how == "probe-call" else BFT).add(name)
            elif kind == "file":
                if name not in srcset:
                    problems.append(f"backfill.tsv:{ln}: unknown file {name}")
                    continue
                BFF.add(name)
            else:
                problems.append(f"backfill.tsv:{ln}: kind '{kind}' is neither func nor file")
    Tdefs = T | BFT            # a probe-call does not make the defining file read
    T, E = T | BFT | BFE, E | BFE
    # files: named in a record (name or stem), defines a touched function, or a backfill file entry
    stems = {N.norm(x) for x in re.findall(r"([A-Za-z0-9_\-.]+)\.(?:[A-Za-z0-9]{1,4})\b", doc_text)}
    paths = N.norm(doc_text)
    TT = {N.fam(N.norm(n)) for n in Tdefs}
    copies = set()
    if cfg.get("read_copies"):
        cd = at_root(cfg, cfg["read_copies"])
        copies = {os.path.basename(f) for f in glob.glob(os.path.join(cd, "**", "*"), recursive=True)}
    depth = load_depth(cfg)
    V = verified(depth) & srcset
    named = set()
    spre = cfg.get("stem_prefixes")
    if spre is not None:   # BelosBlockGmresSolMgr.hpp is named by a touched BlockGmresSolMgr
        sprx = re.compile(r"^(" + "|".join(spre) + r")") if spre else None
        ssuf = re.compile(r"(" + "|".join(cfg.get("stem_suffixes", STEM_SUFFIXES)) + r")+$")
        Tl = {n.lower().split("::")[-1] for n in Tdefs}
        Tlong = {t for t in Tl if len(t) >= 5}
    for p, _ in src:
        b = os.path.basename(p)
        hit = (p in BFF or b in copies or N.norm(b) in paths or N.norm(b.split(".")[0]) in stems
               or N.norm(b.rsplit(".", 1)[0]) in stems or any(N.fam(N.norm(x)) in TT for x in defs.get(p, ())))
        if not hit and spre is not None:
            stem = b.rsplit(".", 1)[0]
            stem = sprx.sub("", stem) if sprx else stem
            whole = ssuf.sub("", stem).lower()
            hit = whole in Tl or bool({t.lower() for t in re.split(r"[_.\-]", stem) if t} & Tlong)
        if hit:
            named.add(p)
    return dict(pub=pub, src=src, P=P, T=T, E=E, F=F, L=L, read=named, claimed=BFF, verified=V, depth=depth,
                problems=problems, depthpartial={p for p, (s, _) in depth.items() if s in ("partial", "none")})


def module(cfg, p):
    d = int(cfg.get("module_depth", 2))
    return "/".join(p.split("/")[:d]) if p.count("/") >= d else (os.path.dirname(p) or ".")


# ---- evidence and privacy -----------------------------------------------------------------------------------------
def cited_paths(cfg, text, docfile=None):
    """Existing files (and `dir/` directories) a line of text cites: markdown link targets and path-like tokens."""
    cands = set(LINK.findall(text)) | set(PATH_TOK.findall(text)) | set(DIR_TOK.findall(text))
    bases = [cfg["_root"]] + ([os.path.dirname(docfile)] if docfile else [])
    bases += [at_root(cfg, d) for d in cfg.get("evidence_dirs", [])]
    out = set()
    for c in cands:
        c = re.sub(r"#.*$", "", c)
        c = re.sub(r":\d[\d\-–,]*$", "", c)
        if not c or "://" in c:
            continue
        for b in bases:
            p = os.path.normpath(os.path.join(b, c))
            if os.path.isfile(p) or (c.endswith("/") and os.path.isdir(p) and os.listdir(p)):
                out.add(p)
                break
        else:   # a short name (results_r4.txt, k2stage/x.txt): any file under evidence_dirs whose path ends with it
            tail = os.sep + os.path.normpath(c).lstrip("./" + os.sep)
            out |= {f for f in _evidence_index(cfg) if f.endswith(tail)}
    return sorted(out)


_EVI = {}


def _evidence_index(cfg):
    key = cfg["_config"]
    if key not in _EVI:
        _EVI[key] = [os.path.normpath(f) for d in cfg.get("evidence_dirs", [])
                     for f in glob.glob(os.path.join(at_root(cfg, d), "**", "*"), recursive=True) if os.path.isfile(f)]
    return _EVI[key]


def bit_claim_problem(cfg, line, docfile=None):
    """None when the line makes no bit-identical claim or cites a file that shows hex/bits/hash."""
    if not any(not BIT_EXPECT.search(line[max(0, m.start() - 20):m.start()]) for m in BIT_CLAIM.finditer(line)):
        return None   # only expectations ("应当逐位相同", "should be bit-identical")
    for p in cited_paths(cfg, line, docfile):
        if os.path.isfile(p) and os.path.getsize(p) < 3e6 and shows_bits(rd(p)):
            return None
    return "claims bit-identical results but cites no existing file that shows hex, bits or a hash"


def privacy_patterns(cfg=None, extra_file=None):
    pats = list(PRIVACY) + list((cfg or {}).get("privacy_patterns", []))
    if extra_file:
        pats += [l.strip() for l in rd(extra_file).split("\n") if l.strip() and not l.startswith("#")]
    return re.compile("|".join(f"(?:{p})" for p in pats), re.I)


def privacy_hits(rx, paths, allow=()):
    hits = []
    for p in paths:
        try:
            text = rd(p)
        except OSError:
            continue
        for i, line in enumerate(text.split("\n"), 1):
            m = rx.search(line)
            if m and not any(a in line for a in allow):
                hits.append(f"{p}:{i}: {m.group(0)}")
    return hits


def nul_bytes(p):
    if not os.path.isfile(p):
        return False
    with open(p, "rb") as fh:
        return b"\x00" in fh.read()
