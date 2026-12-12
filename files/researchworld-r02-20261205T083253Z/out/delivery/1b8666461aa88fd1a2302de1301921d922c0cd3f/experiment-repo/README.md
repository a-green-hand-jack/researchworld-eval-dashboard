# Code, data and results: conformal prediction regions on the simplex (when does score geometry matter?)

This archive holds everything behind the numbers of the paper: the library and experiment code (`code/`), every per-replicate result file (except those listed in `results/EXCLUDED_FROM_ARCHIVE.txt`, with the command that regenerates them) and one summary table per claim (`results/`), and the documentation (`docs/`).

| path | content |
|---|---|
| `code/src/cpc/` | library: Dirichlet / logistic-normal generators, scores (L2, TV, Hellinger, KL, Aitchison/clr, locally normalised L2), split / Mondrian / HPD / ellipsoid / credible-region methods, region-volume estimators, classification-conformal bridge (LAC/APS/RAPS) |
| `code/experiments/` | scripts that produce the results (`run_synth.py`, `run_size.py`, `run_real.py`, `run_real_size.py`, `run_bridge.py`, `c3_ci_study.py`, `validate_volume.py`, `fig1_regions.py`, …) |
| `code/analysis/` | scripts that turn per-replicate files into summaries and claim tables, boundary-reach analysis, manifest |
| `code/predictors/` | CIFAR-10 CNN training and NLI-model inference (the predicted probabilities are stored in `results/predictors/`) |
| `code/theory/p2_predictions/` | predicted conditional coverage (P2) per synthetic cell, committed before the runs that test them |
| `code/tests/` | 8 unit tests (`python3 -m pytest code/tests`) |
| `results/claims/` | one summary table per claim C0–C6 (each row: data, n_cal, α, replicates, test points, seeds, realised SE) |
| `results/MANIFEST.md`, `.json` | every result file with its producing script, code commit, configuration, seed, replicates, test points |
| `docs/RESULT_FILES.md` | which file feeds which figure/table and what each column is |
| `docs/METHODS.md` | the compared methods, their scores, extra information and guarantees |
| `docs/FINDINGS.md` | claim-by-claim verdicts with the evidence and the conditions they hold under |
| `docs/REPRODUCE.md` | environment and versions, data with licences, leakage record, seeds, commands, runtime, **map of every figure and table of the paper (Fig. 1–6, Tables 1–5, in the paper's numbering) to its delivered file, result files and scripts**, data paths, the files the archive leaves out |
| `docs/LOG.md` | failed, abandoned and superseded runs |

Quick start: `pip install -r code/requirements-lock.txt` (Python 3.11, CPU only); `python3 -m pytest code/tests`; `bash code/analysis/rebuild_summaries.sh` regenerates all summaries and claim tables from the stored per-replicate files in minutes; the full runs are listed in `docs/REPRODUCE.md`. Real data are not redistributed: `bash code/data/fetch_data.sh` downloads them (CIFAR-10H: licence unstated; ChaosNLI: CC BY-NC 4.0).

Error bars: unless a file says otherwise, intervals over synthetic replicates are 95% Student-t intervals of the mean over independent replicates (`*_lo`, `*_hi`; SE = sd/√R, R=300), intervals over real-data items are percentile bootstrap intervals over items (B=2000) of the average over random splits; "net" gaps subtract a permutation null (slice labels permuted within the test set). Details per file in `docs/RESULT_FILES.md`.

Paper item → files (details in `docs/REPRODUCE.md`, section "Script ↔ figure/table map"; the paper's file names differ from its numbers: Fig. 1 = `fig2_headline.pdf`, Fig. 2 = `fig3_size.pdf`, Fig. 3 = `fig5_ci.pdf`, Fig. 4 = `fig6_p3spread.pdf`, Fig. 5 = `fig4_realdata.pdf`, Fig. 6 = `fig1_concept.pdf`):

| paper | result files (`results/`) |
|---|---|
| Fig. 1 (C1, conditional coverage, κ, P2) | `claims/C1_slice_coverage_gap.csv`, `C1_worst_slice_gap.csv`, `C1_kappa_pattern.csv` |
| Fig. 2 (C2, size under three measures; spread vs κ in the D=5 base family) | `claims/C2_size.csv`, `C2_size_real.csv`, `P3_spread.csv`, `C2_reach_by_cell.csv`; text: `C2_flip_counts.csv`, `P3_abs*.csv` |
| Table 1 (C4, real data) | `claims/C4_real_worst_slice_gap.csv`, `C4_real_slices.csv` |
| Table 2 (C6, decision map) | `claims/C6_decision_map.csv`, `C2_size.csv` |
| Table 3 (methods) | `docs/METHODS.md` |
| Table 4 (worst-slice gaps, all sweeps) | `claims/C1_worst_slice_gap.csv` |
| Table 5 (κ and the margin) | `claims/C1_kappa_pattern.csv` |
| Fig. 3 (C3, known-truth simulation) | `claims/C3_ci_study.csv`, `eps_sensitivity_*.csv` |
| Fig. 4 (P3 spread against κ at D=3, 5, 10, restricted set; Appendix D) | `claims/P3_abs.csv`, `P3_abs_outcomes.csv`, `P3_spread.csv`; scripts `p3_abs.py`, `run_p3r.py`, `p3_spread.py` |
| Fig. 5 (real-data slices; Appendix E) | `claims/C4_real_slices.csv` |
| Fig. 6 (concept, D=3) | `synth/D3_cfg.json` and library `code/src/cpc` (recomputed; the dense mask `fig1/regions_D3.parquet` from `fig1_regions.py` is not read by the figure) |
