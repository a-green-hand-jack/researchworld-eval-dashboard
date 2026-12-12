# Which Benchmarks Should We Run?

Research paper and CPU-reproducible evidence for predicting unmeasured benchmark scores from a few whole-benchmark measurements. The main suite is MTEB English (embedding models); Open LLM v2 and HELM Lite test scope on generative models. The study distinguishes doing better on the remaining benchmarks (which differ by policy) from doing better on identical unmeasured benchmarks. Informed probes beat random probes in the small-budget matched comparisons, but do not reliably beat a simple correlation-coverage design. See the paper for threshold results, uncertainty and limitations.

中文摘要：本研究在三份固定版本的公开榜单上，检验仅运行少量完整基准时对其余得分的预测。共同目标审计将真正的预测增益与直接运行较难预测基准所带来的误差减少区分开来。小预算下优于随机选择并不意味着优于所有基线，也不能代替任务级的实际评测。MTEB 主数据评测的是嵌入模型，生成式榜单的基准数更少。

- **Paper:** `paper/main.pdf` in the released version; LaTeX entry point `paper/main.tex`, official NeurIPS 2026 template and completed checklist in `paper/`.
- **Pre-fit design:** [`study/PROTOCOL.md`](study/PROTOCOL.md). [`study/NOTES.md`](study/NOTES.md) records source/reading boundaries, preprocessing, runtimes, deviations, unsuccessful runs, and licenses/unknowns.
- **Code:** `study/fetch.py`, `prepare.py`, `methods.py`, `run.py`, `matched_control.py`, `mask_repeats.py`, `panel.py`, `check.py`, `summarize.py`, `source_sensitivity.py`, `render.py`; all within `study/`.
- **Evidence:** `study/evidence/data/`, `study/evidence/cases/`, `study/evidence/summaries/`; large and bulk numerical files are in Git LFS. If checking out the Git repository instead of downloading a release, use `git lfs pull` to retrieve their contents; textual pointer files are not the data.

## End-to-end reproduction

Tested with CPython 3.11.2 on Linux x86-64, one BLAS/OpenMP thread per process, using the pinned dependencies in `study/requirements.lock.txt`. No GPU, external inference endpoint, or paid API. On the study host (Xeon Gold 6230) successful fitting took about 28 core-minutes; budget 30–35 minutes serial end-to-end plus installation and network variability, and about 0.7 GB scratch storage. `study/evidence/summaries/compute.csv` separates measured CPU/wall time and memory by scenario from those planning estimates. It does not include failed or retried work. Use the distributed evidence for an offline check without fetching anything.

```bash
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r study/requirements.lock.txt
bash study/reproduce.sh work
```

The script verifies/downloads public source bytes by exact SHA-256, then streams preprocessed matrices and runs all split/scenario combinations, the matched-strength diagnostic, ledger checks, analysis and rendering. See `study/NOTES.md` and `study/fetch.py` for download versions and URLs; no API key is needed. Different BLAS/TeX/font versions can change final-bit roundoff or PDF bytes; compare reported values to their precision, not case-file binary identity across platforms. Times and peak RSS are machine-specific. Randomness is fixed in code and manifests: outer row split 73, inner split 100 plus fold, history masks based on 219 (and 220–223 for repeats) plus fold, audit partitions 407/408, independent tuning/outer panel seeds rooted at 351/901, Extra-Trees 312, bootstrap rooted at 881, and synthetic algebra check 531. Exact split members and all panel orders are retained.

To check the distributed ledgers and regenerate the display files without re-fitting:

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir -p work/summaries work/generated
python study/check.py --cases study/evidence/cases --processed study/evidence/data \
  --output work/summaries/checks.json
