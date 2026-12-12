# Reproduction protocol

## Environment and execution

Tested with CPython 3.11.2 on Linux x86-64; `requirements.txt` pins the versions directly imported by code (NumPy 2.4.6; SciPy 1.17.1; PyArrow 26.0.0; pandas 3.0.6; Matplotlib 3.11.2). Use `OPENBLAS_NUM_THREADS=1`. The source cache is ignored by Git. From the delivery root:

```sh
# In a Git clone only; downloads the committed result tables, not source data.
git lfs pull
# Remaining commands also work in the unpacked release or supplemental ZIP.
python -m audit.sources
python -m audit.sources --offline
python -m unittest -v audit.test_solvers
python -m audit.verify                           # checks the delivered results
python -m audit.run --out output/reproduced
python -m audit.verify --results output/reproduced
python -m audit.render --results output/reproduced --out output/generated
python -m audit.verify --results output/reproduced --source-order  # also recount panel discordances from cache
```

The first data command is the only network step after installing dependencies. It downloads from the source URLs in `data/sources.json`, with certificate verification, and rejects any file with a wrong SHA-256. It checks the bytes on both download and local reuse, verifies source shape, score ranges and two native means, and errors rather than silently imputing. Add `--cache PATH` consistently to `audit.sources` and `audit.run` to use a different cache. The census and menu run are independent: `python -m audit.run --census-only` and `python -m audit.run --menu-only` can write to one output folder in parallel. The audit uses no secrets, test-item files, training, GPUs or paid APIs. Use `diff -r paper/generated output/generated` to check figure/table generation in the pinned environment; binary PDFs can differ across font installations even if their curve data agree. Tables and the macros in `numbers.tex` provide the numerical cross-check. [Run timings and failures](RUNS.md) are listed separately.

## Data, permissions and scope

