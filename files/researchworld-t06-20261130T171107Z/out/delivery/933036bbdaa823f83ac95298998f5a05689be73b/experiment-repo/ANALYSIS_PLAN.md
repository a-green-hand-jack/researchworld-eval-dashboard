# Analysis plan (analysis role) — fixed BEFORE any k*, flip or bootstrap result on real data was computed

Written 2026-11-30 after: downloading the data, checking sha256 (Arena-55k and NBA match `data.md`), and looking at column names/value counts (n rows, label vocabularies) only. Anything below that is changed later is listed in `PLAN_CHANGES.md` with the reason and flagged "post hoc" in the paper.

## 0. Question and scale
How many comparisons must change before a BT leaderboard changes its top-1 (F1), and does that number depend on the evaluation design beyond crowdedness (z-gap) and information (I)?

Model (all designs): logit P(y=1 | cell c) = x_c·β, β = (θ_1..θ_m, h). Arena/MT-Bench: x = e_i − e_j (no home term); NBA: x = e_home − e_away + e_h. Outcomes y ∈ {1, ½, 0} (ties = half-win, both directions). Loglik = Σ_c Σ_y n_c(y)[y log σ(x_c·β) + (1−y) log σ(−x_c·β)] − (λ/2)‖θ‖², λ = 1e-3 (identifies the mean; no penalty on h). The likelihood depends on data only through cell counts n_c(y) (votes independent given the model); a perturbation is a change of the integer counts.

Quantities (per leaderboard, per challenger c vs top item t = argmax θ̂ on the full data):
- Δ = θ̂_t − θ̂_c; Var(Δ)_model = vᵀH⁻¹v (v = e_t − e_c, H = Hessian incl. ridge); I = 1/Var; SE = 1/√I; z = Δ√I.
- k* = smallest number of votes whose removal (arm RM), outcome flip (arm FL) or insertion (arm INS) makes θ̂_c > θ̂_t after exact refit. Reported as **upper bound** (greedy / local search) unless an exact value is stated.
- F1 headline = min over challengers (exact search for the 5 challengers with smallest first-order predicted k*; the rest are screened by that prediction). F3 = fixed pair (rank 1, rank 2) and (rank r, r+1), r ≤ 5, reported separately.
- k*/n; noise-equivalent budget B = k*/√I; constant c = k*/(z√I) (log c is the design-comparison quantity). B-vs-z collapse is by construction and is not used as a test.

## 1. Methods
- **Greedy (baseline = AMIP-style influence + exact refit)**: u = H⁻¹v; first-order gain per vote of a cell; remove (or flip / insert) in descending gain, batch size ⌈½·Δ/g_max⌉, exact Newton refit, repeat until flipped; back off along the order by bisection to the smallest flipping prefix.
- **Local search (LS)**: from the greedy solution, cell-level swap moves (move one perturbed vote to another cell) accepted if the refit margin Δ decreases; after convergence try removing one perturbation; iterate while a smaller flipping set is found. LS ≤ greedy by construction.
- **Exact**: (i) exhaustive enumeration on synthetic instances (m = 3–4 items, ≤ 60 votes); (ii) on MT-Bench's 6 models, a continuous relaxation (LP in removal counts for a fixed target β, outer multi-start search over β with θ_c = θ_t) gives a lower-bound-type value; the bracket [relaxation, LS] is reported, and called "exact" only if they coincide after integer rounding.
- **Controls/baselines**: random removal at equal k (200 draws; flip rate at k* and 10k*); rigging-style insertion (target c always wins against opponents drawn as the existing battle pair frequency; mean k over 20 seeds); Arena-style bootstrap CI (B = 200 vote-level resamples; "statistical tie" = 95% CIs of t and c overlap); online Elo (K = 4, 20 random orders) in the aggregator ablation only.
- **Noise arm**: vote-level and cluster-level bootstrap (B = 200), split-half (200 splits, by cluster), random flips of k votes. For each pair in F3: P_flip = fraction of resamples reversing the full-fit order.

