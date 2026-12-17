# Lean4HPCTools

Agent skills for auditing GPU numerical kernels with **core Lean 4** models and **GPU differential tests**, and for
proving what **low-precision kernels** (FP64 emulation on INT8/FP16, bf16 accumulation, mixed-precision iterative
refinement) actually guarantee, and for **scanning a whole library** to a standard a script can check.

The method comes from a full audit of MAGMA 2.10.0: 319 recorded defects, 256 reproduced on a GPU, 277 with Lean theorems
(public record: [FM4HPC](https://github.com/HaibinLai/FM4HPC), `operators/magma/`).  This repository packages the
workflow, the briefs given to sub-agents, the checking tools and worked examples so the next library can reuse them.

[中文说明](#中文说明)

## Skills

| Skill | Use it for |
|---|---|
| [`kernel-audit`](skills/kernel-audit/SKILL.md) | Read a kernel library, model each candidate defect in Lean (general theorem + concrete instance), confirm it with a GPU probe, record it in `FINDINGS.csv` |
| [`lowprec-proof`](skills/lowprec-proof/SKILL.md) | Prove slice exactness, exact accumulation, CRT range, estimator soundness, error bounds and acceptance tests of low-precision kernels; find the unenforced preconditions |
| [`full-coverage`](skills/full-coverage/SKILL.md) | Scan a whole library to a checkable standard: denominators, one-agent reading rounds with a per-file reading log, fragment checks and merges, a seven-criterion completeness check |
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

In `skills/kernel-audit/scripts/` and `skills/full-coverage/scripts/`, standard-library Python and bash.  Every tool prints `PASS` / `FAIL` / `READY` /
`UNAVAILABLE` and exits 0 / 1 / 2 (usage) / 3 (tool missing).

| Tool | What it does |
|---|---|
| `lean_check.py` (`lean-check.sh`) | `lake build`, then audits **every** theorem of the project: no `sorry`, no declared axiom, no `native_decide`, axioms only `propext` / `Classical.choice` / `Quot.sound`; `--log` writes a diffable axioms log |
| `mutate.py` | applies each mutation in `Model/<Name>.mutations` to a copy of the model: DETECTED / MISSED / INVALID, plus theorems no mutation breaks |
| `findings.py` | `init` / `add` / `validate` / `next` / `stats` / `find` for the `FINDINGS.csv` register with controlled vocabularies |
| `coverage.py` | public functions and source files touched by findings, probes, Lean and audit documents; lists unread files |
| `gpu_status.sh` | is the (local or ssh) GPU free enough to run probes |
| `cov_stats.py` | from a `coverage.json` and the lists: public functions touched / executed / in a finding / Lean, and source files *named* in records, *claimed* read and *verified* read (per-file `READ_DEPTH` log) |
| `batches.py` | splits the files not yet verified into reading batches by module and line budget, with an ID block per batch |
| `fragments.py` | `check` a round's fragment files (line counts, reading log, exact names, ID blocks, ❌ evidence, NUL bytes, privacy) and `merge` them |
| `completeness.py` | the full-coverage standard: files, functions, backfill, gaps, evidence, bit-identical claims, privacy; PASS only when all seven pass |
| `privacy.py` | scans files before publication for home/temp paths, private addresses and credentials, plus project patterns from a file |
| `run_cases.sh`, `remote_probe.sh`, `windows/run_list.ps1`, `windows/build_probe.bat` | one process per case, one CSV row per case, crashes recorded as MISSING |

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

`skills/full-coverage/examples/toylib-audit/` is a five-file toy audit with one reading round in `round1/`: the
completeness check reports 4/7 criteria before the round and 7/7 after `fragments.py merge` (the self-test runs it).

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

A Lean theorem is about the transcribed model; the instance theorem plus the GPU row tie it to the code.  Multi-GPU
paths tested with one GPU, emulated callers and reading-only findings are reported as such.  The tools do not prevent
an agent from weakening a model on purpose; review the diff of every model you did not write.

---

## 中文说明

这是一套给 agent 用的 skill 库，把我们审计 MAGMA 2.10.0 的流程固化下来，方便复用到下一个数值库：
- **kernel-audit**：读码找候选缺陷 → 用纯 Lean 4（不依赖 Mathlib）建模，证明一般形式的定理和一个与 GPU 结果一致的具体实例 → 在 GPU 上做差分测试 → 登记进 `FINDINGS.csv`。
- **lowprec-proof**：专门针对低精度模拟高精度的算子（Ozaki 切片、INT8/FP16 精确累加、CRT 范围、ESC 估计、误差界、迭代细化的接受判据），先证明在前提条件下的正面结论，再检查代码有没有保证这些前提，没保证的地方就是缺陷所在。
- **full-coverage**：把一个库“扫完”变成可以检查的标准：文件清单和公开函数清单作分母；每轮只派一个 agent，按批读，每个文件写一行读法记录（`READ_DEPTH`：full / diff / partial / none，写明显示了哪些行）；协调者用 `fragments.py` 检查并合并，用 `completeness.py` 判断是否达标（七项全部 PASS）。脚本同时给出“记录里提到”“声称读过”“核实读完”三个文件数，论文和 README 只能用最后一个。
- **setup**：准备 elan / Lean、Python 和可选的 GPU 主机（本地、ssh 或 Windows）。

工具都在 `skills/kernel-audit/scripts/`：
- `lean_check.py` 自动检查项目里**所有**定理有没有 sorry、native_decide、多余公理；
- `mutate.py` 做变异测试，确认定理确实依赖于转写的代码；
- `findings.py` 管理缺陷登记表；
- `coverage.py` 统计覆盖率；`full-coverage/scripts/` 下另有 `cov_stats.py`、`batches.py`、`fragments.py`、`completeness.py`、`privacy.py`，用于整库扫描；
- 另有若干 GPU 探针运行脚本。

示例在 `skills/kernel-audit/examples/`，包括 5 个 Lean 模型和 1 个 CUDA 探针模板。跑 `bash tests/run_tests.sh` 可以自测全部工具。
