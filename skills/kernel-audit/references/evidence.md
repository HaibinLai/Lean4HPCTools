# What each kind of evidence means

State the matching meaning where each kind first appears in a report.

| Evidence | Meaning |
|---|---|
| Lean theorem (`lean-check.sh` PASS) | The stated property of the *transcribed* code holds for every input satisfying the hypotheses; no `sorry`, axioms only propext / Classical.choice / Quot.sound. It is about the model; the instance theorem plus the GPU row tie the model to the code. |
| Instance theorem | Lean computed the model on the concrete input the GPU run used and got the same number. |
| Bounded search (`#guard`) | Every input up to the stated bound was tried; the build fails if the result changes. |
| Mutations DETECTED | Plausible changes of the transcription each break some theorem or guard, so the properties depend on the code as written. It does not show the mutated statements are false. |
| UNCOVERED | No mutation breaks that theorem's proof (typically a corollary). |
| gpu-confirmed | A probe run on the real library shows the defect; the CSV row and its control row are cited. |
| Patch verified | The same cases pass when a fixed copy of the source is linked ahead of the library. |
| gpu-emulated | Multi-GPU behaviour reproduced with one GPU standing in for several; real multi-GPU timing can differ. |
| cpu-confirmed | Reproduced on the host-side code path without a GPU. |
| cpu-and-gpu-confirmed | Reproduced on a host backend and a device backend of the same library. |
| Repaired-logic theorem | The fixed logic meets its specification for every input (see verification-ladder.md). |
| Conformance | The Lean model definitions, executed, agree with the compiled library on every generated input. |
| Exhaustive | The compiled function was compared with a specification on its entire finite input domain. |
| Bounded proof (ESBMC) | The library's own lines, copied verbatim, satisfy the property for all values within the unwinding bound; the stand-in types are trusted. |
| reading-only | Established by reading the code; not run (e.g. needs an allocation failure on a shared GPU). |
| not-reproduced | Predicted by reading, but the run did not show it; excluded from statistics. |
| UNAVAILABLE | A tool could not run; nothing was checked. |