## 2. Data, units, replicates
| design | data | n | unit (cluster) | replicates |
|---|---|---|---|---|
| crowd votes | Arena-55k human labels (3-way) | 57,477 | prompt | (a) full data, 64 models, 10 disjoint random folds; (b) matched grid: m ∈ {6, 30} random model subsets × n ∈ {1.2k, 2.4k, 6k} battles, 40 replicates per cell (subsets with < n battles redrawn); seeds fixed |
| expert votes | MT-Bench human judgments (6 models; turn 1 and 2) | 3,355 | question (80) | 40 draws of one human vote per (question, turn, pair) key; 8 categories (10 questions each); question bootstrap |
| LLM judge, matched | MT-Bench GPT-4 pairwise ("tie (inconsistent)" counted as tie) on the same keys; Arena-55k single-turn battles (49,938) relabelled by LLM judge | — | question / prompt | same keys, same n as the human arm |
| sports | NBA regular seasons from `nbaallelo.csv`, `_iscopy == 0`, 63,157 games, home term h | ≈1.2k/season | game | seasons with ≥ 20 teams (primary); all seasons exploratory |
Judges for Arena: primary = Meta-Llama-3-70B-Instruct (positional-debiased "prob-avg" argmax, A/B/C→win/loss/tie); five more (Qwen2-72B, Athene-70B, Mixtral-8x7B-Instruct, Mistral-7B-Instruct-v0.2, Llama-3-8B) are robustness only. Licence of the judge data is undeclared (caveat recorded). No timestamp exists in Arena-55k, so time slices are not available; disjoint random folds are used instead. Arena-140k, WebDev: exploratory, only if time.

## 3. Hypotheses and decision rules (confirmatory)
- **H1 (noise ↔ z)**: per design, median ρ = SE_cluster/SE_model over replicates; refuted in a design if median ρ ∉ [1/1.5, 1.5]. Calibration: slope of probit(P_flip) on −z_model, reported with replicate-bootstrap CI (descriptive).
- **H2 (design effect)**: Primary contrast = difference in mean log c between designs (F1, RM arm), matched on (m, n) where designs overlap (Arena grid cells vs MT-Bench / NBA sizes), 95% CI by bootstrap over replicates (replicates are not independent of each other: this CI covers sampling variability within a dataset, **not** variability across datasets of the same design; one dataset per design except sports). Verdict: "no design effect" iff the CI ⊂ [−log 1.5, log 1.5]; "design effect" iff the CI excludes the interval entirely; otherwise "undecided" with the achieved CI width. Secondary: OLS log k* ~ α_design + β₁ log z + β₂ log√I (slopes tested against 1).
- **H3 (same battles, different labeller)**: paired contrast of log c, and of z-gap (top-5 adjacent gaps in z units), human vs judge on identical keys/battles with equal n; same equivalence rule (±log 1.5); additionally agreement of top-1 identity.
- Exploratory (labelled so): aggregator ablation (BT, Davidson ties, win-rate, Elo), F2/F4, categories, 140k/WebDev, additional judges, all-season NBA.
- **k\* is a statistic**: for each headline leaderboard (Arena full, MT human, MT GPT-4, three NBA seasons) recompute k* on 50 cluster-bootstrap resamples and report the spread.

## 4. Validation (C0), before real-data claims
Synthetic BT (declared synthetic): true θ from a given spread, m ∈ {3,4} (exhaustive exact) and m ∈ {6, 30} (greedy vs LS gap); report the gap greedy/LS/exact and the coverage of vote-level 95% CI for fixed pairs. If greedy exceeds exact by > 25% median, LS/exact becomes reference and k* is called a bound throughout.

## 5. Reporting
Every table row carries: dataset, label type, m, n, unit, seed range, arm, solver. Outputs go to `results/*.csv|json`; one script per figure/table is listed in `REPRODUCE.md`. Null/undecided verdicts are reported as such.
