#!/bin/bash
# Self-test of the skills: the Lean template builds and audits clean, every mutation is detected, a planted sorry /
# native_decide / axiom is caught, the findings tool validates, the case runner records rows and crashes, and the
# full-coverage tools take the toy audit from 4/7 to 7/7 criteria and catch planted fragment problems.
# Needs lake (or LAKE=...) and python3.  Exit 0 when every check passes.
set -u
here=$(cd "$(dirname "$0")/.." && pwd); S="$here/skills/kernel-audit/scripts"; T="$here/skills/kernel-audit/examples/lean-template"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; fails=0
ok() { echo "ok   $1"; }; no() { echo "FAIL $1"; fails=$((fails+1)); }
expect() { local want=$1 name=$2; shift 2; out=$("$@" 2>&1); rc=$?; if [ "$rc" -eq "$want" ]; then ok "$name"; else no "$name (exit $rc, wanted $want)"; echo "$out" | tail -15; fi; }

expect 0 "lean-check on the template" python3 "$S/lean_check.py" "$T" --log "$tmp/axioms.txt"
expect 0 "every mutation detected"   python3 "$S/mutate.py" "$T" "$T"/Model/*.mutations

# planted problems in a copy of the template
for bad in sorry native axiom; do
  cp -R "$T" "$tmp/$bad"; rm -rf "$tmp/$bad/.lake"
  case $bad in
    sorry)  printf 'namespace Bad\ntheorem t : 1 = 2 := sorry\nend Bad\n' > "$tmp/$bad/Model/Bad.lean";;
    native) printf 'namespace Bad\ntheorem t : 2 ^ 10 = 1024 := by native_decide\nend Bad\n' > "$tmp/$bad/Model/Bad.lean";;
    axiom)  printf 'namespace Bad\naxiom magic : 1 = 2\ntheorem t : 1 = 2 := magic\nend Bad\n' > "$tmp/$bad/Model/Bad.lean";;
  esac
  expect 1 "lean-check rejects $bad" python3 "$S/lean_check.py" "$tmp/$bad"
done
expect 0 "lean-check --allow-native accepts native_decide" python3 "$S/lean_check.py" "$tmp/native" --allow-native

# a mutation that changes nothing observable is MISSED
cp "$T/Model/GridLimit.lean" "$tmp/GridLimit.lean"
printf '## renaming a doc comment changes nothing\n- /-- rows per super block\n+ /-- rows in one super block\n' > "$tmp/GridLimit.mutations"
cp "$tmp/GridLimit.lean" "$tmp/GridLimit.mutations" "$tmp/sorry/Model/" 2>/dev/null
rm -f "$tmp/sorry/Model/Bad.lean"
expect 1 "mutate reports MISSED" python3 "$S/mutate.py" "$tmp/sorry" "$tmp/sorry/Model/GridLimit.mutations"

# findings register
F="$tmp/F.csv"
expect 0 "findings init" python3 "$S/findings.py" init "$F"
expect 0 "findings add" python3 "$S/findings.py" add "$F" --routines "lib_swap [negative inc from base]" --source-file src/swap.cu \
  --subsystem blas --defect-class memory-safety --trigger normal-input --impact crash-or-memory-corruption \
  --evidence gpu-confirmed --lean-theorems GridLimit.all_covered_iff --where-recorded "results/r1/TRIAGE.md"
expect 1 "findings rejects a bad vocabulary value" python3 "$S/findings.py" add "$F" --routines x --source-file y \
  --subsystem z --defect-class nonsense --trigger normal-input --impact performance --evidence reading-only --where-recorded w
expect 0 "findings validate" python3 "$S/findings.py" validate "$F"
[ "$(python3 "$S/findings.py" next "$F")" = "M002" ] && ok "findings next id" || no "findings next id"

# case runner with a fake probe: one row, one crash
cat > "$tmp/probe" <<'P'
#!/bin/bash
[ "$1" = crash ] && { echo "boom" >&2; exit 139; }
echo "r00,$1,OK"
P
chmod +x "$tmp/probe"; printf 'good\n# comment\ncrash\n' > "$tmp/cases.txt"
"$S/run_cases.sh" "$tmp/probe" "$tmp/cases.txt" "$tmp/out" >/dev/null
grep -q '^0,r00,good,OK$' "$tmp/out.csv" && grep -q '^139,MISSING,crash$' "$tmp/out.csv" && grep -q LIST_DONE "$tmp/out.csv" \
  && ok "run_cases records rows and crashes" || { no "run_cases"; cat "$tmp/out.csv"; }

# full-coverage: stats, batches, fragment check, merge, completeness on the toy audit (in a copy)
FC="$here/skills/full-coverage/scripts"; cp -R "$here/skills/full-coverage/examples/toylib-audit" "$tmp/toy"
cfg="$tmp/toy/toylib/coverage.json"
python3 "$FC/cov_stats.py" "$cfg" | grep -q 'public functions 4: touched 3, executed 2, in a finding 1, lean 0' \
  && python3 "$FC/cov_stats.py" "$cfg" | grep -Eq 'total +files +3 +1 +2 / +5' \
  && python3 "$FC/cov_stats.py" "$cfg" --no-backfill | grep -Eq 'total +files +3 +0 +2 / +5' \
  && ok "cov_stats numbers (named / claimed / verified)" || no "cov_stats numbers"
expect 0 "batches" python3 "$FC/batches.py" "$cfg" --out "$tmp/batches" --budget 100 --ids T:20:10
[ "$(ls "$tmp/batches" | wc -l | tr -d ' ')" = 2 ] && grep -q 'src/util/free.c' "$tmp/batches/B02.txt" \
  && ok "batches split by budget and module" || no "batches split"
expect 1 "completeness fails before the round" python3 "$FC/completeness.py" "$cfg"
expect 0 "fragments check" python3 "$FC/fragments.py" check "$cfg" "$tmp/toy/round1" --ids T010-T019
# a broken copy of the round: wrong line count, read claim on a partial file, ID outside the block, ❌ without
# evidence, a bit-identical claim without hex, a private path (built here so this file does not contain one)
cp -R "$tmp/toy/round1" "$tmp/bad"
sed -i.b 's/ — 30 — / — 40 — /' "$tmp/bad/B01_coverage.md"
sed -i.b 's/^src\/util\/free.c	full/src\/util\/free.c	partial/' "$tmp/bad/READ_DEPTH.tsv"
printf '| T031 | ❌ | `src/solve.c:5` | no evidence cited | probe not kept |\n' >> "$tmp/bad/B01_findings.md"
printf '| T011 | ⚠️ | `src/norm.c:3` | bit-identical to the old version | `experiments/toylib/scale/result.txt` |\n' >> "$tmp/bad/B01_findings.md"
printf 'notes copied from %s\n' "/Us""ers/someone/lib/src" >> "$tmp/bad/B01_coverage.md"
rm -f "$tmp/bad"/*.b
out=$(python3 "$FC/fragments.py" check "$cfg" "$tmp/bad" --ids T010-T019); rc=$?
miss=""; for want in "has 30 lines" "claimed read but READ_DEPTH says partial" "outside the assigned blocks" \
  "cites no existing evidence file" "bit-identical" "privacy:"; do echo "$out" | grep -q "$want" || miss="$miss [$want]"; done
[ "$rc" -eq 1 ] && [ -z "$miss" ] && ok "fragments check catches six planted problems" || { no "fragments check:$miss"; echo "$out"; }
expect 1 "merge refuses a failing round" python3 "$FC/fragments.py" merge "$cfg" "$tmp/bad" --label bad
expect 0 "fragments merge" python3 "$FC/fragments.py" merge "$cfg" "$tmp/toy/round1" --label "round 1"
grep -q '^| T010 | ❌ 静默 | .*<br>证据：`experiments/toylib/scale/result.txt` |$' "$tmp/toy/round1/merged_inventory_rows.md" \
  && ok "merge writes 4-column inventory rows" || no "merge inventory rows"
expect 0 "completeness passes after the round" python3 "$FC/completeness.py" "$cfg"
printf 'x %s\n' "/ro""ot/build" > "$tmp/leak.txt"
# full-coverage options for C++ libraries: qualified names, stem prefixes, findings CSV, legend rows, expectations
X="$tmp/cxx"; mkdir -p "$X/coverage" "$X/docs" "$X/exp"
printf 'Solver::apply\tinclude/Solver.hpp\nSolver::reset\tinclude/Solver.hpp\nBlockGmres\tinclude/LibBlockGmres.hpp\n' > "$X/coverage/public_functions.txt"
printf 'src/LibBlockGmres_impl.hpp\t40\nsrc/other.cpp\t10\n' > "$X/coverage/source_files.txt"
printf '# Notes\nThe Solver class: apply() ignores the scale. BlockGmres stalls (should be bit-identical across ranks).\n' > "$X/docs/notes.md"
printf 'id,routines,evidence,lean_theorems\nX1,Solver::reset,cpu-confirmed,-\nX2,BlockGmres,withdrawn,-\n' > "$X/FINDINGS.csv"
printf '| ID | mark | loc | desc |\n|---|---|---|---|\n| ❌ 已复现 | 1 行 | tally | - |\n| X1 | ❌ | src/other.cpp:3 | reset keeps state |\n' > "$X/INV.md"
printf '# Coverage\n## 没碰过的公开函数\nnone\n' > "$X/COV.md"
printf '{"root": ".", "docs": ["docs/**/*.md"], "inventory": "INV.md", "coverage_doc": "COV.md", "findings_csv": "FINDINGS.csv",\n "qualified_names": true, "stem_prefixes": ["Lib"]}\n' > "$X/coverage.json"
out=$(python3 "$FC/cov_stats.py" "$X/coverage.json" 2>&1)
echo "$out" | grep -q "public functions 3: touched 3, executed 0, in a finding 1" && ok "qualified names and findings CSV" || { no "qualified names and findings CSV"; echo "$out" | head -5; }
echo "$out" | grep -qE "total +files +1 +0 +0 / +2" && ok "stem prefixes name a file" || { no "stem prefixes name a file"; echo "$out" | tail -3; }
out=$(python3 "$FC/completeness.py" "$X/coverage.json" 2>&1)
echo "$out" | grep -q "^PASS gaps" && echo "$out" | grep -q "^PASS bits" && echo "$out" | grep -q "1 ❌ rows, 1 without" \
  && ok "legend rows, expectations, Chinese gap headings" || { no "legend rows, expectations, Chinese gap headings"; echo "$out"; }
