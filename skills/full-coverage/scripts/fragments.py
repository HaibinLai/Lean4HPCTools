#!/usr/bin/env python3
"""Check and merge the fragment files a reading agent wrote for one round.

  python3 fragments.py check <config.json> <fragment-dir> [--ids E060-E069,E080-E089] [--columns 5]
  python3 fragments.py merge <config.json> <fragment-dir> --label "round 4" [--dry-run] [--force]

Fragment directory (one per round; see ../references/fragments.md):
  READ_DEPTH.tsv      path<TAB>full|diff|partial|none<TAB>what was displayed      (required when files were read)
  <B>_coverage.md     - `path` — lines — what the code checks or does — verdict  (one line per file of batch B)
  <B>_findings.md     | ID | mark | file:line | short description | evidence |   (markdown table)
  <B>_backfill.tsv    kind<TAB>name<TAB>how<TAB>evidence                          (any *_backfill.tsv)
check (exit 0 PASS / 1 FAIL):
  - every coverage line names a listed file with its listed line count and has a verdict;
  - every file in a coverage line has a READ_DEPTH row; `file ... read` backfill only for full (or diff) files;
  - backfill rows have 4 fields, known kind/how, names exactly as in the lists, no duplicates in the round;
    probe-call evidence cites an existing file;
  - findings: IDs match id_regex, are new (or the row says 补证据 / extra evidence), lie in --ids blocks;
    the mark is one of ❌ ⚠️ ✅ 📄; a ❌ row cites an existing evidence file; bit-identical claims cite a file
    that shows hex, bits or a hash; cited result files contain no NUL bytes;
  - no privacy pattern in the fragments or in the evidence files they cite.
merge (only after check passes, unless --force): appends new backfill rows to the lists' backfill.tsv and the
READ_DEPTH rows to the lists' READ_DEPTH.tsv, and writes <fragment-dir>/merged_inventory_rows.md (findings rows,
evidence joined into the description column unless --keep-columns) and merged_coverage.md (coverage lines by batch)
for the coordinator to paste into the inventory and the coverage document.
"""
import argparse
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _cov as C  # noqa: E402

COVLINE = re.compile(r"^- `([^`]+)` — ([\d,]+) — (.+?) — (.+)$")
EXTRA = re.compile(r"补证据|extra evidence", re.I)


def rows(path):
    """Markdown table rows of a findings fragment: lists of stripped cells, header and separator skipped."""
    out = []
    for i, line in enumerate(C.rd(path).split("\n"), 1):
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if re.fullmatch(r"[-: ]*", "".join(cells)) or cells[0].lower() in ("id", "#", "节"):
            continue
        out.append((i, cells, line))
    return out


def id_blocks(spec):
    blocks = []
    for part in filter(None, (spec or "").split(",")):
        m = re.fullmatch(r"([A-Za-z]*)(\d+)-([A-Za-z]*)(\d+)", part.strip())
        if not m:
            C.die(C.USAGE, f"bad --ids block {part}; use E060-E069")
        blocks.append((m.group(1), int(m.group(2)), int(m.group(4))))
    return blocks


def in_blocks(i, blocks):
    m = re.fullmatch(r"([A-Za-z]*)(\d+)", i)
    return bool(m) and any(m.group(1) == p and lo <= int(m.group(2)) <= hi for p, lo, hi in blocks)


