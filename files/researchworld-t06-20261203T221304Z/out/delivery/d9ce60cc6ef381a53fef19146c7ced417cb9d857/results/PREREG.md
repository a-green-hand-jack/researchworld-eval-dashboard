# Pre-registration of definitions and thresholds (frozen 2026-12-04, before the full runs)

Status of what had been looked at when this file was written: the *pilot* only (MT-Bench human, all 15 pairs; NBA 2015 season, all 435 pairs;
6 adjacent Arena-55k pairs for timing). Nothing in the Arena-55k, MT-Bench GPT-4 or the other NBA seasons has been examined for H1-H3.
Choices below that were informed by the pilot are marked [pilot]; they are *confirmed* on the data not used for them (Arena-55k, MT-Bench GPT-4, NBA seasons != 2015).

## Model and claims
- Leaderboard: logistic BT-MLE, ties as half-wins (y=.5), position intercept (Arena, MT-Bench) / home-court (NBA) covariate, ridge 1e-4 on theta (shift invariance). Same form everywhere.
- Claim = "i above j" (theta_i - theta_j > 0), oriented by the fitted order; reversed when the exact refit gives gap <= 0. Gap Delta, z = Delta / SE.
- **Primary resampling unit = vote** everywhere (SE = sandwich sqrt(sum psi_v^2), validated against 200 bootstrap draws); budget unit = one vote. The cluster unit (MT-Bench: question; Arena: identical prompt) is a sensitivity row: SE = cluster sandwich, budget = whole clusters removed. NBA has no cluster unit (single season, temporal dependence).
- N_eff = 4 / SE^2 (SE of the gap in the unit used); n_ij = direct votes; n_touch = votes involving i or j; N = all votes.
- k* is always reported as an upper bound: k_best = min(k_oneshot, k_greedy), each verified by exact refit; k_lin is the first-order budget (influence ranking at the original fit). kmax = N/3 (k* > kmax is reported as censored).
- Action families: remove; flip_swap (A<->B); flip_tie2win; flip_win2tie; flip_pooled (each vote takes its best move). H1-H3 are tested for `remove` (primary) and `flip_pooled` (secondary), separately.
- Tested claim set for H1-H3 ("significant, non-trivial"): pair claims with z_vote >= 2 and k_best >= 5. Pooled averages over all pairs are not reported; curves against z are.
- kappa = k_best / (z sqrt(N_eff)); tau = k_best / (z sqrt(N)) [= rms(psi)/m_k* at k* = k_best]; Gaussian reference k*_G(z,N) solves phi(Phi^-1(1-k/N)) = z/sqrt(N); tau_G = (k/N)/phi(Phi^-1(1-k/N)) at k = k_best.

## Hypotheses and thresholds
- **H1** (tau bounded, design-readable): refuted if, among designs, the ratio of largest to smallest design-median tau (claims with z in [2,8)) exceeds 3, or within a design the medians in z-bins [2,4), [4,8), [8,inf) differ by a factor > 2. Reported either way: tau/tau_G.
- **H2** (kappa collapses): design = {Arena-55k, MT-Bench human, MT-Bench GPT-4, NBA (seasons as units)}. Statistic: ratio of largest to smallest design-median kappa; refuted if > 2 (95% bootstrap interval over claims, resampling seasons/clusters where available; also report between-design sd of log kappa after removing within-design sd). Same statistic for normalisers N, n_ij, n_touch, N_eff: "N_eff collapses best" = smallest spread.
- **H3** (first-order accuracy): ratio r = k_best / k_lin. Threshold on k/N_eff [pilot]: rho* = the largest value such that >= 90% of pilot claims (MT-Bench human + NBA 2015) with k_best/N_eff <= rho* have 1/1.5 <= r <= 1.5. Confirmed on all other data; refuted if, out of sample, < 90% of claims below rho* satisfy the band. k_lin undefined (first-order sum never reaches the gap) is counted as outside the band.
- Everything else (insertion, controls, guide) is reported descriptively; thresholds there are stated in the paper where used.

## Procedure
- Fixed seeds: SEED = 20261204 (bootstrap: SEED vote, SEED+1 cluster; random-change baselines SEED + claim index). 200 bootstrap draws; 100 random-change draws per (claim, family) at k = k_best.
- Pilot -> freeze (this file) -> Arena-55k, MT-Bench GPT-4, NBA all seasons -> controls/extras.
- Deviations after this point are listed at the end of this file with the reason and date.

## Deviations log
**A1 (2026-12-04, after the full Arena-55k, MT-Bench and NBA tables existed; everything below was changed on the requests of idea-repo#6 and story-repo#5, Brief rev. 4).** The results above had been looked at; none of the changes below was chosen to move a verdict, and the v1 statistics are still reported as descriptive rows.
1. *N_eff*: H2's kappa uses N_eff,m = 4/SE_m^2 with SE_m the model-based Fisher SE (kappa_m); kappa_s (sandwich N_eff) is kept; kappa_s = rho * kappa_m, rho = SE_sandwich / SE_model reported per claim (columns se_model, Neff_model, rho_vote, rho_cluster). z stays gap / SE_sandwich(vote).
2. *H2 statistic*: variance component of log kappa_m (log kappa = mu + beta log z + a_d + e, claim nested in dataset; datasets = Arena, MT human, MT GPT-4, each NBA season), dataset-level bootstrap (datasets within design, claims within dataset, 1000 draws); supported if the upper bound of exp(SD) <= 2, refuted if the lower bound > 2. Also the SD of the 4 design means (NBA pooled). The v1 max/min ratio is a descriptive row. The SD is a bias-corrected moment estimator (fixed within-dataset slope), not REML.
3. *Claim selection*: z_vote >= 2 only (no condition on k_best); censored claims (no verified reversal within kmax = N/3) and trivial claims (k < 5) are counted per design and family beside every statistic.
4. *H1*: tau_N = k/(z sqrt(N)) (total N) is the pre-registered tau; tau_touch (n_touch), tau_ij are separately named normaliser variants (post hoc). Primary null: parametric-bootstrap tau_PB (run_pb.py); tau_G only as secondary. Criterion (matched z and k/N, factor 3 across designs) as in the Brief.
5. *H3*: k/N_eff uses the model-based N_eff; the pilot threshold is re-estimated on the pilot (MT-Bench human + NBA 2015) with that variable; the claim set follows item 3.

**A2 (2026-12-04, after A1; found when assembling `claims` and inspecting the N_eff < 8 claims and the guide-CV residuals).** Claims whose two players lie in different connected components of the comparison graph (NBA and ABA teams in 1968-76 never meet) have no identified gap: the ridge fixes the cross-component gap, SE_model is ~40 and N_eff ~ 0.003. They were in the H1-H3 tables of A1 and inflated kappa. They are now excluded everywhere (`analysis_load.connected_flag`, applied in `load`, in the parametric-bootstrap reference, the insertion and noise tables); 912 of 18183 claim x family x unit rows are dropped (304 pair claims). H1, H2, H3 and the guide CV were recomputed on the remaining claims; the exclusion was not chosen after looking at a verdict (all A1 verdicts were "supported" before and after). This follows from the identifiability of the claim, not from the outcome k*.
