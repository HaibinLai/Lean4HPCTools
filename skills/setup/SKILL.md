---
name: setup
description: "Prepare the tools for kernel-audit and lowprec-proof: elan with the pinned Lean 4 toolchain (core only), Python 3, and optionally a CUDA GPU host (local or over ssh) for differential probes. Use for first installation, a missing lake/lean, or checking a GPU host before probes."
---

# Set up

1. **Python 3.9+** — the scripts use only the standard library.
2. **Lean**: install elan from https://github.com/leanprover/elan (user-level, no root) unless `lake` already runs.
   The template pins `leanprover/lean4:v4.36.0` in `lean-toolchain`; elan installs it on first use.  If the user's
   machine keeps toolchains elsewhere, set `LAKE=/path/to/lake` or put the toolchain's `bin/` first on PATH.
   Check: `bash <kernel-audit>/scripts/lean-check.sh <kernel-audit>/examples/lean-template` prints `PASS`.
3. **Mutation runner**: `python3 <kernel-audit>/scripts/mutate.py <kernel-audit>/examples/lean-template
   <kernel-audit>/examples/lean-template/Model/*.mutations` prints `PASS all mutations detected`.
4. **GPU host** (optional, only for probes):
   - local: `nvidia-smi` and `nvcc` on PATH;
   - Linux over ssh: a host alias in `~/.ssh/config`; `bash <kernel-audit>/scripts/gpu_status.sh --host <alias>`
     prints `READY`; `remote_probe.sh` builds with the host's `nvcc`;
   - Windows: MSVC build tools and the CUDA toolkit; set `VCVARS`, `CUDA_ROOT`, `LIB_INC`, `LIB_LIBS` for
     `scripts/windows/build_probe.bat`, run cases with `scripts/windows/run_list.ps1`.
   Ask the owner before installing anything on a shared host, and use the scratch location they allow.
5. Report the versions found, the environment variables the user must set, and anything still missing
   (`UNAVAILABLE` lines include the remedy).
