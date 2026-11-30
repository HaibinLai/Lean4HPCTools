/-!
# ComplexConj: a wrong conjugate in a complex-precision kernel

Pattern: complex code generated from a real template (or copied from the Hermitian sibling) conjugates where the
contract does not, or does not where it should.  Real precisions are unaffected because conj is the identity there, so
the defect survives every s/d test.  Gaussian integers are enough to model it: the bug needs only one product.

Source (worked example): MAGMA 2.10.0 `magmablas/zher2k.cpp` l.97–173, `magmablas_zsyr2k` calls
`magmablas_zherk_internal(..., MAGMA_Z_CONJ(alpha), dB, ..., dA, ...)` for the second term, so it computes
α·A·Bᵀ + conj(α)·B·Aᵀ instead of SYR2K α·A·Bᵀ + α·B·Aᵀ.  `magmablas/zlarf.cu` l.48 forms C − conj(τ)·v·(vᴴC) = HᴴC
while its documentation promises H·C.  Public record: FM4HPC FINDINGS M306, M312.
-/
namespace ComplexConj

structure Cpx where
  re : Int
  im : Int
deriving DecidableEq, Repr

def Cpx.add (a b : Cpx) : Cpx := ⟨a.re + b.re, a.im + b.im⟩
def Cpx.mul (a b : Cpx) : Cpx := ⟨a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re⟩
def Cpx.conj (a : Cpx) : Cpx := ⟨a.re, -a.im⟩

/-- the core fact: conj(a)·w = a·w only for real a or w = 0 -/
theorem conj_mul_eq_iff (a w : Cpx) : Cpx.mul a.conj w = Cpx.mul a w ↔ a.im = 0 ∨ (w.re = 0 ∧ w.im = 0) := by
  cases a with | mk ar ai => cases w with | mk wr wi =>
  simp only [Cpx.mul, Cpx.conj, Cpx.mk.injEq]
  have e1 : ar * wr - -ai * wi = ar * wr - ai * wi ↔ ai * wi = 0 := by rw [Int.neg_mul]; omega
  have e2 : ar * wi + -ai * wr = ar * wi + ai * wr ↔ ai * wr = 0 := by rw [Int.neg_mul]; omega
  rw [e1, e2, Int.mul_eq_zero, Int.mul_eq_zero]
  constructor
  · rintro ⟨h1 | h1, h2 | h2⟩ <;> simp_all
  · rintro (h | ⟨h1, h2⟩) <;> simp_all

/-- one element of C from the two products t1 = (A Bᵀ)ij and t2 = (B Aᵀ)ij (β = 0) -/
def syr2kBlas (α t1 t2 : Cpx) : Cpx := Cpx.add (Cpx.mul α t1) (Cpx.mul α t2)
/-- what the code computes (zher2k.cpp: the second call gets MAGMA_Z_CONJ(alpha)) -/
def syr2kCode (α t1 t2 : Cpx) : Cpx := Cpx.add (Cpx.mul α t1) (Cpx.mul α.conj t2)

theorem syr2k_code_eq_iff (α t1 t2 : Cpx) :
    syr2kCode α t1 t2 = syr2kBlas α t1 t2 ↔ α.im = 0 ∨ (t2.re = 0 ∧ t2.im = 0) := by
  rw [← conj_mul_eq_iff]
  simp only [syr2kCode, syr2kBlas, Cpx.add]
  constructor
  · intro h; cases h1 : Cpx.mul α.conj t2; cases h2 : Cpx.mul α t2; rw [h1, h2] at h; simp at h; simp; omega
  · intro h; rw [h]

/-- bounded search over small Gaussian integers: every mismatch has Im α ≠ 0 -/
def small : List Cpx :=
  (List.range 5).flatMap fun (i : Nat) => (List.range 5).map fun (j : Nat) => ({ re := (i : Int) - 2, im := (j : Int) - 2 } : Cpx)
def mismatches : List (Cpx × Cpx) :=
  (small.flatMap fun α => small.map fun t => (α, t)).filter fun (α, t) => syr2kCode α t t ≠ syr2kBlas α t t
#guard mismatches.all fun (α, _) => α.im ≠ 0
#guard mismatches.length > 0

/-- the GPU instance: n = k = 1, A = B = 1, α = i gives 0 instead of 2i -/
theorem syr2k_instance : syr2kCode ⟨0, 1⟩ ⟨1, 0⟩ ⟨1, 0⟩ = ⟨0, 0⟩ ∧ syr2kBlas ⟨0, 1⟩ ⟨1, 0⟩ ⟨1, 0⟩ = ⟨0, 2⟩ := by
  decide

end ComplexConj
