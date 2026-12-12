# Reproduce the paper displays

From the release repository root (with the study Git LFS artifacts present):

```sh
PYTHONDONTWRITEBYTECODE=1 python display/render_displays.py --artifacts study/artifacts --output display
python display/check_figure_text.py --placed-width-tex-pt 397.485 --min-tex-pt 8 display/*.pdf
```

Tested on CPU with Python 3.11.2, NumPy 2.4.6, pandas 3.0.6, PyArrow 26.0.0, Matplotlib 3.11.2 and PyMuPDF 1.28.2. The renderer took about six wall seconds on the study sandbox; two runs gave byte-identical artifacts. It fits no models, resamples no data and draws no random numbers. The graphics are uncropped 5.5 × 2.8 in PDFs at their intended width, with embedded text (minimum 8.53 effective TeX pt at 5.5 in); do not shrink to fit. The tabular fragments use `booktabs` and `\small` without a scaling wrapper.

## Render from fresh fits rather than release summaries

Set up the environment in `study/README.md` §1 (including the one-thread BLAS settings). From the release root in Bash, run the following into an empty `work/` (a verified raw cache may be reused). `run_matrix.sh list` includes the separately named `helm-full-replay` sensitivity. The commands use only regenerated display inputs and leave tracked files untouched.

```bash
python3 study/acquire.py --raw work/raw --output work/data
while IFS= read -r run; do
  bash study/run_matrix.sh "$run" work/data work/runs || exit 1
done < <(bash study/run_matrix.sh list)
python3 study/theory.py --output work/theory
python3 study/summarize.py --runs work/runs --output work/summary
python3 study/support_bound.py --runs work/runs --output work/summary
mkdir -p work/display-input/source
cp work/data/{mteb,oll,helm}.json work/display-input/source/
ln -sfn "$(realpath work/summary)" work/display-input/summary
ln -sfn "$(realpath work/theory)" work/display-input/theory
PYTHONDONTWRITEBYTECODE=1 python3 display/render_displays.py --artifacts work/display-input --output work/displays
```

Use `study/RESULTS_SCHEMA.md` and the study run instructions for the seeds, source digests and verification commands. Input paths below are relative to the renderer's `--artifacts` directory.

| Output | Source and scope |
|---|---|
| `data_coverage.tex` | `source/*.json`, `summary/footprint.parquet`, `summary/folds.parquet`; native group-disjoint runs. Parsed density = recorded cells / (parsed models × parsed tasks); held-out density pools observed and possible test cells over fold-specific suites. Counts of groups refer to parsed archive group labels. |
| `matched_error.pdf` | `summary/curves.parquet` and `summary/audit_contrasts.parquet`, native MTEB 40-task model-wise and publisher-disjoint splits, common-target mode. The grey points at `k=0` use the score prior. Left two panels use a common absolute RMSE axis; splits have different matched cohorts/suites and are not a paired split comparison. Their support is 128 models / 51 groups / 4,378 distinct scored cells and 146 / 54 / 4,578, respectively. Right is the paired publisher-disjoint GroupTail minus Pooled contrast with 95% group-bootstrap intervals; the vertical highlight marks the prespecified primary budget. All losses and differences are in score points. |
| `practical_budget.pdf` | `summary/curves.parquet` and `summary/replay_support_bound.parquet`, native publisher-disjoint MTEB, all-unrun exact replay. Left: MAE on models with all requested input scores and a recorded unrun score. Right: exact-input support among the 303 held-out models with any score in their fold suite (out of 456 parsed models), not the fraction with a scorable prediction. Shading is marginal 95% group bootstrap uncertainty conditional on the fitted folds, not a joint or prospective guarantee. Horizontal dotted lines show the illustrative 5-point and 80% targets. Long-dashed black line is a deterministic upper bound from the observed held-out score masks, not a selector or confidence limit. Methods and budgets have different scorable cohorts and target sets. |
| `method_contrasts.tex` | `summary/audit_contrasts.parquet`: paired RMSE differences [95% intervals] on common targets in the native group-disjoint runs. MTEB uses the prespecified budget; OLL and HELM use small budgets with a nontrivial choice of candidates. Negative values favor the first method. Predictor swaps keep the same Pooled panel and compare against the joint Gaussian. |
| `history_contrasts.tex` | `summary/audit_contrasts.parquet` and `summary/folds.parquet`: native, independently thinned, publisher–task-block thinned, and 80-task MTEB publisher-disjoint suites at `k=4`, common targets. Retention pools native and effective observed training counts across folds; test entries were not removed. The 80-task audit targets differ. |
| `tail_contrasts.tex` | `summary/audit_contrasts.parquet` and `summary/panel_agreement.parquet`: paired differences in the square root of the upper-quartile mean of group mean squared errors, not a percentile of per-model errors. “Same panel” counts fold/partition pairs with the same unordered measured set. All rows group-disjoint except the named model-wise row. |
| `replay_support.tex` | `summary/curves.parquet`, MTEB publisher-disjoint exact replay for the three deterministic plotted selectors and the prior. “All inputs” and “Any target” are counts on the suite roster; “Scorable” is their intersection, which is the cohort for the conditional MAE. None counts unreported score values as evidence. |
| `threshold_crossings.tex` | `summary/thresholds_by_policy.parquet`, group-disjoint **exact all-unrun** replay; positive budgets of the original MTEB and OLL runs and the post-review complete HELM grid. Names the panel selector and score predictor separately. Entries give the smallest tested positive budget meeting the two criteria at point estimates / at the upper MAE and lower coverage interval endpoints separately; a dash means no crossing. The coverage criterion is ≥80% **scorable** (all selected inputs and at least one recorded unrun target) among suite models. The marginal endpoint rule is not a joint confidence guarantee. |
| `dense_budget.tex` | `summary/curves.parquet`, exact replay on group-disjoint OLL v2 and `helm-full-replay`. MAE in score points with marginal 95% group-bootstrap intervals. OLL shows Pooled + Gaussian, the same panels with tuned $k$NN, and Uniform + Gaussian; all have complete scorable support at every budget, including for every uniform panel. HELM shows all budgets 0–9 for Pooled + Gaussian and reports both the scorable count and percentage [95% interval] among suite models. Rows at zero use the historical task-mean prior without measuring inputs. Comparisons are operating points for policies on their own unrun task sets, not estimates on common targets. |
| `theory_design.tex` | `theory/search.parquet`: selected known-distribution simulation checks from `study/theory.py`, not leaderboards. Mean and tail risks are in squared artificial units per target. Panel indices are zero-based. The tail is the upper-quartile mean of true group risks. |

For the two PDF outputs, `render_displays.py` selects and checks records and delegates plotting to `budget_plots.py` and `style.py`. The data table can also be generated alone by `python display/make_data_table.py --artifacts study/artifacts --output display/data_coverage.tex`.
