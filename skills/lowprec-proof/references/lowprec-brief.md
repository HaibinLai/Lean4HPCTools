# Low-precision modelling brief

Core Lean 4, no Mathlib.  Worked examples (public, FM4HPC `lean/OptimiKahan/`): `Kahan.lean` (bf16 Kahan),
`OzSlice.lean` / `OzRecombine.lean` (OzBLAS slicing and FP64 recombination), `OzimmuAuto.lean` (ozIMMU mantissa-loss
counter), `Gemmul8Range.lean` (CRT range), `AdpEsc.lean` / `CublasEsc.lean` (cuBLAS FP64 emulation ESC estimate),
`MaxFold.lean` (NaN-dropping maxima), `IrsContract.lean` (IR convergence contract, scaling oracle, sound post-check).

## 1. Floating point as integers

- Fix the exponent range of interest and measure every value in units of the smallest quantum: a value is an `Int`.
- Representable with a p-bit significand: `Rep p z := ∃ m e : Nat, z.natAbs = m * 2 ^ e ∧ m < 2 ^ p`.
  bf16 = `Rep 8`, fp16 = `Rep 11`, fp32 = `Rep 24`, fp64 = `Rep 53` (no exponent upper bound: overflow is a separate
  hypothesis).
- Rounding as a specification, not an algorithm: `rd z` is representable and no representable value is strictly
  closer (`rdNear p`).  Theorems proved for *any* such `rd` hold for every tie-breaking rule.  Instantiate a concrete
  lattice only for finite facts (`gap_2pow20`, `fast2sum_bf16`).
- Exact rationals (`Rat` in core) for contracts with norms and tolerances (`IrsContract.lean`).
- NaN and Inf as extra constructors (`inductive V | fin (q : Int) | nan`) with IEEE comparison semantics: every
  comparison with NaN is false.

## 2. Contract shapes that recur

| Claim | Shape | Example |
|---|---|---|
| slice exactness | the computed piece is `q·n` with `|n| ≤ 2^s`, and the residual is exact | `OzSlice.slice_lemma` |
| exact accumulation | `K · 4^s ≤ 2^24` ⇒ every partial sum of slice products is an exact FP32 integer | `SliceExact.accumulation_exact` |
| largest admissible width | `IsMaxS K s` and the special case it forces | `k1_needs_special_case` |
| reconstruction range | symmetric CRT range: `P ∣ c − c'`, `2|c|, 2|c'| ≤ P − 1` ⇒ `c = c'` | `Gemmul8Range.crt_exact` |
| estimator soundness | the coarsened estimate is `≤` the true maximum exponent iff a sentinel condition holds | `AdpEsc.sentinel_iff` |
| componentwise error bound | `|Σ ab − Σ âb̂| · 2^t ≤ 2k Σ|a||b|` under truncation to m bits | `AdpEsc.adp_sound`, `OzimmuAuto.dot_bound` |
| conservation law | `V' = V + u − δ + η` per step, summed over N steps | `Kahan.run_value` |
| stagnation | plain low-precision accumulation drops every update below half a gap | `Kahan.naive_stagnates` |
| scale invariance | `rnd (2^k q) = 2^k · rnd q`; a well-typed program commutes with power-of-two scaling | `IrsContract.eval_scale` |
| acceptance test | `!(r > tol)` accepts NaN; only `r < tol` with a NaN-propagating max rejects all NaN inputs | `MaxFold.detects_iff` |

## 3. Finding the defect

The proof of the positive contract tells you exactly which hypotheses it needs.  For each hypothesis ask: does the
code establish it, for every input the library accepts?
- an **average** used where the bound needs the **maximum** (`OzimmuAuto.avg_not_max`: one entry can lose everything);
- a **precondition never enforced** (Kahan's Fast2Sum needs |c| ≤ |w|; `Kahan.eta_bound_violation` bounds the damage);
- a **fitted constant** that is safe only on one side of a threshold (`AdpEsc.fp64_sentinel_ok`);
- an **"obvious fix" that is unsafe** (`AdpEsc.skip_zero_unsafe`) — prove the fix you propose;
- a **degenerate size** (K = 1 widens the slice past FP16).
Then prove the counterexample as a theorem with concrete values, and measure its effect on the real kernel.

## 4. Header of every model

```
PROVED (no sorry; axioms printed by lean-check.sh):
* <theorem> : <statement in the kernel's terms>
NOT PROVED / empirical:
* <what the model abstracts: exponent range, accumulation order, hardware rounding, the link to the real code>
* <what was measured instead, and where the data is>
```

## 5. Proof tips

- Bounds on sums: structural induction on the list with `Int.natAbs_add_le`, `Int.natAbs_mul`, `Nat.mul_le_mul`.
- Powers: rewrite `4 ^ s = 2 ^ s * 2 ^ s` via `Nat.mul_pow`; keep exponents symbolic and use `Nat.pow_le_pow_right`.
- Divisibility and CRT: `Nat.Coprime`, `Nat.Coprime.mul_dvd_of_dvd_of_dvd`, induction over the moduli list.
- Avoid `native_decide`; for finite exhaustive facts over a small format use `decide` on a reduced instance and say
  the full instance was checked numerically.
