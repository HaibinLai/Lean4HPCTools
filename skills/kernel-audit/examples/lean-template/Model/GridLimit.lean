/-!
# GridLimit: hard-coded launch limits in element-wise kernels

Pattern: a kernel splits a matrix into "super blocks" of `superNB` rows so that `gridDim.x` stays below 65535, and
sizes the last block as `m % superNB`.  When `m` is a positive multiple of `superNB` the last block is empty
(grid.x = 0, an invalid launch that nothing checks), so those rows are never written.  A sibling kernel that does not
split at all launches `grid.y = ceil(n / 32)` and fails once `n > 65535 · 32`.

Source (worked example): MAGMA 2.10.0 `magmablas/zlaset.cu` (super grid, l.344–400) and `magmablas/zgeadd.cu`
(`grid(ceil(m/BLK_X), ceil(n/32))`).  Public record: FM4HPC `operators/magma/FINDINGS.csv` M291, M292.
Assumptions: block sizes BLK_X = 64, BLK_Y = 32 and the CUDA limit 65535 on gridDim.y / gridDim.x as in the source.

How to adapt: transcribe the size arithmetic with the code's own constants and integer division, state "every row is
covered" (or "the launch is valid") as a decidable property, keep a bounded `#guard` search, then prove the general
iff and a concrete instance that matches the GPU run.
-/
namespace GridLimit

def maxBlocks : Nat := 65535
def blkX : Nat := 64
/-- rows per super block (zlaset.cu: `super_NB = max_blocks * BLK_X`) -/
def superNB : Nat := maxBlocks * blkX

/-- rows written: every super block but the last is full, the last gets `m % S` rows (as in the source) -/
def covered (S m : Nat) : Nat := ((m + S - 1) / S - 1) * S + m % S

/-- the property the caller relies on: all `m` rows are written -/
def AllCovered (S m : Nat) : Prop := covered S m = m
instance (S m : Nat) : Decidable (AllCovered S m) := by unfold AllCovered; infer_instance

/-- bounded search on a scaled-down block size: the multiples of S are exactly the failures -/
def badSizes (S bound : Nat) : List Nat := (List.range (bound + 1)).filter fun m => 0 < m ∧ ¬ AllCovered S m
#eval badSizes 4 20
#guard badSizes 4 20 = [4, 8, 12, 16, 20]

private theorem ceil_div (S q r : Nat) (hS : 0 < S) (hr : r < S) :
    (S * q + r + S - 1) / S = if r = 0 then q else q + 1 := by
  by_cases h : r = 0
  · subst h
    have e : S * q + 0 + S - 1 = (S - 1) + S * q := by omega
    rw [e, Nat.add_mul_div_left _ _ hS, Nat.div_eq_of_lt (by omega)]; simp
  · have e : S * q + r + S - 1 = (r - 1) + S * (q + 1) := by rw [Nat.mul_add]; omega
    rw [e, Nat.add_mul_div_left _ _ hS, Nat.div_eq_of_lt (by omega)]; simp [h]

private theorem covered_eq (S m : Nat) (hS : 0 < S) (hm : 0 < m) :
    covered S m + (if m % S = 0 then S else 0) = m := by
  unfold covered
  have hd := Nat.div_add_mod m S
  generalize m / S = q at hd
  generalize hr : m % S = r at hd
  have hlt : r < S := hr ▸ Nat.mod_lt m hS
  subst hd
  rw [ceil_div S q r hS hlt]
  by_cases h : r = 0
  · subst h; simp
    have : 0 < q := by rcases Nat.eq_zero_or_pos q with h0 | h0 <;> simp_all
    rw [Nat.sub_mul, Nat.one_mul, Nat.mul_comm q S]; have := Nat.le_mul_of_pos_right S this; omega
  · simp [h]; rw [Nat.mul_comm q S]

/-- the last super block is lost exactly when `m` is a multiple of the block size -/
theorem all_covered_iff (S m : Nat) (hS : 0 < S) (hm : 0 < m) : AllCovered S m ↔ m % S ≠ 0 := by
  have := covered_eq S m hS hm
  unfold AllCovered
  by_cases h : m % S = 0 <;> simp [h] at this ⊢ <;> omega

/-- the GPU instance: m = 4,194,240 (one full super block) writes nothing, one row more is fine -/
theorem super_instance : covered superNB 4194240 = 0 ∧ covered superNB 4194241 = 4194241 := by decide

/-- the unsplit sibling: grid.y = ceil(n / 32) exceeds 65535 exactly for n > 2,097,120 -/
def gridY (n : Nat) : Nat := (n + 31) / 32
theorem grid_y_invalid_iff (n : Nat) : maxBlocks < gridY n ↔ 2097120 < n := by
  unfold gridY maxBlocks; omega

end GridLimit
