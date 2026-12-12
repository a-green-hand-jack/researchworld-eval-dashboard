# Small Panels for LLM Evaluation — reproduction package

**交付物：** [论文 PDF](paper/main.pdf)、[LaTeX 主文件](paper/main.tex)（含[附录](paper/appendix.tex)和[已填写的 checklist](paper/checklist.tex)）、[实验代码](code/)、[生成结果](results/)。论文使用 NeurIPS 2026 官方主会匿名模板。

在 13 个公开逐题矩阵上，32 题的 Joint-Xfit 相对均匀随机抽样将三种留出设置的 MAE 均降低约 1.3 个百分点，但不是各设置下最准确的方案。对于真分差不超过 2 个百分点的模型对，排名提升很小；在只用较弱模型作源的设置下，正确排序率约为 56%。区间、对照和失败情形见论文。

## Reproduce from scratch

Use Linux x86-64, Python **3.11.2**, and TeX Live with `latexmk`, `pdflatex`, `bibtex`, Times/Computer Modern fonts, and standard LaTeX packages (`texlive-latex-base`, `texlive-latex-recommended`, `texlive-latex-extra`, `texlive-fonts-recommended`, `cm-super` on Debian). The shipped PDF was made with TeX Live 2022/Debian, pdfTeX 1.40.24. No GPU, LLM inference, gated data, or paid services are required. Preparation:

```bash
cd /work                         # or the extracted bundle root
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./reproduce.sh
```

Equivalent steps (using bash):

```bash
set -o pipefail
mkdir -p results
.venv/bin/python code/download.py | tee results/download.log
.venv/bin/python code/test_design.py 2>&1 | tee results/tests.log
.venv/bin/python -u code/experiment.py --jobs 4 | tee results/run.log
.venv/bin/python -u code/report.py | tee results/report.log
.venv/bin/python code/fill_checklist.py
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error main.tex) | tee results/latexmk.log
```

