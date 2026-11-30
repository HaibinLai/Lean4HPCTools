#!/bin/bash
# Build and audit a Lake project of models (see lean_check.py).   lean-check.sh <project> [--log axioms.txt]
exec python3 "$(cd "$(dirname "$0")" && pwd)/lean_check.py" "$@"
