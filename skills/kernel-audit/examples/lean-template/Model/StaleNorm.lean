/-!
# StaleNorm: a stopping test that uses the norm from before the last update

Pattern (Krylov solvers with a final correction step, e.g. IDR's omega step): the residual norm is computed, then the
residual is updated once more (r ← r − ω t), and the next convergence check is given the norm computed *before* the
update.  When ω is enlarged by a safeguard (κ / |ρ| with |ρ| < κ), the updated residual can be larger than the norm
the test saw, so the solver reports convergence with a residual above the tolerance.

Source (worked example): Ginkgo 796a388 `core/solver/idr.cpp` (norm at l.292 before `residual->add_scaled(omega, t)`),
FM4HPC `operators/ginkgo/FINDINGS.csv` G033; measured 25 of 180 runs above tolerance, up to 1.2x (bound √(1+κ²)).
Assumptions: squared norms are natural numbers in a common unit; |ρ| and κ are integers in hundredths.

PROVED: fixed_sound, code_unsound_iff, growth_gt_iff, observed_instance.
NOT PROVED / empirical: that the solver's ω takes the safeguarded value on the measured runs (measured: 25 / 180).
-/
namespace StaleNorm

/-- squared residual norms before and after the final update of one outer iteration -/
structure Step where
  before : Nat
  after : Nat

/-- the code's test: the norm computed before the update -/
def stopCode (tol2 : Nat) (s : Step) : Bool := decide (s.before ≤ tol2)
/-- the fix: the norm of the residual that is actually returned -/
def stopFixed (tol2 : Nat) (s : Step) : Bool := decide (s.after ≤ tol2)

/-- the fixed test is sound: stopping implies the returned residual meets the tolerance -/
theorem fixed_sound (tol2 : Nat) (s : Step) (h : stopFixed tol2 s = true) : s.after ≤ tol2 := by
  simpa [stopFixed] using h

/-- exactly when the code's test is unsound: the old norm is within tolerance, the returned one is not -/
theorem code_unsound_iff (tol2 : Nat) (s : Step) :
    (stopCode tol2 s = true ∧ ¬ s.after ≤ tol2) ↔ (s.before ≤ tol2 ∧ tol2 < s.after) := by
  simp [stopCode]

/-- ‖r − ωt‖² / ‖r‖² = 1 + κ² − 2κ|ρ| for the safeguarded ω, in units of 10⁻⁴ with κ = 0.70: 14900 − 140·ρ -/
def growth (rho : Nat) : Nat := 14900 - 140 * rho

/-- the update increases the residual exactly when |ρ| < κ/2 = 0.35 (for |ρ| < κ = 0.70, the safeguard range) -/
theorem growth_gt_iff (rho : Nat) (h : rho < 70) : 10000 < growth rho ↔ rho < 35 := by
  simp only [growth]; omega

#guard (List.range 70).all (fun r => (decide (10000 < growth r)) == decide (r < 35))

/-- |ρ| = 0.10: the squared norm grows by 1.35; at the boundary the test passes and the result is above tolerance -/
theorem observed_instance :
    growth 10 = 13500 ∧ stopCode 10000 ⟨10000, 13500⟩ = true ∧ stopFixed 10000 ⟨10000, 13500⟩ = false := by decide

end StaleNorm