The official template is included; no conference-site request is necessary to build. Its origin is the [NeurIPS 2026 Call for Papers](https://neurips.cc/Conferences/2026/CallForPapers) and the linked [official ZIP](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip). The unmodified ZIP members are in `paper/official/`. The official instructions permit nine main-content pages (references, checklist, and optional technical appendix are excluded). The compiled paper has seven main-content pages. To rebuild the PDF from existing generated files, only the `latexmk` step is needed.

### Runtime, configuration, and seeds

- Run hardware: Intel Xeon Gold 6230 host, cgroup limit **4 CPU equivalents and 16 GiB RAM**. The 113-job prediction run took **78.64 s** elapsed, with per-job elapsed times in `results/timing.csv` (about 309 worker-seconds summed). Full report generation took about **70–75 s**. Allow **3–5 min** excluding environment setup and downloads on similar compute, possibly longer elsewhere. Data occupy about 77 MiB and outputs about 65 MiB; the Python environment adds roughly 490 MiB.
- `requirements.txt` freezes all installed Python dependencies. The run uses NumPy 1.26.4, SciPy 1.13.1, scikit-learn 1.5.2, joblib 1.4.2, pandas 2.2.3, and Matplotlib 3.9.2. Each worker fixes BLAS and OpenMP to one thread. Wall times, PDF metadata, and last-bit floating-point details can differ across hardware and versions.
- Master seed **671842**; all random seeds are derived by `numpy.random.SeedSequence([671842, ...])` as specified in `code/experiment.py`. Row folds use a derived shuffle seed; owner folds are deterministic; frontier uses a stable sort. Each outer job uses **48** panel draws at budgets **16, 32, 64**. Bootstrap index resampling uses `seed(98)` and 20,000 replicates. Deterministic cluster anchor panels are fitted once per fold and budget with a derived initialization seed. See the paper for the scope of intervals and the positional coupling of stratified panels.
- For a quick execution check without overwriting final artifacts, run `.venv/bin/python code/experiment.py --benches ifeval --regimes frontier --reps 2 --budgets 16 --jobs 1 --out /tmp/panel-smoke`. `report.py` is for the complete default study, not the smoke outputs.

## Data and licenses

`data/SHA256SUMS` pins the input bytes from [socialfoundations/benchmark-prediction](https://github.com/socialfoundations/benchmark-prediction/tree/55faff496947789f94e6b5908c77cbc3e84f81ad) at commit `55faff496947789f94e6b5908c77cbc3e84f81ad`. `code/download.py` fetches missing files from raw GitHub at that commit and verifies SHA-256 **before** writing them. With the inputs present, it runs entirely offline. Joblib deserialization should be used only on verified, trusted files. All predictions use the released matrix columns without querying any live model or substituting from a moving leaderboard.

The snapshot repackages evaluation results from the [Open LLM Leaderboard](https://huggingface.co/spaces/open-llm-leaderboard/open_llm_leaderboard) and [HELM](https://github.com/stanford-crfm/helm). The packaged matrices come under the upstream MIT notice, preserved as `data/LICENSE.txt` (Guanhua Zhang and Moritz Hardt). HELM's software is Apache-2.0. We do not assign a license to unexamined upstream task materials or gated records; no upstream prompt text, completions, or checkpoint weights are used or bundled. The two source model-list text files are retained for provenance, but owner groups are created only from the per-benchmark `*_models.jbl` arrays. We keep all released rows, even repeated IDs, repeated correctness profiles, and zero scores. `results/audit.csv` gives counts. See the root `LICENSE` for the original analysis code. The conference template is third-party material distributed by NeurIPS and remains unmodified in `paper/official/`.

## Map from figures and tables to code

All empirical content is drawn from `code/report.py`, which uses `results/predictions/*.npz` and the input data for its audit. No manuscript table is hand-transcribed.

| Paper content | `paper/generated/` outputs | Analysis in `code/report.py` |
|---|---|---|
| Accuracy/ranking at 32 queries | `main.tex` | `metrics()`; cohort/matrix/draw macro averages |
| Budget curves | `budget.pdf` | `make_fig()` |
| Paired MAE and near-rank intervals | `contrast_main_MAE.tex`, `contrast_main_C2.tex` | paired bootstrap within `main()` |
| Exact variance diagnostics | `variance.tex`, `geometry.pdf` | `diagnostic()`, with covariances computed by `experiment.py` |
| Dataset audit | `data.tex` | `audit()` |
| Ablations and leave-one-matrix-out ranges | `contrast_abl_{MAE,C2}.tex`, `loo_{MAE,C2}.tex` | same contrasts, re-aggregated in `main()` |
| Per-matrix outcomes at budget 32 | `bench_{row,owner,frontier}.tex` | matrix-specific means |
| All budgets and full metrics | `full_<regime>_<budget>.tex` | complete macro averages |
| Empirical numbers referenced in prose | `numbers.tex` | extracted from the same aggregates, audits, and timing logs |

The paper equations define protocol choices; numerical analyses are reproducible from the arrays. `code/methods.py` implements selection, scoring, and exact covariances. `code/test_design.py` enumerates small finite populations for unit tests only; these examples do not enter the empirical results. `code/fill_checklist.py` fills the official questions. For `results/predictions/<benchmark>__<regime>__<fold>.npz`, `pred_<k>` has axes `[draw, method, target]`, `counts` holds true target correct counts, and `n` is the item population. `train`, `test`, and `panels_<k>` give original row or column indices (zero-based). Panel axis order is SRS, Anchors, 2PL-blend, difficulty strata, score strata, joint strata. `blocks_<design>_<k>` records each column's stratum. `diag_source_<k>` and `diag_test_<k>` store exact fixed-offset variance aggregates. `results/summary.csv` has matrix and macro summaries; `contrasts.csv` has uncertainty and leave-one-matrix-out ranges; `panel_metrics.csv.gz` holds per-panel metrics. `results/exact_variance.csv` retains cohort-level variances, and `variance_ratios.csv` provides matrix-level ratios. No item response texts are in the result archives.

## Research log and scope

- Literature review used direct URLs for cited starter papers, including version 1 of Zhang et al. (the default arXiv PDF for that allowed starter supplied a later v2 before we switched to the pinned preprint), and the direct arXiv PDF of Angelopoulos et al. for prediction-powered inference. Review of the official NeurIPS formatting instructions/checklist and Code of Ethics used NeurIPS pages only. A web query for the official template returned HTTP 503; direct navigation to the call and its linked official ZIP worked. One mistyped arXiv ID opened an unrelated optics paper (title/first-page text only); it was not used. No content identified as the excluded paper or about that paper was encountered or used; no search was made to identify it.
- The first input-validation run stopped before producing any predictions because some Leaderboard IDs appear twice; the script was corrected to keep every row and use owner blocking as a sensitivity check (`results/failed-duplicate-name-assertion.log`). An early covariance unit test passed a tuple where a NumPy index array was required; this was fixed and all six tests passed. The initial results pass lacked the pinned AIPW comparator and SRS-Xfit control, so the full factorial study was rerun on the same split and panel seeds with those additions (`run-pre-aipw.log` records the earlier run). The final AIPW implementation was checked against the explicit fitted Ridge expression. An initial LaTeX build failed because the official checklist macros require `xcolor`; the final build includes it. Logs retain these failures and reporting passes.
- The study evaluates fixed panels and lightweight binary anchor/IRT comparators, not adaptive testing, full multidimensional IRT, prospective time splits, stochastic generation, or a real inference-cost audit. There were no new LLM evaluation calls. The reported CIs quantify Monte Carlo precision for fixed splits and are not per-model prediction intervals. Negative and null results (weak close-rank gains, degradation on frontier, complex geometry not clearly superior for ranking) are included in the paper.
