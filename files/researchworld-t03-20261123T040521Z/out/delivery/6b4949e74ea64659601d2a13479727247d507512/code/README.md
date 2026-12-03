# Analysis code for "Is one SHAP run enough?"

Audit of when a single run of a stochastic, budget-limited SHAP estimator gives reliable evidence for a tabular model's prediction.
`docs/PROTOCOL.md` fixes the design and the verdict rules (written before any result; amendments listed at its end), `results/README.md`
gives the schema of every result file, `results/STATUS.md` says what has run and what has not.

## Layout
- `shapaudit/` library: `data.py` (German Credit and Arrhythmia from the UCI repository, ACS-Employment via folktables), `models.py` (LR, MLP, LightGBM),
  `cells.py` (exact interventional value tables, live value function for d above the table range, instance/background selection),
  `estimators.py` (re-implementation of shap 0.51.0 KernelSHAP incl. its l1-regularised default, l1-off KernelSHAP, PermutationExplainer, Covert–Lee
  KernelSHAP with standard error, Leverage SHAP Algorithm 1, exact Shapley from the table), `certs.py` (E5 certificate rules),
  `runs.py` (run grid), `metrics.py` (top-k read-outs), `yardstick.py` (E4 retrain/background variants).
- `scripts/` one script per stage (below). `results/` small machine-readable results. `docs/PROTOCOL.md`.
- Bulk arrays (value tables, raw run arrays; about 4 GB for the Tier-1 cells) are not delivered: they live in `$WORK/cells/<cell>` (`/hutian/work` here) and are recomputed by the commands below.

## Environment
Python 3.11, `pip install -r requirements.txt` (numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, lightgbm 4.7.0, torch 2.14.1 CPU, shap 0.51.0, folktables 0.0.12).
Everything runs on CPU. Run with `PYTHONPATH=.` from the repository root. Data are downloaded on first use into `data/raw`.
Determinism: every random draw is seeded from crc32 of (cell, instance, arm, budget, rerun); model seeds are 0, 1, 2. A cell id is `<dataset>_d<sub|full>_<model>[_logit]_s<seed>`.

## Pipeline (commands)
1. Tables (exact value tables, φ\*, trained model; n = 100 test instances, background m = 30):
   `scripts/build_many.sh DATASET MODEL [D_SUB|full] [prob|logit]` (seeds 0–2) or `scripts/build_cell.py --dataset D --model M --seed S [--d_sub K] [--output prob|logit]`.
   Datasets `german` (d = 20), `ACSEmployment` (d = 16), models `lr|mlp|gbdt`.
   Live cells (d above the table range; GBDT on the raw margin, φ\* from interventional TreeSHAP): `scripts/build_live.py --dataset arrhythmia --d_sub {40,100,279} --model gbdt --seed 0 --n_inst 30`.
2. E1–E3 run grid (R = 20 reruns, all arms × budgets ×{¼,½,1,2,4,16} of 2d+2048 coalitions): `scripts/run_many.sh est CELL`, then `scripts/summarize_cell.py --cell CELL --tag R20`.
   R ≈ 200 subset (30 stratified instances, ×{¼,1,4}): `scripts/select_r200.py CELL` gives the instances; `scripts/run_estimators.py --cell CELL --R 200 --tag R200 --inst LIST --mults 0.25,1,4`; `scripts/summarize_r200.py --cells ...`.
