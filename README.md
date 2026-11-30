# Lean4HPCTools

Agent skills for auditing GPU numerical kernels with **core Lean 4** models and **GPU differential tests**, and for
proving what **low-precision kernels** (FP64 emulation on INT8/FP16, bf16 accumulation, mixed-precision iterative
refinement) actually guarantee.

The method comes from a full audit of MAGMA 2.10.0: 319 recorded defects, 256 reproduced on a GPU, 277 with Lean theorems
(public record: [FM4HPC](https://github.com/HaibinLai/FM4HPC), `operators/magma/`).  Version 0.2 adds what the
Ginkgo 796a388 (69 defects) and PETSc 3.26.2 (33 defects) audits needed: sparse-solver and stopping-test mechanisms,
debugging and regression of patched builds, and stronger evidence than a model — executable conformance, exhaustive
checks, and bounded model checking of the library's own source lines with ESBMC.  This repository packages the
workflow, the briefs given to sub-agents, the checking tools and worked examples so the next library can reuse them.

[中文说明](#中文说明)

## Skills

| Skill | Use it for |
|---|---|
| [`kernel-audit`](skills/kernel-audit/SKILL.md) | Read a kernel or solver library, model each candidate defect in Lean (general theorem + concrete instance), confirm it with a CPU/GPU probe, debug and regress patches, prove the source with ESBMC, record it in `FINDINGS.csv` |
| [`lowprec-proof`](skills/lowprec-proof/SKILL.md) | Prove slice exactness, exact accumulation, CRT range, estimator soundness, error bounds and acceptance tests of low-precision kernels; find the unenforced preconditions |
| [`setup`](skills/setup/SKILL.md) | Prepare elan/Lean, Python and an optional local / ssh / Windows GPU host |

## Install

Claude Code:

```text
/plugin marketplace add HaibinLai/Lean4HPCTools
/plugin install lean4hpc-tools@lean4hpc-tools
```

Other agents: copy or symlink `skills/<name>/` into the agent's skills directory (each skill is a `SKILL.md` with
`references/`, `scripts/` and `examples/`).

## Tools

All in `skills/kernel-audit/scripts/`, standard-library Python and bash.  Every tool prints `PASS` / `FAIL` / `READY` /
`UNAVAILABLE` and exits 0 / 1 / 2 (usage) / 3 (tool missing).

| Tool | What it does |
|---|---|
| `lean_check.py` (`lean-check.sh`) | `lake build`, then audits **every** theorem of the project: no `sorry`, no declared axiom, no `native_decide`, axioms only `propext` / `Classical.choice` / `Quot.sound`; `--log` writes a diffable axioms log |
| `mutate.py` | applies each mutation in `Model/<Name>.mutations` to a copy of the model: DETECTED / MISSED / INVALID, plus theorems no mutation breaks |
| `findings.py` | `init` / `add` / `validate` / `next` / `stats` / `find` for the `FINDINGS.csv` register with controlled vocabularies |
| `coverage.py` | public functions and source files touched by findings, probes, Lean and audit documents; lists unread files |
| `gpu_status.sh` | is the (local or ssh) GPU free enough to run probes |
| `run_cases.sh`, `remote_probe.sh`, `windows/run_list.ps1`, `windows/build_probe.bat` | one process per case, one CSV row per case, crashes recorded as MISSING |
| `regr_compare.py` | compares two runs of a case list (before / after a patch) case by case |
| `determinism.sh` | runs one command in N fresh processes; differing outputs point to uninitialised memory or races |
| `verbatim.py` | builds a harness whose code under test is copied verbatim from the library (sha-marked), and checks it later |
| `esbmc_run.sh`, `windows/run_esbmc.bat` | runs ESBMC per property: proof within the bound, or a counterexample |
| `windows/win_crash.hpp` | header-only crash reporter for Windows probes: exception, module+symbol, stack |

## Examples

`skills/kernel-audit/examples/lean-template/` is a Lake project (Lean 4.36.0, no dependencies) with five models,
each with a `.mutations` file:

| Model | Pattern | Real case |
|---|---|---|
| `GridLimit` | last chunk empty when m is a multiple of the super-block size; grid.y > 65535 | MAGMA laset/lacpy, geadd |
| `ComplexConj` | conj(α) where α belongs (Gaussian-integer model) | MAGMA zsyr2k, zlarf |
| `StatusFlow` | error return dropped between layers; fixed version proves the contract | MAGMA applyQ_v2 → zheevdx_2stage |
| `SliceExact` | K·4^s ≤ 2^24 makes slice accumulation exact; K = 1 needs a special case | OzBLAS |
| `NanFold` | running max drops NaN; `!(r > tol)` accepts NaN | SuperLU, LAPACK-style IR tests |
| `StaleNorm` | stopping test uses the norm from before the last update; the fix is sound | Ginkgo IDR (G033) |

`examples/esbmc-template/` is a bounded-model-checking example: a toy acceptance test in `src/accept.c`, a harness
template with `@@VERBATIM@@` lines, and three properties (two proved, one refuted with rnorm = NaN by ESBMC 8.8).

`examples/probe-template/probe_template.cu` is a self-contained CUDA probe (guard zones, documented reference, one
CSV row per case) on a toy copy of a real defect; on an RTX 5070 Ti it reports 49 guard writes for a negative
increment, as the real `magmablas_zswap` does.

## Quick start

```shell
# Lean: build and audit the examples, then mutation-test them
bash skills/kernel-audit/scripts/lean-check.sh skills/kernel-audit/examples/lean-template
python3 skills/kernel-audit/scripts/mutate.py skills/kernel-audit/examples/lean-template \
    skills/kernel-audit/examples/lean-template/Model/*.mutations
# self-test of every tool
bash tests/run_tests.sh
```

## Scope

A Lean theorem is about the transcribed model; the instance theorem plus the GPU row tie it to the code.  The
[verification ladder](skills/kernel-audit/references/verification-ladder.md) lists what each stronger level adds; a
general machine-checked proof of a C++ library is not available with these tools.  Multi-GPU
paths tested with one GPU, emulated callers and reading-only findings are reported as such.  The tools do not prevent
an agent from weakening a model on purpose; review the diff of every model you did not write.

---

## 中文说明

这是一套给 agent 用的 skill 库，把我们审计 MAGMA 2.10.0 的流程固化下来，方便复用到下一个数值库：
- **kernel-audit**：读码找候选缺陷 → 用纯 Lean 4（不依赖 Mathlib）建模，证明一般形式的定理和一个与 GPU 结果一致的具体实例 → 在 CPU / GPU 上做差分测试 → 登记进 `FINDINGS.csv`。0.2 版新增的内容来自 Ginkgo 和 PETSc 的审计：
  - 求解器类库的缺陷机制，例如停止判据的输入、返回的解与判据所用残差不一致、未初始化的工作区；
  - 崩溃和不确定性的 debug 手册；
  - 补丁加回归测试的流程；
  - 比模型更强的几种证据：修正后逻辑的证明、Lean 模型与编译后库的一致性检验、有限输入域上的穷举，以及用 ESBMC 对逐字取自源码的代码做有界证明。
- **lowprec-proof**：专门针对低精度模拟高精度的算子（Ozaki 切片、INT8/FP16 精确累加、CRT 范围、ESC 估计、误差界、迭代细化的接受判据），先证明在前提条件下的正面结论，再检查代码有没有保证这些前提，没保证的地方就是缺陷所在。
- **setup**：准备 elan / Lean、Python 和可选的 GPU 主机（本地、ssh 或 Windows）。

工具都在 `skills/kernel-audit/scripts/`：
- `lean_check.py` 自动检查项目里**所有**定理有没有 sorry、native_decide、多余公理；
- `mutate.py` 做变异测试，确认定理确实依赖于转写的代码；
- `findings.py` 管理缺陷登记表；
- `coverage.py` 统计覆盖率；
- `regr_compare.py` 对比补丁前后两次运行的结果；
- `determinism.sh` 检查同样的输入在多个进程里结果是否一致；
- `verbatim.py` 和 `esbmc_run.sh` 用来生成 ESBMC 测试外壳并运行；
- 另有若干 GPU 探针运行脚本，以及 Windows 崩溃报告器。

示例在 `skills/kernel-audit/examples/`，包括 6 个 Lean 模型、1 个 CUDA 探针模板和 1 个 ESBMC 外壳模板。跑 `bash tests/run_tests.sh` 可以自测全部工具。
