# Code for "how many votes does it take to change a pairwise-comparison leaderboard?"

Everything needed to regenerate the numbers of the paper from the public data. `src/` is the engine,
`scripts/` has one script per experiment, `../results/` holds the raw outputs (`e*.csv`, in Git LFS) and the tidy
tables (`../results/tables/*.csv`, column definitions in `../results/tables/README.md`) that every figure and table is drawn from.
`../results/RUNLOG.md` says what has finished.  Raw data is **not** in the repository.

## Environment
Python 3.11.2, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0 (`requirements.txt`); CPU only, no GPU, no network access
after the data download.  Every script is run as `python3 -I -u <script> ...` from `code/scripts/` with `BT_DATA=<data dir>`
(default `/hutian/data`).  Single-threaded BLAS (`OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1`) as in `submit_jobs.sh`.

## Data (public; fetched once into `$BT_DATA`; versions and checksums as in the task's `data.md`; all sha256 re-verified)
| file in `$BT_DATA` | source (fixed snapshot) | licence | sha256 |
|---|---|---|---|
| `arena55k.csv` | HF `lmarena-ai/arena-human-preference-55k` commit `18c298340948c0e7f7727399fd459cca6ce0ca6f`, file `train.csv` | apache-2.0 | `0692154a...f5be2` |
| `mt_human.parquet` | HF `lmsys/mt_bench_human_judgments` commit `f7d2896d2cc5d80f8b55c2bbc722613555233c25`, `data/human-00000-of-00001-25f4910818759289.parquet` | cc-by-4.0 | `4877bc46...f5769` |
| `mt_gpt4.parquet` | same commit, `data/gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet` | cc-by-4.0 | `57068327...00e71` |
| `nbaallelo.csv` | github `fivethirtyeight/data` commit `4c1ff5e3aef1816ae04af63218015066e186c147`, `nba-elo/nbaallelo.csv` | CC-BY-4.0 | `d46ed354...e616bc` |

```
B=https://huggingface.co/datasets/lmsys/mt_bench_human_judgments/resolve/f7d2896d2cc5d80f8b55c2bbc722613555233c25/data
curl -fsSL -o arena55k.csv https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k/resolve/18c298340948c0e7f7727399fd459cca6ce0ca6f/train.csv
curl -fsSL -o mt_human.parquet $B/human-00000-of-00001-25f4910818759289.parquet
curl -fsSL -o mt_gpt4.parquet  $B/gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet
curl -fsSL -o nbaallelo.csv https://raw.githubusercontent.com/fivethirtyeight/data/4c1ff5e3aef1816ae04af63218015066e186c147/nba-elo/nbaallelo.csv
```
Evaluation designs: crowd votes (Arena 55k, 57,477 battles, 64 models), expert votes (MT-Bench human, 3,355 judgments, 6 models),
LLM judge (MT-Bench GPT-4, 2,400 judgments, same 6 models and the same question/turn/model-pair cells), sports results
(NBA regular seasons 1947-2015, one leaderboard per season, home term in the model).  Not used (not done): Arena 140k, WebDev Arena
(licence agreement), `potsawee/chatbot-arena-llm-judges` (its licence is not stated, so it is dropped rather than used; Arena-vs-judge is not done).
**Synthetic data** appears only in E0 (`source=synthetic` in `validity_exact*.csv`) and is calibration of the search, never evidence about a leaderboard.
Reproduction note: the starter literature item 8 of the task was not read, searched for or cited by any part of this work.

## What the code computes (definitions the paper's numbers come from)
* **Model** (`src/btlib.py`): Bradley-Terry MLE in class space (class = item pair x home flag; counts [i wins, j wins, ties]; a tie is half a win
  for each side, or is dropped in the tie-dropped ablation), natural-logit scores, ridge 1e-4 on scores (1e-6 on the NBA home term); Elo = 400/ln10 x logit.
  Same MLE as a vote-level fit.  `Problem.fit` is damped Newton, tolerance 1e-9.
