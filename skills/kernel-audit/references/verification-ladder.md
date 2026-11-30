# The verification ladder: what each level proves about the real code

A Lean theorem is about a transcription.  These levels tie it to the library, from weakest to strongest.  Report each
finding at the level it reached, and say what the level does not cover.  Examples are from the Ginkgo 796a388 and
PETSc 3.26.2 audits (FM4HPC `operators/ginkgo/`, `operators/petsc/`).

| Level | What it shows | Cost | Not covered |
|---|---|---|---|
| 1. Defect model | the transcribed logic has the defect, for every input (`iff` theorem) plus the instance the run printed | low | that the transcription matches the code |
| 2. Mutation test | the theorems depend on the transcription as written (`mutate.py`) | low | that the mutated statements are false |
| 3. Repaired logic | the fixed logic meets its specification for every input (soundness, NaN safety, progress) | low | that the fix is what the library will ship |
| 4. Executable conformance | the model definitions, run with `lean --run`, predict the compiled library's output on generated inputs | medium | inputs outside the generated set |
| 5. Exhaustive check | the compiled function is compared with a specification on its *entire* finite input domain | medium | only for functions of ≤ 32 input bits or so |
| 6. Small-scope exhaustive | every structure up to a bound (all sparsity patterns of n × n, n ≤ 4) against a dense specification | medium | sizes above the bound; chosen values |
| 7. Bounded model checking | the library's own source lines, copied verbatim, proved for all values (all doubles) up to an unwinding bound (ESBMC) | high | sizes above the bound; the stand-in types; GPU concurrency |

## 3. Repaired logic
Prove the fix, not only the defect: the defect theorem says *when* the code fails, the repaired theorem says the
fix works *for every input*.  Examples: a NaN-aware stopping test stops at the first NaN for every residual history;
the conjugated dot xᴴx is ≥ 0 and = 0 only for x = 0 (so ρ = xᴴx cannot vanish, Ginkgo G007); Ruge–Stüben
interpolation with the row-k denominator reproduces constants on zero-row-sum rows (G058); checking an int64 before
converting it to size_t rejects every negative value and keeps every accepted one (G062).

## 4. Executable conformance
Core Lean definitions are executable.  A `def main : IO Unit` in the model project generates inputs with a fixed LCG,
evaluates the *same* definitions the theorems use, and prints `<kind> <inputs> => <prediction>`; a probe reads the
file, runs the library on the same inputs and prints `<kind> <inputs> => <observed>`; a script compares exactly
(integers, bit patterns).  Run with `lake env lean --run Model/Check.lean > cases.txt`.
- Include cases where the model predicts a deviation from the specification; they must agree too.
- Add a negative control: compare one backend's observations with the other backend's model; the predicted
  disagreements, and only those, must appear.
- Worked example: FM4HPC `lean/OptimiKahan/Ginkgo/ModelCheck.lean`, 334 cases, 0 disagreements on three builds.

## 5. Exhaustive check of a finite function
Pure functions of one float, one half, two small integers: compile the library's own header and enumerate every input
(2³² floats take seconds).  Use two independent specifications and check them against each other first (software
round-to-nearest-even and the hardware `_Float16` conversion on arm64).  Classify every mismatch (NaN payload only /
subnormal range / other) and compare the count with the size of the set the Lean model predicts; then prove that count
in Lean (`decide` on the formula).  Worked example: Ginkgo half/bfloat16 conversions, 184,549,374 flushed float→half
inputs, exactly the model's set; "other" mismatches 0 (FM4HPC `experiments/ginkgo/results/exhaustive/`).

## 6. Small-scope exhaustive
Enumerate every structure up to a bound and use values that make the result exact (distinct small integers, powers of
ten as the vector): all 2^(n²) sparsity patterns for SpMV, conversions, transposes, triangular solves.  Run it on every
backend; a backend that throws on a class of inputs shows up as a block of identical failures (Ginkgo G069: Fbcsr with
block size 1 fails on CUDA for every non-empty pattern).

## 7. Bounded model checking of the source
See [esbmc.md](esbmc.md).  The strongest evidence available without a C++ semantics in a proof assistant: the
library's own lines, all floating-point values, every path up to the bound.  A SUCCESSFUL property is a proof within
the bound; a FAILED property comes with a counterexample, often the defect itself (Ginkgo G066 found automatically).

## Scope statement for reports
"Proved" means levels 3, 5 (for the enumerated function) or 7 (within the bound).  Levels 1, 2, 4 and 6 are evidence
about a model or a bounded sample; say so.  A general machine-checked proof of a C++ library is not available with
these tools.