def check(cfg, d, ids=None, columns=5, quiet=False):
    errs, notes = [], []
    pub, src, _ = C.load_lists(cfg)
    lines = dict(src)
    frag = sorted(glob.glob(os.path.join(d, "*")))
    depth_f = [f for f in frag if re.search(r"read_depth.*\.tsv$", os.path.basename(f), re.I)]
    depth = {}
    for f in depth_f:
        for ln, row, _ in C.tsv(f, 2):
            b = os.path.basename(f)
            if row is None:
                errs.append(f"{b}:{ln}: READ_DEPTH row needs path<TAB>status<TAB>what was displayed"); continue
            p, s = row[0], row[1].strip()
            if p not in lines:
                errs.append(f"{b}:{ln}: {p} is not in source_files.txt")
            if s not in C.DEPTH:
                errs.append(f"{b}:{ln}: status '{s}' not in {'/'.join(C.DEPTH)}")
            if s in ("full", "diff") and (len(row) < 3 or not row[2].strip()):
                errs.append(f"{b}:{ln}: a {s} row must say what was displayed (commands or line ranges)")
            depth[p] = (s, row[2] if len(row) > 2 else "")
    old_depth = C.load_depth(cfg)
    all_depth = dict(old_depth); all_depth.update(depth)
    ok_read = C.verified(all_depth)

    covered = []
    for f in [f for f in frag if f.endswith("_coverage.md")]:
        b = os.path.basename(f)
        for ln, line in enumerate(C.rd(f).split("\n"), 1):
            if not line.startswith("- `"):
                continue
            m = COVLINE.match(line)
            if not m:
                errs.append(f"{b}:{ln}: coverage line must be - `path` — lines — what it does — verdict"); continue
            p, n = m.group(1), int(m.group(2).replace(",", ""))
            covered.append(p)
            if p not in lines:
                errs.append(f"{b}:{ln}: {p} is not in source_files.txt")
            elif abs(lines[p] - n) > 1:
                errs.append(f"{b}:{ln}: {p} has {lines[p]} lines in source_files.txt, the line says {n}")
            if p not in depth:
                errs.append(f"{b}:{ln}: {p} has no READ_DEPTH row")
    if covered and not depth_f:
        errs.append("READ_DEPTH.tsv missing: every file in a coverage line needs a row")

    existing = {(f[0], f[1], f[2]) for _, f, _ in C.load_backfill(cfg) if f}
    seen, new_bf = set(), []
    for f in [f for f in frag if f.endswith("_backfill.tsv")]:
        b = os.path.basename(f)
        for ln, row, raw in C.tsv(f, 4):
            if row is None:
                errs.append(f"{b}:{ln}: backfill row needs kind<TAB>name<TAB>how<TAB>evidence"); continue
            kind, name, how, ev = row[:4]
            key = (kind, name, how)
            if kind not in ("func", "file"):
                errs.append(f"{b}:{ln}: kind '{kind}' is neither func nor file"); continue
            if how not in C.HOW:
                errs.append(f"{b}:{ln}: how '{how}' not in {'/'.join(C.HOW)}")
            if kind == "func" and name not in pub:
                errs.append(f"{b}:{ln}: func {name} is not in public_functions.txt (write the name exactly)")
            if kind == "file" and name not in lines:
                errs.append(f"{b}:{ln}: file {name} is not in source_files.txt")
            if how == "read" and kind != "file":
                errs.append(f"{b}:{ln}: how=read is for file rows only")
            if kind == "file" and how == "read" and name not in ok_read:
                st = all_depth.get(name, ("no row",))[0]
                errs.append(f"{b}:{ln}: {name} claimed read but READ_DEPTH says {st}")
            if how == "probe-call" and not C.cited_paths(cfg, ev, f):
                errs.append(f"{b}:{ln}: probe-call evidence must cite an existing probe file: {ev}")
            if key in seen:
                errs.append(f"{b}:{ln}: duplicate row {kind} {name} {how}")
            elif key in existing:
                notes.append(f"{b}:{ln}: already in backfill.tsv, merge skips it")
            else:
                new_bf.append(raw)
            seen.add(key)

    inv = C.rd(C.at_root(cfg, cfg["inventory"])) if cfg.get("inventory") and os.path.isfile(C.at_root(cfg, cfg["inventory"])) else ""
    id_rx = re.compile(cfg.get("id_regex", r"[A-Z]{0,4}\d{1,4}"))
    blocks = id_blocks(ids)
    ids_seen, finding_rows, evid = set(), [], set()
    for f in [f for f in frag if f.endswith("_findings.md")]:
        b = os.path.basename(f)
        for ln, cells, raw in rows(f):
            if len(cells) != columns:
                errs.append(f"{b}:{ln}: {len(cells)} columns, expected {columns}"); continue
            fid, mark = cells[0], cells[1]
            extra = bool(EXTRA.search(raw))
            if not id_rx.fullmatch(fid):
                errs.append(f"{b}:{ln}: ID '{fid}' does not match id_regex")
            if fid in ids_seen and not extra:
                errs.append(f"{b}:{ln}: ID {fid} used twice in this round")
            ids_seen.add(fid)
            if inv and re.search(r"\|\s*" + re.escape(fid) + r"\s*\|", inv) and not extra:
                errs.append(f"{b}:{ln}: ID {fid} already in the inventory (mark the row 补证据 / extra evidence)")
            if blocks and not extra and not in_blocks(fid, blocks):
                errs.append(f"{b}:{ln}: ID {fid} outside the assigned blocks {ids}")
            if not mark.startswith(C.MARKS):
                errs.append(f"{b}:{ln}: mark '{mark}' not one of {' '.join(C.MARKS)}")
            cited = C.cited_paths(cfg, raw, f)
            evid |= set(cited)
            if mark.startswith("❌") and not cited:
                errs.append(f"{b}:{ln}: {fid} is marked ❌ but cites no existing evidence file")
            bc = C.bit_claim_problem(cfg, raw, f)
            if bc:
                errs.append(f"{b}:{ln}: {fid} {bc}")
            finding_rows.append(cells)
    for p in sorted(evid):
        if C.nul_bytes(p):
            errs.append(f"{C.rel(cfg, p)}: contains NUL bytes (strip them: tr -d '\\000')")
    rx = C.privacy_patterns(cfg)
    for h in C.privacy_hits(rx, frag + sorted(evid)):
        errs.append("privacy: " + h.replace(d + os.sep, "").replace(cfg["_root"] + os.sep, ""))

    if not quiet:
        for n in notes:
            print(f"note {n}")
        for e in errs:
            print(f"FAIL {e}")
        nfull = sum(1 for s, _ in depth.values() if s in ("full", "diff"))
        print(f"{'PASS' if not errs else 'FAIL'} fragments: {len(covered)} coverage lines, {len(depth)} READ_DEPTH rows "
              f"({nfull} full/diff), {len(new_bf)} new backfill rows, {len(finding_rows)} findings rows, {len(errs)} problems")
    return errs, new_bf, depth, finding_rows


