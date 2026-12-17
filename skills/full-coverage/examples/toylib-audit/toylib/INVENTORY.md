# toylib 1.0: inventory

Marks: ❌ reproduced, ⚠️ candidate, ✅ no problem seen, 📄 matches the documentation.

| ID | mark | location | description |
|---|---|---|---|
| T001 | ❌ | `src/norm.c:12` | `toy_norm` squares the entries without scaling, so it returns Inf once an entry exceeds 2^512.<br>证据：[`norm/result.txt`](../experiments/toylib/norm/result.txt).  Below the overflow point the results for x and 2^-k·x are bit-identical after rescaling (hex in the same file). |
| T002 | ⚠️ | `src/solve.c:77` | `toy_solve` stops when `r < tol`; a NaN residual never satisfies it, so the loop runs to maxit and reports "not converged" instead of an error.  未查. |
