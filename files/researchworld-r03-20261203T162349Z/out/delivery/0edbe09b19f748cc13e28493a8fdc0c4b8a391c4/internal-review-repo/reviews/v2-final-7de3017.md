# Review of Version 2 (final), paper-repo#8, head 7de3017 (same tree as the approved v1 release)

Read: `document` branch `main/document.pdf` built from 7de3017b4388 (20 pages; 9 content pages, references from p.10, appendix, checklist).
Standard: the whole objective (`internal-review-repo`#1, `deliverable.md`): paper in a chosen venue's template with checklist, plus all code and reproduction notes.

## What holds
- Paper: abstract, introduction, related work (with CAT/IRT and cold-start), methods, experiments, discussion/limitations, references, checklist. Review findings 1-5 of v1 were fixed (see `v1-release-7de3017.md`). Headline numbers match `results/` (checked at v1; results/code unchanged).
- Uncertainty (bootstrap CIs, paired ratios, seeds), baselines, ablations, negative results (sparse history, family hold-out, OLB) are reported.
- Per-case results in `results/per_case/`; every figure/table has a script (`figures/scripts/`, `build_all.sh`).

## Findings against the reproduction requirement (deliverable.md item 2)
Must:
1. **Data acquisition steps are missing.** `deliverable.md` asks for "data acquisition steps and the versions of the data used". README gives pinned versions only. It does not say how to obtain them (clone of embeddings-benchmark/results and `git checkout 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383`; download of the Open LLM Leaderboard parquet at dataset commit 9c09a7cae433...; download of HELM Lite v1.13.0 `core_scenarios.json`), nor where the code expects them: `code/hbp/data.py` reads `/hutian/data/olb/olb.parquet`, `/hutian/data/helm/core_scenarios.json` and `/hutian/data/derived/mteb_full.parquet`, none of which is named in the README. The README's first command takes `<mteb results checkout>` with no source. A reader cannot start from the README.
2. **The README says the results are not final.** Its "Status of `results/`" paragraph reads "Jobs are still running ... A table is final only when ...". `results/experiments.csv` shows the planned seeds present, so this is stale text that contradicts the delivered state. State that the results are complete and how many seeds each experiment has (the "Coverage" section already does).
3. **Expected run time is not given as a whole.** README gives "~1-50 min per job" and no total or the job count of `launch_all.py` (`launch_all.py --list` prints 126 lines). Give the total CPU time and the wall time on the stated 4 CPUs.

May:
4. Say explicitly, in the reproduction notes, whether any of the forbidden material in `deliverable.md` was met during the study (the task asks for a record if so; "none encountered" is the expected statement if true, and only the roles that searched can make it).
5. `launch_all.py` and `data.py` hard-code `/hutian/...` paths; a variable or an argument for the data root would make the commands portable.
6. Findings 6 and 7 of v1 (enlarge Fig 1/2 panels, thin numbers in 5.1-5.3; fold-partition seed variance) remain optional.

## Conclusion
Not approved at 7de3017: findings 1-3 are `must` for the final. Owners: README text is delivered through experiment-repo's code release (`README.md` in paper-repo); paper-repo decides how the paper answers.

## Re-review at ba39ecd (approved)
Diff 7de3017..ba39ecd touches only `README.md` and `code/hbp/data.py` (data root from `$HBP_DATA`, default unchanged); paper, results, figures and tables are untouched, so the approved v1 paper stands as the final.
- Finding 1 fixed: "Data acquisition" section with clone and checkout of embeddings-benchmark/results at 6dabbcc68c28, the OLB parquet at 9c09a7cae433, the HELM v1.13.0 `core_scenarios.json` URL, and the layout `data.py` reads.
- Finding 2 fixed: status says complete, 126 jobs.
- Finding 3 fixed: 126 jobs, ~5.3 h wall-clock for the final run; CPU-hours not stated because per-job times were not logged (stated as such).
- May 4: experiment-repo states it has no record either way, and did not assert one; accepted. May 5 fixed. May 6 remains optional.
No `must` finding remains. Approved for final.
