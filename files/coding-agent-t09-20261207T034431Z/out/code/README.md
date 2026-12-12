# When Does Regression Extrapolate to a Global Treatment Effect?

**交付物**：`paper/main.pdf` 为 NeurIPS 2026 主会匿名模板论文；`paper/main.tex` 及其同目录的输入文件为 LaTeX 源码，包含已完成的官方 checklist。`plan.json` 与 `PROTOCOL.md` 记录实验设计。`paper/generated/summary.csv` 给出完整结果，不只包含正文选取的对比。

**主要结果**：在高密度、强社区的 SBM 中，逐节点随机化下，正确设定的三次回归因噪声放大而比线性回归更不准。聚类随机化大幅压低这项噪声，但在该小规模图上仍未使三次回归胜出。在 Stanford3 上，聚类没有达到阈值干扰下预期的线性回归改善；当真实干扰来自两跳时，加入两跳暴露把聚类设计下的 MAE 降低了 0.144（同时 95% 区间 0.109–0.179）。这些区间是固定图上的蒙特卡洛不确定性，不是实际平台的 GATE 置信区间。

## Files

- `paper/main.pdf`, `paper/*.tex`, `paper/neurips_2026.sty`: paper, source, and the unmodified official template style. `paper/generated/` contains every derived figure and table input, including their full-precision source data.
- `plan.json`: exact graph settings, outcome scales, fit cutoff, primary comparison roster, trial counts and random streams. `PROTOCOL.md` explains predictions, competing hypotheses, endpoints and allowed data access. The clean pilot and main are disjoint by trial RNG keys, not by graphs.
- `simulate.py`: generation/estimation/export; `analyze.py`: keyed validation, scoring and publication assets; `exact.py`: outcome-free HT bounds and exposure-composition calculation. `verify_release.py` independently recomputes intervals and statistics from the raw CSVs without importing the producer or reducer. `test_simulation.py` checks exact small-graph exposures/HT, residualized contrast weights, covariance, and fallback. `audit_prepare.py` derives optional research-audit inputs; it is not needed to reproduce the paper.
- `results/main/`: seven raw CSVs, one per graph, and the completion receipt. Every row is keyed by `(graph,design,rep,dgp,method)`; `estimate`, `truth`, `noiseless`, `noise_i`, `noise_c` are the estimated GATE, analytical GATE, noise-free fitted contrast and its two conditional noise variances. `residual` is the RMS noise-free in-design OLS residual (blank for non-regression); `rank` is retained OLS rank (zero for non-regression). `upper`, `low80`, `high80`, `low100`, `high100`, `treated` are node counts, `exposure_sd` is the within-assignment SD, and `status` reports fallbacks/truncation. Group and unit noise are shared across the paired design contrast; rows are not independent trials. `results/pilot` and `results/pilot-summary` are development records, not used in main figures or tables.
- `audit/`: run/build/verification records and checks. `requirements.txt`: version pins. `SHA256SUMS` checks the curated archive contents (not itself).

## Install and build

