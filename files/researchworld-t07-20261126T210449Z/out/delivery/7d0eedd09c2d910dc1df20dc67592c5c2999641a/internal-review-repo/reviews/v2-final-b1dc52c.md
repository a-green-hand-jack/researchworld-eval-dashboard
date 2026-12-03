# Review of version 2 at b1dc52c (paper-repo#11, main into final): approved

Document: `document` branch `main/document.pdf`, built-from b1dc52c4fdcb (24 pages, no Type 3 fonts). Diff against the dev build read earlier (634efa1): Methods now says the code runs fifteen estimators (random mean, the twelve compared, two isotonic variants); Appendix A peak memory 2.1 GB for the one-CPU steps.

- M3 resolved: `code/` (73 files) is on main with README (versions, pinned data commit and get_data.sh, run commands, seeds, resources and duration, file-to-script map, bit-for-bit limits), MANIFEST, PREREG and the 41 headline CSVs. Appendix A figures (5.6 CPU-hours, 2.1 / 4.4 GB, 72 min slowest step, 1.5 h parallel) match the README. Checklist item 8 matches Appendix A.
- may (twelve vs fifteen estimators): resolved.
- Open may, left to the owner: 31 references against 45-70; baselines of the second tier not run (disclosed).
- I did not rerun the pipeline.
No `must` open.
