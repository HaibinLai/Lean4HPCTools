#!/bin/bash
# Build and run a probe on a Linux GPU host over ssh, then fetch the results.
#   remote_probe.sh <ssh-host> <remote-workdir> <probe.cu|.cpp> <cases.txt> <out-dir> [-- <extra nvcc / link flags>]
# Copies the probe, the case list and run_cases.sh to <remote-workdir>, builds with nvcc, runs every case, and
# copies <name>.csv / <name>.err back into <out-dir>.  Use a work directory on scratch storage the owner allows,
# and delete it when the audit is over.  Windows hosts: see scripts/windows/.
set -eu
[ "$#" -ge 5 ] || { echo "usage: remote_probe.sh <host> <workdir> <probe> <cases> <out-dir> [-- flags]"; exit 2; }
host=$1; wd=$2; probe=$3; cases=$4; outdir=$5; shift 5; [ "${1:-}" = "--" ] && shift
here=$(cd "$(dirname "$0")" && pwd); name=$(basename "${probe%.*}")
command -v ssh >/dev/null || { echo "UNAVAILABLE ssh"; exit 3; }
ssh "$host" "mkdir -p '$wd'"
scp -q "$probe" "$cases" "$here/run_cases.sh" "$host:$wd/"
ssh "$host" "cd '$wd' && nvcc -O2 -o '$name' '$(basename "$probe")' $* && bash run_cases.sh './$name' '$(basename "$cases")' '$name'" || true
mkdir -p "$outdir"; scp -q "$host:$wd/$name.csv" "$host:$wd/$name.err" "$outdir/"
echo "fetched $outdir/$name.csv"; grep -c ',OK$' "$outdir/$name.csv" | sed 's/^/OK rows: /'
