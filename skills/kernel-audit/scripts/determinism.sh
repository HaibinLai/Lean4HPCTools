#!/bin/bash
# Run one command several times in fresh processes and compare the outputs.  A deterministic routine on fixed input
# must print the same thing every time; differences across processes usually mean uninitialised memory (heap contents
# differ between runs), a race, or a random default (seed it, or set the routine's deterministic option).
#   determinism.sh <runs> <command> [args...]
# Prints PASS (all identical) or FAIL (k distinct outputs, with a count of each); exit 0 / 1 / 2 (usage).
# Tip: macOS fresh pages are often zero, which hides uninitialised reads; also try Windows or MallocPreScribble=1.
set -u
[ "$#" -ge 2 ] || { echo "usage: determinism.sh <runs> <command> [args...]"; exit 2; }
n=$1; shift
case $n in ''|*[!0-9]*) echo "usage: runs must be a number"; exit 2;; esac
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
for i in $(seq 1 "$n"); do "$@" > "$tmp/$i" 2>/dev/null; echo "$?" >> "$tmp/$i"; done
d=$(for i in $(seq 1 "$n"); do shasum "$tmp/$i" | cut -d' ' -f1; done | sort | uniq -c | sort -rn)
k=$(printf '%s\n' "$d" | wc -l | tr -d ' ')
if [ "$k" -eq 1 ]; then echo "PASS $n runs, identical output"; exit 0; fi
echo "FAIL $n runs, $k distinct outputs (count per output):"; printf '%s\n' "$d" | awk '{print "  " $1}'
first=$(ls "$tmp" | head -1); for i in $(seq 1 "$n"); do if ! cmp -s "$tmp/1" "$tmp/$i"; then echo "  run 1 vs run $i:"; diff "$tmp/1" "$tmp/$i" | head -6 | sed 's/^/    /'; break; fi; done
exit 1
