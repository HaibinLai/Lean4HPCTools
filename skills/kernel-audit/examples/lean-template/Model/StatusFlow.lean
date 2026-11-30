/-!
# StatusFlow: an error status lost between layers

Pattern: a driver calls a step that can fail, ignores its return value or lets a later successful call overwrite
`info`, and returns success with a wrong result.  The model is a small state machine over (info, data valid); the
defect theorem shows a reachable "info = 0 but data invalid" state, and the fix theorem proves the contract
"info = 0 → data valid" for every input.  Writing both is the usual shape of a status-plumbing model.

Source (worked example): MAGMA 2.10.0 `src/zbulge_applyQ_v2.cpp` l.120–122 returns MAGMA_ERR_ALLOCATION without
setting `*info`; `src/zbulge_back.cpp` l.220–227 ignores the return value and returns MAGMA_SUCCESS; the eigensolver
then continues with eigenvectors that never received Q2.  Public record: FM4HPC FINDINGS M315 (and M150).
-/
namespace StatusFlow

/-- outcome of the inner step: success, or an allocation failure reported only through the return value -/
inductive Step | ok | allocFail
deriving DecidableEq, Repr

structure Out where
  info : Int
  valid : Bool
deriving DecidableEq, Repr

/-- inner routine: on failure returns an error code, leaves info untouched (0) and skips the work -/
def inner (s : Step) : Int × Out := match s with
  | .ok => (0, ⟨0, true⟩)
  | .allocFail => (-112, ⟨0, false⟩)

/-- the middle layer as written: drops the return value -/
def middleCode (s : Step) : Out := (inner s).2
/-- the middle layer fixed: copies a nonzero return value into info -/
def middleFixed (s : Step) : Out := let (r, o) := inner s; if r ≠ 0 then { o with info := r } else o

/-- the contract callers rely on: info = 0 means the result is valid -/
def Contract (o : Out) : Prop := o.info = 0 → o.valid = true
instance (o : Out) : Decidable (Contract o) := by unfold Contract; infer_instance

theorem code_breaks_contract : ¬ Contract (middleCode .allocFail) := by decide
theorem fixed_contract (s : Step) : Contract (middleFixed s) := by cases s <;> decide

#guard [Step.ok, Step.allocFail].filter (fun s => ¬ Contract (middleCode s)) = [Step.allocFail]

end StatusFlow
