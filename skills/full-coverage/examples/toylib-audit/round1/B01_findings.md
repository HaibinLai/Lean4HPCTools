| ID | mark | file:line | short description | evidence |
|---|---|---|---|---|
| T010 | ❌ 静默 | `src/util/scale.c:9` | `toy_scale` with alpha = 0 returns early, so NaN entries of x stay NaN; reference BLAS scal gives 0 | `experiments/toylib/scale/result.txt` |
