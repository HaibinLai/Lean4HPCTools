# FINDINGS.csv schema

One row per independent defect.  Precision copies (s/d/c/z), `_gpu` / `_m` / batched variants of the same defect are
one row; list them in `routines`.  Write with `findings.py` (csv module; fields contain commas).

| Column | Content |
|---|---|
| `id` | `M001`, `M002`, … never reused; a withdrawn row keeps its id with evidence `withdrawn` |
| `routines` | public routines affected, then `[mechanism in one sentence, with the documented vs actual behaviour]` |
| `source_file` | files with the defect, `;`-separated, paths relative to the library root |
| `subsystem` | free text per library (e.g. `batched/vbatched`, `mixed-precision-IR`, `sparse-solvers`) |
| `defect_class` | vocabulary below |
| `trigger` | vocabulary below |
| `impact` | vocabulary below |
| `evidence` | vocabulary below |
| `lean_theorems` | theorem names, `,`-separated; empty when not modelled |
| `where_recorded` | `results/<round>/TRIAGE.md, <csv> (key numbers)` |

## Vocabularies

**defect_class**: `silent-wrong-result` · `missing-check` · `memory-safety` · `status-lost-or-overwritten` ·
`numerical-method` · `wrong-status-value` · `build-or-API` (includes documentation that contradicts the code) ·
`workspace-sizing` · `wrong-argument-number` · `launch-config` · `concurrency-race` · `integer-overflow` ·
`performance-only`

**trigger**: `normal-input` · `singular-or-indefinite` · `caller-misuse-or-stale-state` · `edge-size` ·
`non-finite-input` · `large-size` · `extreme-scaling` · `allocation-failure` · `build-option-or-backend` · `multi-gpu`

**impact**: `silent-wrong-result` (returns success with a wrong result) · `crash-or-memory-corruption` ·
`misleading-status` · `rejected-valid-call` · `cosmetic-message` · `performance`

**evidence**: `gpu-confirmed` · `cpu-confirmed` · `cpu-and-gpu-confirmed` (reproduced on both a host and a device
backend) · `gpu-emulated` (multi-GPU behaviour emulated on one GPU) ·
`reading-only` · `not-reproduced` (predicted, the run did not show it; excluded from statistics) · `withdrawn`

`findings.py stats` groups defect classes as: status handling (missing-check, status-lost-or-overwritten,
wrong-status-value, wrong-argument-number), wrong numerical result (silent-wrong-result, numerical-method), memory and
sizes (memory-safety, workspace-sizing, launch-config, integer-overflow), concurrency, build/API/docs/performance.
