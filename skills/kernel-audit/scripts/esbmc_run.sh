#!/bin/bash
# Run ESBMC on a harness once per property and report each verdict.
#   esbmc_run.sh <harness.c|.cpp> <unwind> <PROP numbers, comma-separated> [extra ESBMC / -D arguments...]
# Each property is compiled with -DPROP=<n>.  ESBMC is taken from $ESBMC or PATH.  Lines:
#   PASS  prop <n>: VERIFICATION SUCCESSFUL (k properties)     proof for every input within the unwinding bound
#   FAIL  prop <n>: VERIFICATION FAILED (violated: ...)         counterexample in <harness>.prop<n>.log
#   FAIL  prop <n>: parsing / unwinding problem                  not a verdict on the code; read the log
# Exit 0 if every property passed, 1 otherwise, 2 usage, 3 ESBMC missing.  A FAIL may be the expected outcome (a
# defect): say which properties are expected to fail.  Unwinding assertions stay on, so a too-small bound is a FAIL.
set -u
[ "$#" -ge 3 ] || { echo "usage: esbmc_run.sh <harness> <unwind> <props> [args...]"; exit 2; }
h=$1; uw=$2; props=$3; shift 3
E=${ESBMC:-$(command -v esbmc || true)}
[ -n "$E" ] && [ -x "$E" ] || { echo "UNAVAILABLE esbmc not found (set ESBMC=/path/to/esbmc; see the setup skill)"; exit 3; }
[ -f "$h" ] || { echo "usage: harness $h not found"; exit 2; }
rc=0
for p in $(echo "$props" | tr ',' ' '); do
  log="$h.prop$p.log"
  "$E" "$h" -DPROP="$p" --unwind "$uw" "$@" > "$log" 2>&1
  n=$(grep -Eo '[0-9]+ of [0-9]+ properties failed' "$log" | tail -1)
  if grep -q "VERIFICATION SUCCESSFUL" "$log"; then echo "PASS  prop $p: VERIFICATION SUCCESSFUL ($n)"
  elif grep -q "unwinding assertion" "$log" && grep -q "VERIFICATION FAILED" "$log" && grep -q "FAILED.*unwinding" "$log"; then
    echo "FAIL  prop $p: unwinding bound $uw too small (not a verdict on the code), see $log"; rc=1
  elif grep -q "VERIFICATION FAILED" "$log"; then
    v=$(grep -A3 "^Violated property" "$log" | tail -1 | sed 's/^ *//' | cut -c1-100)
    echo "FAIL  prop $p: VERIFICATION FAILED ($n; violated: $v), counterexample in $log"; rc=1
  else echo "FAIL  prop $p: no verdict (parsing error?), see $log"; rc=1; fi
done
exit $rc
