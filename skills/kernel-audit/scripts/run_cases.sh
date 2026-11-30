#!/bin/bash
# Run a probe once per line of a case list (one process per case, so a crash loses one case, not the run).
#   run_cases.sh <probe-exe> <cases.txt> <out-prefix>
# Writes <out-prefix>.csv: "exit,row" with the probe's first stdout line starting with r<digit> (or MISSING,<case>),
# and <out-prefix>.err: stderr of every case under an "== <case>" header.  Ends the CSV with LIST_DONE.
# Exit 0 when every case produced a row, 1 when some did not, 2 on usage errors.
set -u
[ "$#" -eq 3 ] || { echo "usage: run_cases.sh <probe-exe> <cases.txt> <out-prefix>"; exit 2; }
exe=$1; list=$2; out=$3
[ -x "$exe" ] || { echo "UNAVAILABLE probe $exe is not executable"; exit 3; }
echo "exit,row" > "$out.csv"; : > "$out.err"; missing=0
while IFS= read -r c || [ -n "$c" ]; do
  c=$(echo "$c" | sed 's/#.*//; s/^[[:space:]]*//; s/[[:space:]]*$//'); [ -n "$c" ] || continue
  # shellcheck disable=SC2086
  o=$("$exe" $c 2> "$out.e1"); rc=$?
  row=$(printf '%s\n' "$o" | grep -m1 '^r[0-9]')
  { echo "== $c"; cat "$out.e1"; } >> "$out.err"
  if [ -n "$row" ]; then echo "$rc,$row" >> "$out.csv"; else echo "$rc,MISSING,$c" >> "$out.csv"; missing=$((missing+1)); fi
done < "$list"
rm -f "$out.e1"; echo "LIST_DONE" >> "$out.csv"
echo "wrote $out.csv ($missing cases without a row)"; [ "$missing" -eq 0 ]
