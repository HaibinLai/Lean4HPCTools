/-!
# SliceExact: when emulated high-precision products are exact in low precision

Pattern (Ozaki-scheme GEMM emulation): each operand is split into integer slices of at most `s` bits; slice products
are accumulated in a low-precision accumulator with a 24-bit significand (FP32).  The emulation is exact only if
every partial sum stays below 2^24: with K terms of absolute value ≤ 2^s · 2^s that needs K · 4^s ≤ 2^24.
This file proves that bound for every K and s, and shows why a library must special-case K = 1: the largest s with
K · 4^s ≤ 2^24 is 12 for K = 1, one bit more than FP16's 11-bit significand can hold.

Source (worked example): OzBLAS `cuozblasSplitCKernel` and its `dim_ = (dim == 1) ? 2 : dim` special case
(see FM4HPC `lean/OptimiKahan/OzSlice.lean` for the full model with rounding).  Assumptions: slices are integers
(the scaling by powers of two is exact), and the accumulator is exact for integers of magnitude ≤ 2^24.
-/
namespace SliceExact

def dot : List (Int × Int) → Int
  | [] => 0
  | (a, b) :: t => a * b + dot t

/-- every slice fits in s bits -/
def Fits (s : Nat) (l : List (Int × Int)) : Prop := ∀ p ∈ l, p.1.natAbs ≤ 2 ^ s ∧ p.2.natAbs ≤ 2 ^ s

private theorem natAbs_mul_le (a b : Int) (s : Nat) (ha : a.natAbs ≤ 2 ^ s) (hb : b.natAbs ≤ 2 ^ s) :
    (a * b).natAbs ≤ 4 ^ s := by
  rw [Int.natAbs_mul, show (4 : Nat) ^ s = 2 ^ s * 2 ^ s by rw [← Nat.mul_pow]]
  exact Nat.mul_le_mul ha hb

/-- |Σ a_i b_i| ≤ K · 4^s for K slice pairs that fit in s bits -/
theorem dot_bound (s : Nat) : ∀ l : List (Int × Int), Fits s l → (dot l).natAbs ≤ l.length * 4 ^ s
  | [], _ => by simp [dot]
  | (a, b) :: t, h => by
    have hab := h (a, b) (by simp)
    have ht := dot_bound s t (fun p hp => h p (by simp [hp]))
    have hm := natAbs_mul_le a b s hab.1 hab.2
    simp only [dot, List.length_cons]
    have := Int.natAbs_add_le (a * b) (dot t)
    rw [Nat.add_mul, Nat.one_mul]; omega

/-- so the accumulation is exact (every partial sum is an integer of magnitude ≤ 2^24) when K · 4^s ≤ 2^24 -/
theorem accumulation_exact (s : Nat) (l : List (Int × Int)) (h : Fits s l) (hK : l.length * 4 ^ s ≤ 2 ^ 24) :
    (dot l).natAbs ≤ 2 ^ 24 :=
  Nat.le_trans (dot_bound s l h) hK

/-- the slice width a library picks: the largest s with K · 4^s ≤ 2^24 -/
def IsMaxS (K s : Nat) : Prop := K * 4 ^ s ≤ 2 ^ 24 ∧ 2 ^ 24 < K * 4 ^ (s + 1)
instance (K s : Nat) : Decidable (IsMaxS K s) := by unfold IsMaxS; infer_instance

/-- K = 1 allows s = 12, which FP16 (11-bit significand) cannot store; K = 2 gives s = 11 -/
theorem k1_needs_special_case : IsMaxS 1 12 ∧ IsMaxS 2 11 ∧ 11 < 12 := by decide

#guard (List.range 16).filter (fun s => decide (IsMaxS 1 s)) = [12]
#guard (List.range 16).filter (fun s => decide (IsMaxS 2 s)) = [11]
#guard (List.range 16).filter (fun s => decide (IsMaxS 256 s)) = [8]

end SliceExact