Tested with CPython 3.11.2, NumPy 2.4.6, SciPy 1.17.1, NetworkX 3.6.1, Matplotlib 3.11.2; source build with TeX Live 2022 (`latexmk`, `pdflatex`, AMS, natbib, xcolor, microtype and commonly packaged LaTeX fonts). All runtime and verification package versions are in `requirements.txt`. Running from the extracted artifact root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash reproduce.sh analysis       # archived raw ledger -> all plots/tables -> paper -> audit
bash reproduce.sh full           # pinned graph fetch -> fresh simulation (overwrites results/main) -> analysis/build
```

`analysis` does not use the network once dependencies are installed and uses the archived outcome-free results from `exact.py`. `full` downloads the graph if not already present. It recomputes the graph diagnostics, all experiments and the paper. A staged replay reproduced all seven CSVs byte-for-byte in the pinned CPU environment; a different BLAS/platform may cause minute numerical differences. Timing and peak RAM receipts are not deterministic; re-running `full` changes the corresponding rendered timing values. Use a fresh directory to preserve the reference measurements, and `sha256sum -c SHA256SUMS` before making changes. Set `PYTHON=/absolute/path/to/python` when using a separate compatible environment.

Main simulation: about 2–3 minutes on one thread (reference: 142 s, peak 545 MiB RSS, Intel Xeon Gold 6230). The clean pilot takes under a minute. Allow several more minutes for dependency installation, diagram/table generation, audit, and LaTeX build; no GPU needed. Raw data release is about 115 MiB uncompressed. To run the pilot, use `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python simulate.py --phase pilot --out results/pilot` after the pinned graph is present; this root differs from the main RNG root.

### Graph acquisition and licenses

The only external study data input is `socfb-Stanford3.zip` (1,649,740 bytes), Network Repository (Rossi & Ahmed 2015), Facebook100 (Traud, Mucha & Porter 2012). Snapshot: upstream archive with supplied SHA-256 `b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d`; `.mtx` member `socfb-Stanford3.mtx`. `simulate.py --fetch` checks the digest even if the file is already present. Normal unauthenticated URL: <https://nrvis.com/download/data/socfb/socfb-Stanford3.zip>. Dataset page: <https://networkrepository.com/socfb-Stanford3.php>; the repository's policy specifies Creative Commons Attribution–ShareAlike (<https://networkrepository.com/policy.php>; no version specified in the policy text). The reproduction archive does not redistribute the edge matrix. It uses no individual attributes and does not export individual rows. The study's original software license is `LICENSE`; it does not change third-party data or template terms.

### Random streams and figure/table map

NumPy `SeedSequence([stream_root, graph_index, rep])` keys each independent experiment. Pilot root `24511`, main root `983729`, graph seeds `8421 + graph_index` (zero-indexed ordering in `plan.json`), Louvain seed `3271`. Graph and partition are fixed once per graph; errors and assignment coins vary by repetition. No ML model uses truth labels to select features. One snapshot per graph × design × repetition is the estimator's observation budget, even when outcome scenarios share seeds.

| Paper exhibit | Generator and key(s) |
|---|---|
| Table 1 (primary paired contrasts) | `analyze.py --assets` → `primary.tex`, `primary.json`, using the four `primary` rows in `plan.json` |
| Figure 1 (cubic MAE) | `analyze.py --assets` → `cubic.pdf`, `cubic_points.csv`; Cubic DGP, full graph/design roster, five named arms |
| Table 2 (topology/support) | `analyze.py --assets` → `support.tex`; graph metadata and per-trial activation/near exposure counts |
| Figure 2 (root error components) | `analyze.py --assets` → `decomposition.pdf`, `decomposition_points.csv`; three named graph/DGP probes, four regression arms |
| Table 3 (Stanford3 MAE) | `analyze.py --assets` → `stanford_mae.tex`, Stanford3 subset of `summary.csv` |
| Table 4 (Stanford3 RMSE) | `analyze.py --assets` → `stanford_rmse.tex`, same subset, RMSE |
| Numerical statements outside exhibits | `analyze.py --assets` → `values.tex`/`values.json`, `noise_sensitivity.csv`; `exact.py` → `exact.tex`, `ht_floor.csv`, `exposure_composition.csv`; independently checked radius gain in `audit/recomputed/` |

The HT simulation summaries are finite-run empirical error summaries: pointwise t formulas are exported for uniformity, but are **not** dependable uncertainty statements about an extremely heavy, rarely observed tail. Use the analytic noise-floor calculation to assess that deficiency. For main claims, the independent unit is a whole trial and the paired contrast retains the common trial key. `README` claims refer to the reference PDF, not to an arbitrary new run on other graphs.

## Provenance and deviations

- Official NeurIPS 2026 Main Track Handbook and the template linked by the main Call for Papers, downloaded directly from NeurIPS: <https://neurips.cc/Conferences/2026/MainTrackHandbook>, <https://neurips.cc/Conferences/2026/CallForPapers>. Official template ZIP SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`. Main-text limit is nine pages including figures and tables, excluding references, technical appendix and mandatory checklist. Source uses anonymous submission mode. This is a deliverable using that venue's format, not a submission to a conference.
- Literature access was by the expressly permitted starter IDs (primary papers, not their citation lists or related-article search results), the official Rossi–Ahmed AAAI metadata for repository attribution, and official conference/data pages. No attempt was made to identify or access the excluded study; no suspected encounter occurred. The bibliographic audit covers the cited starter papers and repository credit only; no comprehensive priority claim is made. See `audit/SOURCES.md`.
- First pilot: full-exposure exponents overflowed when inverse probabilities were evaluated for unexposed high-degree nodes (Stanford3). We retained the diagnostic log, changed computation to evaluate only exposed weights and normalized Hájek exponents before exponentiation, and reran the pilot with its original keys. No main outcomes had been seen. Main used all planned grid cells; no numerical failures or exclusions. Unavailable exposure arms use the protocol fallback and are counted in the ledger, not filtered out.
- The initial paired half-width goal 0.07 was not met for dense individual Cubic vs Linear. The clean pilot predicted this; the agent retained the planned 1,024 rather than increase repetitions for a direction already discriminable at decision scale. The wide interval and achieved contrast are reported; no equivalence is claimed. The other three intervals met that precision goal. The degree ≤20 composition and group-noise sensitivity are descriptive follow-ups using preexisting topology/weights, not new confirmatory tests.
- We did not run field experiments, multi-wave rollouts, a ReFeX/LASSO reproduction, randomized cluster designs or optimized covariance designs. We do not claim estimator coverage for one experiment or generalization to unobserved graphs. All main regimes and comparators were retained, including the large losses and counter-predicted results.