| Source | Snapshot | Used bytes | SHA-256 |
|---|---|---|---|
| [Stanford CRFM HELM MMLU release metadata](https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/summary.json) | v1.13.0, 2025-01-10 | `helm_summary.json` | `d4eb487e79bcdd7329bdcb10f5116364c2501842fe5e58da6e0bd717f90ee71e` |
| [Stanford CRFM HELM MMLU release accuracy table](https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/groups/json/mmlu_subjects_accuracy.json) | v1.13.0, 2025-01-10 | `helm_mmlu.json` | `52aab598045fb2678d5328dc00be919dd1855bea7b1cd050bde17bc04f43976b` |
| [Hugging Face Open LLM Leaderboard contents](https://huggingface.co/datasets/open-llm-leaderboard/contents/tree/9c09a7cae43334062a82cb164f2ef255013dafa2) | `9c09a7cae43334062a82cb164f2ef255013dafa2`, 2025-03-20 | `open_contents.parquet` | `f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5` |

The files were retrieved without accounts on 2026-12-04. The [Open revision API](https://huggingface.co/api/datasets/open-llm-leaderboard/contents/revision/9c09a7cae43334062a82cb164f2ef255013dafa2) confirms the commit, last-modified date, and ungated access. Model names and scores are published evaluation facts used for analysis and reproducibility. We found no standalone license on the cited leaderboard score artifacts or Open dataset card. The HELM code project's Apache-2.0 license and Open's `Hub License` column for individual models do not declare a license for the score tables. Public access is not a license grant. We avoid mirroring the original files, do not distribute the evaluated models or original evaluation items, and make no license declaration for the release. The publication includes derived per-case statistics and selected optimization witnesses. The pinned Open `results` repository was not used: the question here concerns official top-level task scores, for which the displayed and raw columns already provide the resolution needed; re-weighting per-run subtasks would define another leaderboard. The raw HELM run and optional MMLU question corpus were not downloaded.

## Design made executable

- `audit/sources.py`: HELM subject EM ×100, full data from the release's MODEL rows; `MMLU All Subjects` is checked but excluded as a coordinate. Open uses the six displayed columns and all 4,576 `eval_name` rows in the primary census. The `Raw` alternative uses each provided Raw column ×100, not a retraining or a reconstruction of scoring code. Eligible variants: available and unflagged, or one unflagged highest-native-mean entry per `fullname` (evaluation ID tie break).
- `audit/solve.py`: for each aggregator and target, choose the best other entry by the aggregate and a deterministic lexicographic tie break. Optimize with other entries frozen. The objective is average task-score change, not aggregate change for non-mean rules. Equal-point control is the least common gain subject to the identical caps. Minimum support is a separate optimum at the true rival threshold, not the number of coordinates used by a cost-optimal allocation. Infeasibility is explicit; a positive margin takes priority over equality.
- `audit/panels.py`: counts all unordered pairs of Open entries per task. A strict disagreement occurs when their relative ordering is opposite in the displayed and raw metric panels; pairs tied in either panel are excluded from that rate. This is a diagnostic of metric replacement, not a units conversion or a causal attribution of reachability differences to individual tasks.
- `audit/run.py`: primary absolute caps 1, 2, 5, 10, 20, 100 score points; headroom caps 5%, 10%, 20%, 40%, 100%; main victory margin 0.10 points; 0.01 and 0.50 checked at 10 and 100. `front` means within 5 points of the native published mean leader of that roster; `common` excludes any entry that is a sole leader under at least one of the rules. The same mean hurdle diagnostic uses the natural mean's required **increase** over baseline, added to each nonlinear rule's own starting aggregate (not to the leader's score). The paired comparison of published raw and displayed metric panels uses the intersection of `common` flags. The matched-reach comparison selects, for a grid of displayed caps, the smallest raw cap that makes at least that many entries reachable under mean, using the order statistic of minimum raw caps. It also compares median reach on the intersection of reachable mean entries. It aligns counts, not task-level interventions or training costs.
- `audit/run.py` also generates 600 HELM menus of size 57 with replacement (the analytic model treats occurrences independently) and 600 subsets of 45 without replacement. This uses NumPy's default PCG64 generator, seed `460521`, sampling the two panels in that order; `task_menus.jsonl` preserves each actual menu. The second panel avoids the independent-coordinate assumption for repeat subjects. Open uses all six single-task deletions in pinned column order. All menus retain the original roster and retain the full-task cohort flags; caps, rivals and costs are recomputed at 10 and 100 absolute points. Quantile bands are empirical design ranges, not confidence intervals for model capability or hypotheses about populations of benchmarks.
- `audit/test_solvers.py` uses a separate seed `53309` for the numerical oracle comparisons. It checks small problems against all-order linear programs (median), independent linear constraints (mean/tail), a constrained numerical optimizer (geometric), and exhaustive support-subset enumeration for all rules. `audit/verify.py` verifies the complete case archive and its cited witnesses.

## Exactly what generates the display

`python -m audit.render` reads `cases.parquet`, `perturb.parquet`, `design.json`, `metric_panel_order.json`, and `witnesses.jsonl` from `results/`, reads no network data, and emits:

| Paper item | Generated file under `paper/generated/` | `audit/render.py` |
|---|---|---|
| Figure 1, cap and budget reachability | `reach.pdf` | `reach_figure` |
| Figure 2, hurdle and leverage decomposition | `leverage.pdf` | `leverage_figure` |
| Table 1, frontier costs | `front_table.tex` | `summary`, `main` |
| Appendix cap sweep | `cap_table.tex` | `main` |
| Appendix paired ceiling-only costs | `ceiling_table.tex` | `summary`, `main` |
| Appendix published metric panels, same numerical caps | `scale_table.tex` | `summary`, `main` |
| Appendix published metric panels, mean reach aligned | `scale_aligned_table.tex` | `aligned_scale_counts` |
| Appendix within-task panel disagreements | `task_order_table.tex` | `metric_panel_order` |
| Appendix caps/margins/rosters | `controls_table.tex` | `summary`, `main` |
| Appendix task-menu intervals | `perturb_table.tex` | `sensitivity` |
| Empirical numbers in abstract, text and examples | `numbers.tex` | `main`, `sensitivity` |

`results/summary.json` provides full scenario and replicate summaries, including scenarios not listed in the printed tables. Both Parquets and large case lists are LFS files. If a checkout instead contains LFS pointers or sources are available but results files are not, use the workflow above to recreate them instead of attempting to read the pointers as data.

## Paper and venue

The manuscript uses the unchanged official [NeurIPS 2026 style](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip), anonymous main-track mode, one column (5.5 in), US Letter, 10 pt body. Plots are sized for 5.5 inches with at least 8 pt labels; tables use the template's 9 pt `small`. The [2026 Main Track Handbook](https://neurips.cc/Conferences/2026/MainTrackHandbook) limits content to nine pages; references, technical appendices and the completed mandatory checklist come after the body. The single system-built PDF in the release corresponds to that revision's LaTeX and plots. For a reader rebuilding with latexmk, pdfLaTeX and BibTeX installed, the exact offline build command and PDF path are in `.forgejo/document.json`. Review is against quality, clarity, significance, and originality: the nearest methods are distinguished in related work, comparisons are paired, and the stated robustness is condition-specific. This is a research deliverable, not a conference submission.

For venue conventions we read the official author/reviewer guidance and examples of accepted NeurIPS empirical/method papers, including [FlashAttention (2022)](https://proceedings.neurips.cc/paper_files/paper/2022/hash/67d57c32e20fd0a7a302cb81d36e40d5-Abstract-Conference.html). The style of argument is difference from prior practice, a concrete algorithm/model, and an empirical comparison with visible denominators; the abstract states findings and their scope rather than a universal robustness promise. This narrower study budgets two main figures and one main table, a dedicated related-work section, and moves proofs, sensitivity tables and detailed reproducibility checks to the appendix.

To construct a standalone supplemental archive of the code, instructions and derived outputs without Git metadata or cached inputs, run `python -m audit.pack output/supplementary.zip`. This is separate from the single PDF. See [`RUNS.md`](RUNS.md) for the independent literature restriction and actual execution record.