python study/summarize.py study/evidence/data study/evidence/cases work/summaries
python study/source_sensitivity.py work/summaries
python study/render.py work/summaries work/generated
```

To reproduce the PDF from new renders, copy `work/generated/` over `paper/generated/` and use `latexmk -cd -pdf -interaction=nonstopmode -halt-on-error paper/main.tex`; the release PDF is built from the committed asset versions. Tested build stack: TeX Live 2022 / pdfTeX 1.40.24 and Latexmk 4.79. The current sources already contain the plot PDFs, generated tables and numerical macros, so the LaTeX build itself needs no networking, data files or scripts.

## Use a fitted policy on your own score table

Run `python study/panel.py HISTORY.csv --budget K --tau TAU` with a training-only matrix (model ID in column one, benchmarks in the other columns, blank unreported scores). Choose `TAU` using independent held-out historical data; `study/run.py` shows the tuning procedure. The program returns the ordered `probes` to run. Rerun the command with `--measured MEASURED.json`, supplying exactly those benchmark names and actual scores in `[0,1]`. It returns `inferred_scores` for benchmarks not run, explicitly separate from the measurements. Its working standard deviations are not calibrated prediction intervals. To choose `K`, set an error tolerance and a target hit rate before replaying the policy on held-out historical models. Compare the hit rate across candidate budgets and, when groups are unbalanced, check sensitivity to the scoring weights. A first pointwise crossing on that historical grid does not guarantee the same hit rate on future models or at larger budgets.

## Case ledger and metrics

- `data/*_audit.json` counts score extraction and records task coverage and group sizes; `data/mteb_cells.parquet` carries source paths, revisions and English subsets of individual scores. The score matrix CSVs are on [0,1]; blank cells are unreported, not zero. Model metadata CSVs include the grouping proxy.
- Each `cases/<suite>_<scenario>.parquet` row is one scored model-task-policy-draw exposure. The paired `.json` manifest resolves zero-based `row` and `target`, `panel_id` to the exact ordered probes, `fold` to train/validation/test IDs, and sparse `mask_id` to original recorded task columns within its fold. `scope=full` is the operational complement; `audit` and `audit2` are fixed partitions, `sparse` is observational replay of incomplete MTEB rows. Audit block indices are zero-based; `-1` otherwise. The score columns `truth`, `raw` and `pred` are the reference, unclipped prediction and clipped prediction, respectively. `variance` is the working-model conditional variance on the original score scale (null for non-covariance predictors). The suite-specific budget grids are in `study/run.py`.
- Case method codes: `trace` = Overlap-Trace; `unweighted` = uniform shrink with its own predictor; `unweighted-panel` = uniform-shrink selection with the same overlap predictor; `volume`/`facility`/`random` select using the named rule and predict using overlap; `ridge`/`soft`/`extra`/`panel-median` use the trace panel. `median0` uses no probes and scores all applicable targets. The `equal*` diagnostic only has audit sets: `matched-panel` uses the matching-strength uniform design with the overlap predictor; `matched-policy` also uses the matched-uniform predictor.
- `curves.csv` summarizes row- and draw-balanced MAE/RMSE, tails, hit rates, absolute errors in points (a unit-scale fraction of 0.01), interval endpoints, nominal and actual raw RMSE, and eligible counts. `pairs.csv` gives matched differences (trace minus comparator) and the two operational terms. `split_deltas.csv` uses identical model IDs across grouped and shuffled replay. `by_task.csv`, `by_group.csv`, `support.csv`, `soft_diagnostics.csv`, and `optimization.csv` expose detailed error, support, convergence, and exact-planning diagnostics. The percentile intervals use 4,000 group-resampling replicates with fixed fits/splits (not simultaneous and not corrections for searching over budgets). For random panels, the hit rate averages the 0/1 indicator over draws within model, while the 90th percentile is over model-draw MAEs.

## Figure and table provenance

`study/summarize.py` first aggregates checked cases into CSVs with the above definitions; `study/render.py` is the sole generator of manuscript result assets under `paper/generated/`:

| Display | Rendered asset | Inputs |
| --- | --- | --- |
| Main data table | `data_table.tex` | `inventory.csv` (pinned ingestion audits) |
| Operational MAE and hit rate | `learning.pdf` | `curves.csv` |
| Paired transfer curves | `audit.pdf` | `pairs.csv` |
| Operational decomposition and common targets | `audit_table.tex` | `pairs.csv` |
| Predictor and policy comparison | `baseline_table.tex` | `curves.csv` |
| Train/test sparsity stress | `stress.pdf` | `curves.csv` |
| Trace budget and policy thresholds | `threshold_table.tex`, `policy_thresholds.tex` | `curves.csv` |
| Predictor risk calibration | `calibration.pdf`, `calibration_table.tex` | `curves.csv` |
| Matched-shrink diagnostic | `controls.tex` | `pairs.csv` |
| Repeated training masks | `mask_table.tex` | `curves.csv` |
| Source weighting and concentration | `source_table.tex` | `source_sensitivity.csv` (from `by_group.csv` and checked against `curves.csv`) |
| Text numbers (including algebra check and exact search) | `numbers.tex` | the above CSVs, `support.csv`, `compute.csv`, `optimization.csv`, `split_deltas.csv`, `by_task.csv`, `checks.json` |

## Format target

NeurIPS 2026 Main Track, use-inspired evaluation research: the [2026 official style kit](https://neurips.cc/Conferences/2026/CallForPapers) and [Main Track Handbook](https://neurips.cc/Conferences/2026/MainTrackHandbook) are authoritative. We use anonymous review mode, 10 pt body, US Letter single-column 5.5 in text block, at least 8 pt on plot labels and 9 pt table text, no layout modifications, and a nine-page content cap including figures/tables (references, technical appendix, and checklist follow). Review criteria are quality/soundness, clarity/reproducibility, empirical significance and originality, including honest scope for negative findings. As format examples only, we inspected the structures of *Observational Scaling Laws and the Predictability of Language Model Performance* (NeurIPS 2024), *Denoising Diffusion Probabilistic Models* (NeurIPS 2020), and *Training Language Models to Follow Instructions with Human Feedback* (NeurIPS 2022): abstract leads with problem and findings, introduction frames evidence before technical detail, multiple main-text figures carry the comparisons (e.g., the latter two versions present at least eight and nine numbered figures respectively), with references and extra protocol evidence afterward. We budget three principal figures and three tables for the main narrative, plus six appendix displays for audit and reproduction. The research artifact is for review and is not a venue submission. To satisfy the optional 100 MB NeurIPS supplement cap, an anonymized code-only archive can omit the large derived ledgers; the instructions regenerate them from the pinned public inputs. No license is newly declared.