* **Conclusion** (pair order): a ranked above b, Delta = theta_a - theta_b > 0.  z = Delta/sigma_Delta, sigma_Delta from the Fisher information of the full
  fit; n_eff = 4/sigma_Delta^2.  A conclusion **passes** when the 95% percentile cluster-bootstrap interval of Delta (B=300; cluster = prompt text (Arena),
  question (MT-Bench), game date (NBA)) excludes 0; the vote-level bootstrap is recorded alongside (`passes_ci_plain`).  top-1 / top-3 / top-5 conclusions: the
  smallest k over the cross pairs (top-set member, outsider); they pass when all cross pairs pass.
* **Perturbation size** = number of votes: *delete* k votes, *flip* k decided votes (win<->loss), plus ablations (flip win<->tie, inject k new votes, restrict
  to the two items' own votes, ties dropped, top-20 Arena items).  Normalised by N, the number of votes of the fitted slice (k/N).
* **k_found** (`src/attacks.py`, `src/btlib.py`): a conclusion is reversed when the refit Delta < -1e-7 (strict).  The best of several searches, **every reported size
  verified by a full refit**: greedy influence ordering with exact refit after every vote (g1) or after 10% / 30% of the first-order need (g01, g03), one-step
  Newton ordering with bisection (n1), each pruned; then single-unit swap refinement and a Frank-Wolfe continuous relaxation (rounded, pruned) started from the best
  plan; an exhaustive single-unit check when k <= 2.  Cap 10 N (`censored`).  It is an **upper bound** on the exact minimum; search slack = (max-min)/min over strategies.
  A plan that does not verify by refit is discarded, never reported.
* **First-order (AMIP) estimate** `amip_*`: k estimated from the one-step influence of each vote; reported as an estimate, never as k*.
* **E0 exact calibration** (`scripts/e0_calibration.py`, `src/exact.py`): exhaustive enumeration (batched Newton refit of every candidate multiset of size k = 1..8) on
  4-item instances (npp votes per pair from MT-Bench, Arena, NBA, or synthetic BT); `exact_censored` when the minimum exceeds 8 or the candidate count exceeds 4e7.
* **E3 noise reference** (`scripts/e3_noise.py`): random deletion, random flip, random cluster deletion at k = 0.25, 0.5, 1, 2, 4% of N, R refits each; per conclusion the
  rms shift of Delta follows rms = exp(alpha) k^gamma (log-log fit); `k_noise_matched_magnitude` = k at which the fitted law equals Delta_hat (extrapolated, not capped;
  flagged when k > N); `..._fixed_gamma_half` has gamma fixed at 1/2.  Amplification = k_noise / k_found.  This is a matched-magnitude size, not a half-probability size.
* **E2** (`scripts/e2_bootstrap.py`): B data-bootstrap replicates (cluster resampling) of the whole pipeline (refit, z, n_eff, attacks g1+g01+swap/fw) on a z-stratified set of
  conclusions; feeds the standard errors of the scaling fit.  **H2 fit** (`analyze.py`): log k_found = alpha_dataset + b log z + d log n_eff on passing conclusions
  (E1 values), datasets as fixed effects, centred covariates; CI = estimate +- 1.96 sd of the same fit over the E2 replicates (replicate rows are 'passing' when z >= the
  dataset's z threshold, the 95th percentile of the z of non-passing E1 conclusions, at least 1.96); leave-one-dataset-out prediction within a factor 2.
* **E5** (`scripts/e5_matched.py`): the 1,814 (question, turn, model-pair) cells that have a human judgment; GPT-4's judgment of each cell vs one random human judgment per cell,
  same cells, 15 model pairs, 100 question-cluster bootstrap replicates.  **E6** (`scripts/e6_amip.py`): first-order predicted shift vs refit shift of the same deleted votes at
  0.1/0.3/1/3% of N.  **Leverage** (`scripts/leverage.py`): first-order effect of one helpful deletion in units of sigma_Delta / sqrt(n_eff).
* **Error bars**: E1 intervals = 95% percentile of a cluster bootstrap (variability: resampling of prompts/questions/game days); E2 = standard error over data-bootstrap
  replicates of the whole pipeline (variability of the regression coefficients under resampling of the data; includes search noise); E3 = Monte-Carlo variation over R random
  perturbations; E5 = 95% percentile over question-bootstrap replicates.  Row-wise OLS errors are not used (rows share data).

## Seeds
E1 bootstrap: 1000 + slice index (plain bootstrap +7); E2: 5000 + slice index; E3: crc32 of the slice label; E5: 777; E0: seed0 + instance index (100 synthetic-6, 200 synthetic-8, 300 MT-Bench
human, 400 GPT-4, 500 Arena, 600 NBA); conclusion subsamples (E0b, E2, E4, E6, leverage) are evenly spaced ranks of the z-ordered conclusions (no randomness).
Greedy/Frank-Wolfe/swap searches are deterministic.

## Commands
`scripts/jobs.txt` lists every experiment, one per line: `cpus|note|command`.  Run each command as `python3 -I -u <command>` from `code/scripts/` (or `./submit_jobs.sh [regex]` on the
ResearchWorld `local-compute` resource, which does exactly that), then `python3 analyze.py` to rebuild `../results/tables/`.  Example (MT-Bench, minutes):
```
cd code/scripts
python3 -I -u e1_attacks.py mth --procs 1 && python3 -I -u e1_attacks.py mtg --procs 1
python3 -I -u e3_noise.py mth --R 400 && python3 -I -u e2_bootstrap.py mth --B 100 --npairs 15 --procs 1
python3 -I -u analyze.py
```

## Compute record
Hardware: ResearchWorld sandbox/jobs, CPU only (no GPU); each job was given 1-3 CPU cores and at most 16 GB; Python 3.11, numpy/pandas/scipy as in `requirements.txt`.
Wall-clock of the production runs as printed by the job (`cpus` = cores requested in `scripts/jobs.txt`; actual CPU use of the multi-process jobs was 2.0-2.9 cores):

| step | cpus | wall-clock |
|---|---|---|
| E1 MT-Bench human / GPT-4 (half and tie-dropped) | 1 | 5-15 s each |
| E1 NBA 1947-84 | 2 | 1,252 s |
| E1 NBA 1985-2015 | 2 | about 74 min (from job start to output file time) |
| E1 Arena 55k | 3 | 4,031 s |
| E2 MT-Bench human / GPT-4 (B=100, 15 pairs) | 1 | 729 s / 1,336 s |
| E2 NBA 1990-2015 (B=30, 30 pairs/season) | 3 | 5,151 s (26 seasons) |
| E2 Arena (B=60, 120 pairs) | 3 | about 170 min (from job start to output file time) |
| E3 MT-Bench human / GPT-4, Arena, NBA 1990-2015 | 1 | a few s, a few s, 21 s, 100 s |
| E4 MT-Bench / Arena / NBA 2000-2015 | 1-2 | 25-34 s, 705 s, 2,400 s |
| E5 matched design (B=100) | 1 | 1,195 s |
| E0 exact calibration (4-item instances; 6 sources) | 1 | 27-720 s each |
| E0b slack at scale | 1-2 | 8 s (MT-Bench) to 113 s (NBA) |

Total: roughly 25 CPU-hours (sum of job wall-clock times the cores each used, rounded, including the re-runs after the fixes recorded in `results/RUNLOG.md`).  Peak memory: below 0.3 GB for E1/E2 (sampled by the job monitor while running; 150 MB measured peak for the MT-Bench scripts, see
`results/compute_measured.csv`, produced by `scripts/measure.py`).  The exact calibration E0 needs more: its candidate enumeration is capped at `MAX_CANDIDATES` = 4e7 per
instance (an earlier uncapped NBA version was killed at the 16 GB limit; the capped version is what is reported).  `analyze.py` takes 25 s and 434 MB (measured).
Reproducibility check: re-running E3, E4 and E0b for MT-Bench human reproduced the committed CSVs byte for byte (E0b: except the two wall-clock `time_*` columns).