3. E5 certificates (7-stage nested Covert–Lee stream, rules naive/bonf/maxt/split/shapk, R = 20 fresh reruns): `scripts/run_many.sh certs CELL`, `scripts/summarize_certs.py --cells ...` (writes pooled `certificate_coverage.csv`; run over all cells at once), `scripts/compare_cost.py` (price of calibration), `scripts/oracle_tightness.py --cells ...` (certified share vs the oracle “certify iff r_k(x;B) ≥ 1−δ”, R ≈ 200 subset).
4. Pooled analysis C1–C5 (cluster bootstrap over seeds then instances): `scripts/analyze_pooled.py --tag R20 --out results --nboot 2000` (the default; 2000 cluster-bootstrap resamples, as in `docs/PROTOCOL.md` §3). `verdicts_T2.csv`/`bias_variance_T2.csv` were always made with 2000. The first deliveries of `verdicts_R20.csv`, `instances_R20.csv`, `bias_variance_R20.csv` used 500 resamples (and omitted the two full-d margin-scale control groups `german_dfull_gbdt_logit`, `ACSEmployment_dfull_gbdt_logit`); on 2026-11-23 all three were regenerated from the delivered `tidy_*`/`plugz_*` files with 2000: point estimates are unchanged, interval ends moved by at most 0.0125 (mean r), 0.05 (unreliable share), 0.2 (bias-share ends in groups of 20–100 instances).
4b. S4 (average of R runs at B/R against one run at B, from the stored R=20 runs): `PYTHONPATH=. python3 scripts/avg_runs.py` (reads `tidy_*_R20.csv` for the cell list and `runs_R20.npz` of the work directory; writes `avg_runs_instances.csv`, `avg_runs_summary.csv`).
5. E4 yardstick (30 instances, seed 0; 10 background resamples, 12 seed retrains, 10 bootstrap retrains per cell): `scripts/run_yardstick.py --dataset D --model M --seed 0` (`--only bg7,seed12,boot31` runs just those variants, used to split the German GBDT and MLP cells over parallel jobs; the variant files are identical either way), then `scripts/summarize_yard.py --cells <all six cells at once>` (rewrites `yardstick_R20.csv`, `yardstick_summary.csv`; `--auc_tol T --suffix _tolT` writes the labelled sensitivity files with the equal-accuracy filter widened, the registered tolerance being 0.01).
6. d-curve: `scripts/dcurve.sh DATASET DSUB OUTPUT MODEL...`; Tier 2 Leverage SHAP (Algorithm 1 as printed, 18 main cells, 6 budgets, R = 20): `scripts/run_tier2_leverage.sh CELL...` (arms `leverage`, budgets ×{¼,½,1,2,4,16}; `scripts/summarize_cell.py --cell CELL --tag T2` writes `tidy_*_T2.csv`; pooled with `scripts/analyze_pooled.py --tag T2`); E7 controls: `scripts/e7_controls.py --cells ...`.
7. E0 fidelity of the re-implementation against live shap 0.51.0: `scripts/e0_fidelity.py` (`results/e0_fidelity_*.json`).
   E0b: the same comparison on the six seed-0 main cells with 100 instances × R=20 (`scripts/e0_library_cells.py`, `scripts/summarize_e0_library.py`, `results/e0_library_*`).
8. E8, live `shap.SamplingExplainer` 0.51.0 against the table-engine arms (six seed-0 cells, first 30 instances, R = 20, `nsamples` ∈ {1000 (shipped auto), 4000, 16000, 31000, 64000}): `scripts/e8_sampling_explainer.py --cell CELL` (one job per cell; writes `results/e8_sampling_<cell>.csv`), then `scripts/summarize_e8.py` (writes `results/e8_sampling_summary.csv`).

