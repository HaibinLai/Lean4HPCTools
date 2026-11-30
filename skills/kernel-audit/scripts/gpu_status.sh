#!/bin/bash
# Check that a GPU is free enough before running probes (shared machines: someone may be training or gaming).
#   gpu_status.sh [--host <ssh-host>] [--gpu 0] [--max-used-mib 6000] [--max-util 30]
# Prints the nvidia-smi line and READY (exit 0), BUSY (exit 1) or UNAVAILABLE (exit 3).
host=""; gpu=0; maxmem=6000; maxutil=30
while [ "$#" -gt 0 ]; do case "$1" in
  --host) host=$2; shift 2;; --gpu) gpu=$2; shift 2;; --max-used-mib) maxmem=$2; shift 2;; --max-util) maxutil=$2; shift 2;;
  *) echo "usage: gpu_status.sh [--host h] [--gpu i] [--max-used-mib m] [--max-util u]"; exit 2;; esac; done
q="nvidia-smi --id=$gpu --query-gpu=index,name,memory.used,memory.total,utilization.gpu --format=csv,noheader,nounits"
if [ -n "$host" ]; then line=$(ssh -o ConnectTimeout=10 "$host" "$q" 2>/dev/null | tr -d '\r'); else line=$($q 2>/dev/null); fi
[ -n "$line" ] || { echo "UNAVAILABLE nvidia-smi on ${host:-localhost}"; exit 3; }
echo "$line"
used=$(echo "$line" | cut -d, -f3 | tr -d ' '); util=$(echo "$line" | cut -d, -f5 | tr -d ' ')
if [ "$used" -le "$maxmem" ] && [ "$util" -le "$maxutil" ]; then echo "READY gpu $gpu (${used} MiB used, ${util}% util)"; exit 0; fi
echo "BUSY gpu $gpu (${used} MiB used > $maxmem or ${util}% util > $maxutil): wait or ask the owner"; exit 1
