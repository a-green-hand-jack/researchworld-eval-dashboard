# experiment-repo — analysis code for "which k benchmarks to run on a new model"

Design record: `DESIGN.md` (hypotheses, statistics, decision rules, parameters, RULE_CHANGES). Results CSVs: `results/` (generated, versioned).

## Reproduce
1. Data (pinned; ~3.5 GB, delete `.git` of the MTEB checkout afterwards):
   - MTEB: `git init; git remote add origin https://github.com/embeddings-benchmark/results; git fetch --depth 1 origin 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383; git checkout FETCH_HEAD` into `/hutian/data/mteb` (CC0).
   - Open LLM Leaderboard v1 archive: same with `https://huggingface.co/datasets/open-llm-leaderboard-old/results` revision `23474373f8874f9057d23b97e5a41e911d2721c5` into `/hutian/data/ollb1` (licence not declared by the dataset).
2. `python3 code/build_mteb.py /hutian/data/mteb/results /hutian/data/derived`; `python3 code/build_ollb1.py /hutian/data/ollb1 /hutian/data/derived` (≈25 s each).
3. Main grid (14 outer folds per source: `lofo 0..4`, `iid 0..4`, `temporal 0..2`, `topq 0`; 28 jobs): `python3 code/run_main.py {mteb|ollb} {lofo|iid} {0..4}`, `... temporal {0..2}`, `... topq 0` → `/hutian/data/results/{data}_{scheme}_{outer}.pkl`.
   Fitted-structure files (C1): `sh tools/run_fa_floor.sh {mteb|ollb}` (= `code/fa_floor.py DATA SCHEME OUTER` for the 14 folds) → `fa_*.json`.
4. `python3 code/ridge_fallback.py` → `ridge_fallback.csv` (run first: `analyse_main.py` reads it for the `ridge_fallback_share` column); `python3 code/analyse_main.py` → `results/{curves,reference,selector_diffs,kstar,conditions,calibration,noise_floor,structure}.csv`; `python3 code/analyse_category.py` → `category.csv`.
5. Second grid (history thinning, density, MNAR, block removal, rule B, organisation partitions; lofo outer folds 0..4 each): `python3 code/run_cond.py DATA COND OUTER` with DATA ∈ {mteb, ollb}, COND ∈ {size50, size25, dens50, dens25, mnar, part11, part13} (both sources) and {blk120, blk150, ruleB} (MTEB only); `sh tools/run_cond_job.sh DATA COND` runs the five outer folds. Aggregate: `python3 code/analyse_cond.py` → `cond_{curves,vs_main,kstar,h4}.csv`.
6. Adaptive selection (H3; lofo): `python3 code/run_adaptive.py DATA OUTER` (`sh tools/run_cond_job.sh DATA adaptive`), then `python3 code/analyse_adaptive.py` → `adaptive.csv`.
7. Decision metric: `python3 code/run_decision.py DATA SCHEME OUTER` for all 14 outer folds (`sh tools/run_dec_job.sh DATA [SCHEME]`), then `python3 code/analyse_decision.py` → `decision.csv`, `decision_vs.csv`.
8. Selection stability (T6): `python3 code/run_stability.py DATA OUTER` for lofo outer folds 0..4 (`sh tools/run_stab_job.sh DATA [OUTER...]`), then `python3 code/analyse_stability.py` → `stability.csv`.
9. Synthetic: `python3 code/run_synth.py t1`; `python3 code/run_synth.py grid i 6` (i = 0..5); `python3 code/run_synth.py t5 r` (r = 2, 4, 8) → raw cells `results/synth_t1.csv`, `synth_grid_*.csv`, `synth_t5grid_*.csv`; `python3 code/analyse_synth.py` → `synth_{exponents,kstar_cells,kstar_summary,t5,t5_smallM,t5_olstheory}.csv`.
10. Symmetric design-vs-predictor statistics and co-design check (review finding F1; after steps 3-4): `sh tools/run_cd_job.sh DATA [OUTER...]` (= `python3 code/run_codesign.py DATA OUTER`, lofo outer folds 0..4, needs the main-grid pickle of the same fold), then `python3 code/analyse_symmetry.py` → `symmetry.csv` (from the main-grid pickles) and `codesign.csv`.
11. Provenance and claims: `python3 code/data_summary.py` → `data_summary.json`; `python3 code/runtimes.py` → `runtimes.csv`, `runtimes_by_stage.csv`; `python3 code/claims.py` → `CLAIMS.md` and `loo_targetfold.csv`; `python3 code/manifest.py` → `MANIFEST.json`.
Every `--quick` flag of the run_/analyse_ scripts runs a reduced pilot whose outputs are not used anywhere.

**Measured run times** (wall-clock of one outer-fold job as written by the script itself, `results/runtimes_by_stage.csv`, per condition in `results/runtimes.csv`; a shared host at load ≈ 1 per core, one job uses about one CPU, so CPU seconds ≈ wall seconds; the host load inflates wall time, the times are not benchmarks of the code):

| stage | source | jobs | median per job | total |
|---|---|---|---|---|
| main grid (step 3) | MTEB | 14 | 769 s | 8,433 s |
| | OLLB-v1 | 14 | 2,960 s | 34,471 s |
| second grid (5) | MTEB | 50 | 46 s | 3,010 s |
| | OLLB-v1 | 35 | 371 s | 13,499 s |
| adaptive (6) | MTEB / OLLB-v1 | 5 / 5 | 83 s / 155 s | 480 s / 844 s |
| decision (7) | MTEB | 14 | 93 s | 1,282 s |
| | OLLB-v1 | 14 | 662 s | 18,792 s (slowest job 9,288 s: temporal, large test sets and many pairs) |
| stability (8) | MTEB / OLLB-v1 | 5 / 5 | 287 s / 1,235 s | 1,467 s / 6,649 s |
| co-design (10) | MTEB / OLLB-v1 | 5 / 5 | 40 s / 273 s | 206 s / 1,399 s |

Summed over all jobs of the delivered pickles: 25.1 h (MTEB 4.1 h, OLLB-v1 21.0 h); analysis scripts (steps 4, 10, 11) take seconds to a few minutes each and were not timed. The run times of the synthetic scripts (step 9), of `fa_floor.py` and of the two build scripts (≈ 25 s each, step 2) were not recorded in files; the build times are from one run, the others are unmeasured.
Environment: python 3.11, numpy/scipy/pandas/pyarrow as installed in the world image (versions in `results/ENV.txt`).
Randomness: all seeds derive from hashes of their keys (`exp.seed_of`), see DESIGN §3 "Replication".