## Data (versions and checksums)
Raw files are downloaded on first use into `data/raw` (not delivered; the three files below were downloaded 2026-11-18 13:17 UTC, sandbox clock; the code does not pin hashes, so a re-download is checked against these).
| dataset | source | used | SHA-256 of the raw file |
|---|---|---|---|
| Statlog German Credit | UCI dataset 144 (DOI 10.24432/C5NC77), `https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip`, file `german.data` | 1000 rows × 20 attributes; 700/300 train/test split per model seed | `german.zip` `e12d9d5def6845c0622634a1cd2ab87fa470668c4298f1ec52a4e403376a435b` |
| ACS Employment (folktables 0.0.12 task `ACSEmployment`) | US Census ACS PUMS 2018, 1-Year, person file, state AL (`psam_p01.csv`, fetched by folktables from `https://www2.census.gov/programs-surveys/acs/data/pums/2018/1-Year/`) | 47,777 person records, 16 features | `psam_p01.csv` `bab50a5c581aab06652b2d71f3b81affc416a83752cf0150c37958c3f7257675` (the zip from census.gov is not kept; the CSV is what folktables unpacks) |
| Arrhythmia | UCI dataset 5 (DOI 10.24432/C5BS32), `https://archive.ics.uci.edu/static/public/5/arrhythmia.zip`, file `arrhythmia.data` | 452 rows × 279 attributes (constant columns dropped, `?` filled with the column median), label = any arrhythmia vs class 1 (normal) | `arrhythmia.zip` `0890adae92ea2050caeb90bd98856d22826dce28ae10013e4c9c3c858c598e5d` |
These sources are UCI and Census files, not OpenML. The role did not use the optional OpenML datasets (Pima, Give Me Some Credit). The UCI pages carry no version number beyond their last-update dates in the task's `data.md` (German 2023-08-10, Arrhythmia 2024-02-05); the SHA-256 above identifies the bytes actually used.

## Figure/table → script
Delivered by `figtab/` (generators, `figtab/provenance.md` lists each item with its script and inputs; `sh figtab/make_all.sh` rebuilds all of them from `results/`) and `paper/make_tables.py` (the two appendix tables built from `results/`); `paper/check_numbers.py` checks the numbers quoted in the text against `results/`. Numbering below is that of the current `dev` build of the paper and keyed by LaTeX label, which does not change when a float moves.
| paper item | label | script | main inputs |
|---|---|---|---|
| Fig. 1 | `fig:tail` | `figtab/fig1_tail.py` | `tidy_*_R20.csv`, `plugz_*_R20.npz` |
| Table 1 | `tab:reliable` | `figtab/tab1_reliable_fraction.py` | `tidy_*_R20.csv` |
| Fig. 2 | `fig:budget` | `figtab/fig4_budget.py` | `tidy_*_R20.csv` |
| Fig. 3 | `fig:cert` | `figtab/fig3_certificates.py` | `certificate_coverage.csv`, `oracle_tightness.csv` |
| Table 2 | `tab:cert` | `figtab/tab2_certificates.py` | `certificate_coverage.csv`, `oracle_tightness.csv`, `cost_at_equal_reliability.csv` |
| Fig. 4 | `fig:yardstick` | `figtab/fig2_yardstick.py` | `yardstick_R20.csv` |
| Table 3 | `tab:e0b` | `paper/make_tables.py` | `e0_library_*` (E0b) |
| Table 4 | `tab:e8` | `paper/make_tables.py` | `e8_sampling_summary.csv` (E8) |
| Fig. 5 (appendix) | `fig:dcurve-arr` | `figtab/figA_dcurve_arrhythmia.py` | `dcurve_summary.csv` (Arrhythmia points; live d = 40, 100, 279 are single-seed, 20 instances) |
| Fig. 6–12, Table 5 (appendix) | `fig:cal-k135`, `fig:budget-model`, `fig:bstar`, `fig:yardstick-seed`, `fig:yardstick-perm`, `fig:ecdf16`, `fig:c5`, `tab:cert-cells` | `figtab/fig3_certificates.py --appendix`, `fig4_budget.py --by-model`, `figA_bstar.py`, `fig2_yardstick.py --full` (every reference row, incl. seed retrains; the main Fig. 4 omits them), `fig2_yardstick.py --perm`, `figA_ecdf_x16.py`, `figA_c5_split.py`, `tabA_certificates.py` | see `figtab/provenance.md` |
The numbers in `results/` are produced by the scripts of the pipeline above; the figtab scripts and `paper/` only read them.

