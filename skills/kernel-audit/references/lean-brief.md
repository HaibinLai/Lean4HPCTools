# Lean modelling brief (defect models)

You are modelling one defect found by reading a numerical library.  Your task names the source lines, the public
routine, the mechanism and the triggering input.  Write `Model/<Name>.lean` and `Model/<Name>.mutations` in the Lake
project and nothing else.  Core Lean 4 only (no Mathlib): defect arithmetic is integers, Gaussian integers, small
state machines and lists, which `omega`, `decide`, `simp` and `Int.mul_eq_zero` handle.

## Shape of a model

1. **Header comment**: source files with line ranges, the library version or commit, the public routines, the
   finding id if one exists, and every assumption (block sizes, hardware limits, what is abstracted away).
2. **Transcription**: definitions that follow the code — same constants, same integer division and `%`, same order of
   operations, same branch structure.  Keep the bug.  Name definitions after the code (`covered`, `gridY`,
   `syr2kCode`) and cite `file:line` in doc comments.  If a fixed version is useful, add it as a second definition
   (`middleFixed`), never as a flag on the first.
3. **Property**: what the caller relies on, as a decidable `Prop` (`AllCovered S m`, `Contract o`).
4. **Bounded search**: a list filter over small inputs plus `#guard`, which fails the build if the search result
   changes (`#guard badSizes 4 20 = [4, 8, 12, 16, 20]`).  Scale constants down for the search when the real ones are
   huge, and say so.
5. **General theorem**: preferably an `iff` that says exactly when the defect occurs
   (`all_covered_iff : AllCovered S m ↔ m % S ≠ 0`), or a contract that the fixed version satisfies for all inputs
   (`fixed_contract`).  Put hypotheses as binders; keep helper lemmas `private`.
6. **Instance theorem** proved by `decide`, with the numbers the GPU probe prints (`covered superNB 4194240 = 0`,
   `syr2kCode i 1 1 = 0`).  The instance and the GPU row together tie the model to the code.

The four worked examples in `<skill-dir>/examples/lean-template/Model/` cover the common patterns:

| File | Pattern | Proof style |
|---|---|---|
| `GridLimit.lean` | launch configuration: last chunk empty, grid dimension over 65535 | `Nat` division lemmas, `omega` |
| `ComplexConj.lean` | complex conventions: conj in the wrong place | Gaussian integers, `Int.mul_eq_zero`, bounded search over small values |
| `StatusFlow.lean` | status lost between layers; fixed version satisfies the contract | inductive steps, `decide` per case |
| `SliceExact.lean` | low-precision accumulation bound (emulation exactness) | structural induction on lists |

## Proof tips (Lean 4.36 core)

- `omega` treats products of variables as atoms, so normalise `a * b` vs `b * a` with `Nat.mul_comm` first.
- Ceil division: rewrite `S*q + r + S - 1` as `(r - 1) + S*(q + 1)` and use `Nat.add_mul_div_left`,
  `Nat.div_eq_of_lt` (see `ceil_div` in GridLimit).
- Name quotient and remainder: `have := Nat.div_add_mod m S; generalize m / S = q at this`.
- Complex equalities: `cases` the structures, `simp only [Cpx.mul, Cpx.mk.injEq]`, then reduce to `x * y = 0` and use
  `Int.mul_eq_zero`.
- Do not use `native_decide` (it adds `Lean.ofReduceBool`), `sorry` or `axiom`; `lean-check.sh` fails on all three.
  `decide` on concrete numbers up to a few million is fine when the definitions are simple arithmetic.
- Watch elaboration of numerals in lists: annotate `(i : Nat)` when `List.range` feeds an `Int` field.

## Mutations

List 2–4 plausible code changes in `<Name>.mutations` (format in the file header of the template): the fix itself,
an off-by-one, a swapped operand, a wrong constant.  `mutate.py` must report every one as DETECTED.  A mutation that
breaks a `def` is INVALID (it tests the transcription, not a property): rewrite it.  An UNCOVERED theorem is usually a
corollary of another theorem; mention it in the report.

## Report

The two commands and their final lines, the theorem names with one sentence each in the code's terms, the
assumptions, and the instance values that the GPU run should reproduce.
