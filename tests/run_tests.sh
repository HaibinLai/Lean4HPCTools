#!/bin/bash
# Self-test of the skills: the Lean template builds and audits clean, every mutation is detected, a planted sorry /
# native_decide / axiom is caught, the findings tool validates, the case runner records rows and crashes.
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

# verbatim harness builder: build, check, detect an edited harness and a changed source
E="$here/skills/kernel-audit/examples/esbmc-template"
expect 0 "verbatim build" python3 "$S/verbatim.py" build "$E" "$E/harness.tmpl.c" "$tmp/harness.c"
expect 0 "verbatim check" python3 "$S/verbatim.py" check "$E" "$tmp/harness.c"
sed 's/rnorm > tol/rnorm >= tol/' "$tmp/harness.c" > "$tmp/edited.c"
expect 1 "verbatim detects an edited harness" python3 "$S/verbatim.py" check "$E" "$tmp/edited.c"
cp -R "$E" "$tmp/src2"; sed -i.bak 's/return 0;/return 2;/' "$tmp/src2/src/accept.c"
expect 1 "verbatim detects a changed source" python3 "$S/verbatim.py" check "$tmp/src2" "$tmp/harness.c"

# regression comparison
printf 'a\nb\n' > "$tmp/rc.txt"; printf 'exit,row\n0,r0,a,OK\n0,r0,b,OK\nLIST_DONE\n' > "$tmp/r1.csv"
printf 'exit,row\n0,r0,a,OK\n139,MISSING,b\nLIST_DONE\n' > "$tmp/r2.csv"
expect 0 "regr_compare identical" python3 "$S/regr_compare.py" "$tmp/rc.txt" "$tmp/r1.csv" "$tmp/r1.csv"
expect 1 "regr_compare reports a change" python3 "$S/regr_compare.py" "$tmp/rc.txt" "$tmp/r1.csv" "$tmp/r2.csv"

# determinism of a command across processes
expect 0 "determinism of a fixed command" bash "$S/determinism.sh" 4 echo same
cat > "$tmp/rand.sh" <<'R'
#!/bin/bash
echo "$RANDOM$RANDOM$$"
R
chmod +x "$tmp/rand.sh"
expect 1 "determinism detects varying output" bash "$S/determinism.sh" 4 "$tmp/rand.sh"

# ESBMC runner: UNAVAILABLE without esbmc; with ESBMC set, the example's properties 1 and 3 hold and 2 fails
if [ -n "${ESBMC:-}" ] && [ -x "${ESBMC:-}" ]; then
  expect 0 "esbmc example properties 1 and 3 proved" bash "$S/esbmc_run.sh" "$tmp/harness.c" 3 1,3
  expect 1 "esbmc example property 2 refuted (NaN accepted)" bash "$S/esbmc_run.sh" "$tmp/harness.c" 3 2
else
  expect 3 "esbmc_run reports UNAVAILABLE without esbmc" env ESBMC=/nonexistent bash "$S/esbmc_run.sh" "$tmp/harness.c" 3 1
fi

# findings vocabulary includes cpu-and-gpu-confirmed
expect 0 "findings accepts cpu-and-gpu-confirmed" python3 "$S/findings.py" add "$F" --routines "lib_solve [stale norm]" --source-file src/solve.cpp \
  --subsystem solvers --defect-class silent-wrong-result --trigger normal-input --impact misleading-status \
  --evidence cpu-and-gpu-confirmed --lean-theorems StaleNorm.code_unsound_iff --where-recorded "results/r2/TRIAGE.md"

echo; [ "$fails" -eq 0 ] && echo "PASS all self-tests" || echo "FAIL $fails self-tests"
[ "$fails" -eq 0 ]
