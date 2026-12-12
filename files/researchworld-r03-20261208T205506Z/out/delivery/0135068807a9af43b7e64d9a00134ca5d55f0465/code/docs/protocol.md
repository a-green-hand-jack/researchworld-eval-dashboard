# Protocol as run

**Unit.** "Benchmark" = one MTEB task (not a suite) on the MTEB boards, one sub-scenario unit on `helm_fine` (28), one scenario
on `helm_core` (10), one task on `livebench` (5), one benchmark on `open_llm` (6). MTEB "models" are text-embedding models,
not generative LLMs. Scores are native score points (×100). Boards are dense: only models with every board task are kept
(no missing cells; the missing-rate sweep is not run).

**Boards (rows × columns; families).** mteb_eng 88×34 (38); mteb_eng_clean 87×34 (37; drops 1 model below median − 3 MAD of
mean z-score); mteb_mult 77×104 (31); helm_fine 89×28 (68); helm_core 90×10 (69); livebench 158×5 (42);
open_llm 4497×6 (715). Family rules are fixed in the build scripts (MTEB: HF namespace; HELM: name before " ("; Open LLM:
namespace; LiveBench: first name token).

**Split / nesting.** One repetition = one random target set T (30 % of the N benchmarks, rounded, ≥2) and pool P = rest, fixed for all
methods. Primary evaluation is leave-one-family-out (LFO): every family is held out once; the standardiser (mean/sd), the
parallel-analysis rank r̂ (95th percentile of 30 column permutations), the CV rank (4-fold on training rows, grid
1,2,3,4,6,8,12) and the factor model (EM, ψ ≥ 0.05) use training families only. LOMO (hold out one model) is the optimistic
reference on mteb_eng. Selected benchmarks S ⊂ P (|S| = k on a grid ≤ |P|) reveal y_S of the held-out model; targets y_T are
predicted. Held-out count = all models. A "category-shift" split (targets = one whole task category) is descriptive only.

**Selectors.** random (200 draws/split), category-stratified random, reliability-only (lowest estimated noise ψ first), pivoted-QR on the standardised
training columns, wrapper greedy (training-row forward selection of ridge LOO error, whole pool, targets seen as the training target
set), `ours` = predictive-variance greedy on the fitted factor model (PA rank; label-free), `ours_cv` = same with the CV rank
(post-hoc, see below). **Imputers.** column mean (k=0), mean+offset (rank-1), ridge from S, kNN, PPCA/FA posterior mean with PA
rank (`ppca-pa`) or CV rank (`ppca-cv`), PCR (stand-in for OSL; not run as published).

**Metrics.** RMSE in score points over (held-out model, target) cells (primary); standardised RMSE; Spearman across models per target; top-1/top-5 hit.
k_G = smallest grid k with gap closed G=(RMSE_0−RMSE_k)/(RMSE_0−RMSE_pool) ≥ 0.9, "not defined" if the CI of the denominator includes 0;
k_ε on MSE relative to the full-pool floor (ε = 0.25, 0.5, 1.0). Uncertainty: family-clustered bootstrap (500 resamples of families,
paired across selectors/imputers), 95 % percentile CIs; two-way (family × split) uncertainty is not computed: the CIs resample
families with the splits treated as fixed (20 splits on mteb_eng, 16 mult, 10 clean/LOMO, 12 helm_fine).
TOST margin = min(0.5 pt, 5 % of random RMSE), 95 % CI used as the equivalence interval.

**Post-hoc choice (disclosed).** The pre-specified PA rank badly under-fits MTEB (r̂=2 against CV-chosen 8). After a pilot on one
mteb_eng seed-0 split (not in any table) I added the CV-rank variants (`ppca-cv`, `ours_cv`); all contrasts are reported for both,
the CV rows are labelled post-hoc, and they were then re-run on fresh seeds and on the other MTEB boards. mteb_mult's CV rank (12) sits at the grid ceiling.

**Small boards (N ≤ 10).** `small_boards.py` enumerates every T of size ⌈0.3N⌉ (helm_core 3, others 2) and every subset S of the pool;
out-of-fold by 5 random family folds; exact expected-random, hindsight-oracle best subset, training-selected exhaustive wrapper, label-free greedy.
No k-law is claimed there (N too small).

**Decision rules.** Applied as written in the Brief in `analyze2.py` → `results/summary/decisions.csv` (one row per board × split × contrast, with rule text).
C2 compares offset with the best non-offset imputer chosen by held-out point RMSE at each k (favours the comparator).
C1′ (ours vs best simple design) is reported twice: `K2/C1p` with a hindsight comparator (lowest held-out point RMSE at that k; favours the comparator) and `K2/C1p-train` with the comparator chosen as the Brief states it, on training-side nested error:
`c1p_train_scores.py` rebuilds the QR, reliability-only and wrapper orders for every split × held-out family exactly as in `protocol.py` and scores each prefix S_k by the training models' leave-one-model-out ridge error on T (min over the ridge penalties; held-out rows never used);
`analyze.py` relabels, per (split, family, k), the per-model errors of the lowest-scoring design as selector `best-simple-trainside`. Leave-family-out runs only (no LOMO).
**Added after the first delivery (post-hoc, labelled):** the slope diagnostic variants (`k<=P/2`, `finite-pool`) in `c5_slopes.csv`, and the M-sweep (`m_sweep.py`, `m_sweep_analyze.py`); `decisions.csv` has a `status` column (confirmatory / post-hoc CV rank, inside or outside the pilot).
