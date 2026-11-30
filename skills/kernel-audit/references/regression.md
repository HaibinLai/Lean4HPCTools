# Patch, rebuild, regress

After a root cause is found, show the fix and show that nothing else changed.

1. Write the patch as a unified diff in the audit repository (no host names in public repositories);
   keep the original files next to the patched ones on the build host (`*.orig`) so the build can be restored.
2. Rebuild incrementally (only the changed objects); on a shared machine run the build at low priority.
3. Re-run the cases that failed: they must pass, and the control rows must stay the same.
4. Re-run the *full* case list of every round on the patched build, on every backend, and compare with the unpatched
   run: `python3 <skill-dir>/scripts/regr_compare.py cases.txt before.csv after.csv`.  Every changed row needs an
   explanation: fixed by the patch, a probe fix, a crash now recorded with its exit code, documented randomness
   (random default subspaces), last-digit differences from atomic reductions.
5. An unexplained change is a lead.  In Ginkgo it was flexible GMRES giving different results on identical input,
   which led to G068 (uninitialised preconditioner output); after the third patch, a second full regression showed
   that part of an earlier measurement (G031) had included G068, and the record was corrected.
6. Record the patches, the rebuild script, both regression CSVs and the comparison in `results/regression/TRIAGE.md`.