def merge(cfg, d, label, dry, force, keep, columns):
    errs, new_bf, depth, finding_rows = check(cfg, d, columns=columns)
    if errs and not force:
        print("FAIL merge refused: fix the problems above or pass --force")
        return C.FAIL
    bf = C.backfill_path(cfg)
    dp = os.path.join(cfg["_lists"], "READ_DEPTH.tsv")
    inv_out = os.path.join(d, "merged_inventory_rows.md")
    cov_out = os.path.join(d, "merged_coverage.md")
    inv_lines = []
    for c in finding_rows:
        if keep or len(c) < 5:
            inv_lines.append("| " + " | ".join(c) + " |")
        else:
            inv_lines.append("| " + " | ".join(c[:3]) + f" | {c[3]}<br>{cfg.get('evidence_join', '证据：')}{c[4]} |"
                             + ("" if len(c) == 5 else " " + " | ".join(c[5:]) + " |"))
    cov = []
    for f in sorted(glob.glob(os.path.join(d, "*_coverage.md"))):
        body = [l for l in C.rd(f).split("\n") if l.startswith("- `")]
        if body:
            cov += [f"### {os.path.basename(f)[:-len('_coverage.md')]}", ""] + body + [""]
    print(f"{'would append' if dry else 'append'} {len(new_bf)} rows to backfill.tsv, {len(depth)} rows to READ_DEPTH.tsv; "
          f"write {len(inv_lines)} inventory rows and {sum(1 for l in cov if l.startswith('- '))} coverage lines")
    if dry:
        return C.PASS
    if new_bf:
        with open(bf, "a", encoding="utf-8") as fh:
            fh.write(f"# {label}\n" + "".join(r + "\n" for r in new_bf))
    if depth:
        newfile = not os.path.isfile(dp)
        with open(dp, "a", encoding="utf-8") as fh:
            if newfile:
                fh.write("# path\tfull|diff|partial|none\twhat was displayed (later rows win)\n")
            fh.write(f"# {label}\n" + "".join(f"{p}\t{s}\t{w}\n" for p, (s, w) in depth.items()))
    with open(inv_out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(inv_lines) + ("\n" if inv_lines else ""))
    with open(cov_out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(cov))
    print(f"PASS merged {label}: paste merged_inventory_rows.md and merged_coverage.md, then rerun cov_stats.py")
    return C.PASS


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("check", "merge"))
    ap.add_argument("config")
    ap.add_argument("dir")
    ap.add_argument("--ids")
    ap.add_argument("--columns", type=int, default=None)
    ap.add_argument("--label")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--keep-columns", action="store_true")
    a = ap.parse_args()
    cfg = C.load_config(a.config)
    if not os.path.isdir(a.dir):
        C.die(C.UNAVAILABLE, f"UNAVAILABLE fragment directory {a.dir}")
    cols = a.columns or int(cfg.get("findings_columns", 5))
    if a.cmd == "check":
        errs = check(cfg, os.path.abspath(a.dir), a.ids, cols)[0]
        return C.FAIL if errs else C.PASS
    if not a.label:
        C.die(C.USAGE, "merge needs --label (a short round name written into backfill.tsv)")
    return merge(cfg, os.path.abspath(a.dir), a.label, a.dry_run, a.force, a.keep_columns, cols)


if __name__ == "__main__":
    sys.exit(main())
