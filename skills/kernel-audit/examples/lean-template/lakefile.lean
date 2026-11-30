import Lake
open Lake DSL

-- One Lake project holds every model of a target library.  Core Lean only (no Mathlib):
-- the defect models are integer, Gaussian-integer and status arithmetic, which omega / decide / simp handle.
package «hpcmodels» where

@[default_target]
lean_lib Model where
  globs := #[.submodules `Model]
