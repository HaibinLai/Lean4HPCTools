/-!
# NanFold: running maxima that drop NaN, and acceptance tests that let it through

Pattern (mixed-precision iterative refinement): the backward error or a column norm is a running maximum, then an
acceptance test compares it with a tolerance.  IEEE comparisons with NaN are false, so `s > v ? s : v` keeps a NaN
only when it is the last entry, and a test written `!(r > tol)` accepts a NaN residual.

Source (worked example): SuperLU `SUPERLU_MAX(s, v) = (s > v) ? s : v` (`SRC/slu_util.h`), LAPACK-style
`IF (RNRM .GT. XNRM*CTE)` rejection tests.  Full model: FM4HPC `lean/OptimiKahan/MaxFold.lean`.
Assumptions: values are integers plus one NaN; infinities are not modelled.
-/
namespace NanFold

inductive V | fin (q : Int) | nan
deriving DecidableEq, Repr

def V.isNaN : V → Bool | .nan => true | .fin _ => false
/-- IEEE `>`: false whenever either side is NaN -/
def gt : V → V → Bool | .fin a, .fin b => decide (a > b) | _, _ => false

/-- SUPERLU_MAX(s, v) = (s > v) ? s : v -/
def smax (s v : V) : V := if gt s v then s else v
/-- the fix: propagate NaN -/
def nmax (s v : V) : V := if s.isNaN || v.isNaN then .nan else smax s v

/-- the code's acceptance test `!(r > tol)` and the safe form `r < tol` -/
def acceptCode (r tol : V) : Bool := !(gt r tol)
def acceptSafe (r tol : V) : Bool := gt tol r

/-- the SuperLU fold is NaN exactly when the last entry is NaN -/
theorem smax_isNaN (s v : V) : (smax s v).isNaN = v.isNaN := by
  cases s with
  | nan => rfl
  | fin a => cases v with
    | nan => rfl
    | fin b => unfold smax; split <;> rfl

theorem smax_fold_last (s : V) (xs : List V) (x : V) : ((xs ++ [x]).foldl smax s).isNaN = x.isNaN := by
  simp [List.foldl_append, smax_isNaN]

/-- a NaN followed by a finite entry disappears -/
theorem nan_dropped : ([V.nan, V.fin 1].foldl smax (.fin 0)).isNaN = false := by decide

/-- the propagating fold keeps it -/
theorem nmax_keeps : ([V.nan, V.fin 1].foldl nmax (.fin 0)).isNaN = true := by decide

theorem code_accepts_nan (tol : V) : acceptCode .nan tol = true := by cases tol <;> rfl
theorem safe_rejects_nan (tol : V) : acceptSafe .nan tol = false := by cases tol <;> rfl

#guard [V.nan, .fin 3, .fin 2].foldl smax (.fin 0) = .fin 3

end NanFold