# the bits rule: a long decimal integer is not hex; 17 significant digits or a hex digest is
printf 'iters 1234567890123456789\n' > "$X/exp/int.txt"
printf 'x = 0.10000000000000001\n' > "$X/exp/d17.txt"
printf 'sha 3f2a9c0d1e4b5a6c7d8e9f01\n' > "$X/exp/hash.txt"
printf '| X1 | ❌ | src/other.cpp:3 | bit-identical | `exp/int.txt` |\n' >> "$X/INV.md"
out=$(python3 "$FC/completeness.py" "$X/coverage.json" 2>&1)
echo "$out" | grep -q "^FAIL bits" || { no "a 19-digit integer passed as hex"; echo "$out"; }
sed -i.b 's|`exp/int.txt`|`exp/d17.txt`|' "$X/INV.md"; out1=$(python3 "$FC/completeness.py" "$X/coverage.json" 2>&1)
sed -i.b 's|`exp/d17.txt`|`exp/hash.txt`|' "$X/INV.md"; out2=$(python3 "$FC/completeness.py" "$X/coverage.json" 2>&1)
rm -f "$X"/*.b
echo "$out" | grep -q "^FAIL bits" && echo "$out1" | grep -q "^PASS bits" && echo "$out2" | grep -q "^PASS bits" \
  && ok "bits: integers are not hex; 17 digits and digests are" || { no "bits rule"; echo "$out1"; echo "$out2"; }

expect 1 "privacy scan finds a planted path" python3 "$FC/privacy.py" "$tmp/leak.txt"
expect 0 "privacy scan of the skills tree" python3 "$FC/privacy.py" "$here/skills" "$here/README.md"

echo; [ "$fails" -eq 0 ] && echo "PASS all self-tests" || echo "FAIL $fails self-tests"
[ "$fails" -eq 0 ]