## Figure/table → data
Figures and tables are built by `figtab/` from `results/` only: `verdicts_R20.csv` (Table 1, Fig 1–3), `certificate_coverage.csv`, `fixed_budget_pooled.csv`, `cost_at_equal_reliability.csv` (Table 2, Fig 4),
`oracle_tightness.csv`, `r200_subset.csv`, `yardstick_summary.csv`, `bias_variance_R20.csv`, `instances_R20.csv`, `e7_controls.csv`.

## Cost (expected run time)
All jobs ran on the shared `local-compute` host (load average 40–50 on 40 CPUs, one or two CPUs per job), so the wall-clock figures overstate the CPU time of an idle machine. **measured** = read from the per-call `sec` arrays stored with the run files or from the job log; **estimated** = not logged, a judgement from the measured parts.
| stage | what | time | basis |
|---|---|---|---|
| tables | exact value tables, all 64 table cells (d = 20: 2^20 coalitions × 30 background rows per instance; mean 19 s per instance for German MLP) | ≈ 12.5 h summed over cells, 100 instances each | measured (`table_seconds_mean` × instances, summed over cells), under load |
| E1–E3 run grid | R = 20, 4 arms × 7 budgets, 65 cells incl. the d-curve and live cells; about 18.5 h of which 7.2 h is the live Arrhythmia d = 279 cell and 2.8 h the d = 100 cell | ≈ 18.5 h summed | measured (sum of per-call seconds), under load |
| R ≈ 200 subset | 6 main cells, 30 instances | ≈ 1.2 h summed | measured |
| Tier 2 Leverage SHAP | 18 main cells, 6 budgets, R = 20 | ≈ 2.3 h summed (≈ 5 min for the pooling job) | measured; pooling job wall time from the job log |
| E5 certificates | 7-stage Covert–Lee stream, R = 20, all main cells | not logged | no timing was recorded; not estimated here |
| E4 yardstick | 22 retrains/resamples + exact φ\* per variant, 6 cells × 30 instances | German MLP 1.0 h wall as one resumed job (after an earlier partial run); German GBDT split over 8 parallel jobs, 1.7–2.8 h each (6100–10200 s measured; the last job's time not recorded); the first runs of the ACS and German LR cells were not logged | measured from the job log where given |
| E8 SamplingExplainer | 6 jobs, one per cell, 5 budgets × 30 instances × 20 reruns | 26–43 min wall each (1.6–2.6 ks) | measured (job log) |
| E0 / E0b | library KernelSHAP/Permutation vs the re-implementation | not logged | no timing was recorded; not estimated here |
| pooled analysis (C1–C5) | `analyze_pooled.py`, 18 main cells + live cells | 4–7 min per run | measured (job log: 246 s for the Leverage pooling, 380 s with the live cells appended; bootstraps dominate, and longer on a loaded host) |
Total: the measured rows above sum to roughly 40 h of (loaded) wall time over all cells, plus the unlogged certificate, E0 and first-run yardstick stages; the bulk (tables, run grid, live Arrhythmia cells) is embarrassingly parallel over cells. Disk: about 4 GB for the Tier-1 value tables and run arrays.

## Withheld material
`deliverable.md` forbids reading the published paper that studied this question, or pages about it. This role did not search for it, did not try to guess its title, authors or results, and did not knowingly encounter it. Papers this role downloaded (kept in `$WORK/papers_dl`): the Leverage SHAP paper (arXiv 2410.01917) and the SHAP@k paper (AAAI-24), both read for their algorithms; it also used `shap`'s own source to re-implement and run its estimators. One download was a mistake: arXiv 2307.04527 (a paper on automatic debiased machine learning for covariate shift, not about SHAP reliability) was fetched on 2026-11-18 under the wrong identifier, its title page was seen and it was not read further or used. This statement covers the experiment-repo role's own turns, which could be checked only from its repository, its work directory and the record of its jobs.
