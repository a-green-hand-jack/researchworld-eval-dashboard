# Deviations from ANALYSIS_PLAN.md / the Brief (and choices the plan left open)

1. **Significance SE.** The plan (written before the primary run) says the Wald z uses the SE from the fitted Fisher information. A pilot
   check on Arena-55k showed the model-based SE is about 22% larger than the battle-bootstrap SE once ties are scored as half-wins
   (half-win outcomes have less variance than the Bernoulli model assumes). **The results use the sandwich (robust) SE** for every z, for the
   attack objective "i significantly above j" (z <= 1.96) and for `ci_separated` comparisons; the model-based SE is kept as `se_model` in
   `conclusions.csv`. All runs that used the earlier SE were discarded and re-run. For the drop-ties convention the two SEs agree.
2. **Budget cap.** (One statement of the cap: the search cap is **0.5 x n_pair**, so k*/n_pair <= 0.5 by construction for every flipped row, a ceiling that can compress a slope where k*/n_pair is large (MT-Bench, small subsamples); the "5% of N" mark is **not** a search cap but is derived afterwards from the stored k* (`cap_summary.csv`: share of conclusions whose k* exceeds 5% of N); budgets above that mark are exact upper bounds found, not censored values.) The search runs to 50% of n_pair (plan, clarifying the Brief's "5% of n_pair or N"); the 5% mark is derived from the stored k*. The outline (§3b) states the cap as 5% of **N**; for the small designs that is a much tighter cap than ours (MT-Bench: 50% of n_pair is 25-30% of N). Nothing is censored at our cap except 2 MT-Bench GPT-4 rows (distance-5 pair, deletion), but under a 5%-of-N cap the share of MT-Bench conclusions that would be censored is 30-85% (P2 relabel 31-38%, P1 deletion 61-85%), against 0% for Arena and <1% for NBA: `results/final/cap_summary.csv` (`scripts/cap_summary.py`). Both are reported; budgets above 5% of N are exact upper bounds found, not censored values.
3. **Noise draws.** 300 draws per (k, pair) (plan said 200); k grid `experiments.k_grid` (18 geometric points up to 30% of N).
4. **NBA league filter.** `lg_id == "NBA"` is applied (the file also holds ABA games, which form a disconnected graph and make the fit singular).
5. **Gap bins of the decision rule** are on the *estimated* gap of each subsample (3-6, 6-12, 12-24, 24-48, 48-96 Elo), and "z slope near +0.5"
   is operationalised as [0.35, 0.65], "AMIP within 1.25" as the median of k_amip/k* in [0.8, 1.25]. Bins below 3 Elo are not analysed
   (k* of 1-2 comparisons; the noise of the estimated gap dominates). Only flipped (non-censored) conclusions enter the slopes; no censoring occurred in the Arena subsamples.
6. **Tier 2 status** is recorded in README.md (what is done and what is not).
7. **Greedy tightness.** On the 120 tiny instances the greedy attack equals brute force in 117/118 comparable cases (one case worse by 1) and
   missed a flip in 2 cases where an ill-posed single-comparison step blocked it; these are reported, not tuned away.
8. **C3 pair design (added after the outline's revision).** The first subsampling runs (`pairs=own`) take, at each N and draw, the pairs among the top-20 of that
   subsample's own ranking and bin them by the subsample's *estimated* gap; this selects on the estimate (regression to the mean) and lets pair identity vary with N.
   The outline asks for the same pairs at every N, binned by the full-data gap. `run_subsample.py ... fixed` does that (`pairs=fixed`; full-data ranks and gap; a
   pair already reversed in a subsample is `trivial`, counted as `trivial_share`, not in the slope). Both designs are reported (`pairs` column of `subsample.csv`, `slopes.csv`); the fixed design is the one
   the decision rule is read on. The synthetic control is run in both designs (its true gaps are known).
9. **C3 verdicts differ between the two designs; the synthetic control is read N-matched, and below 48 Elo no bin is resolvable.** In the fixed-pair design a pair whose order is already reversed in a subsample has no budget and
   drops out, so the retained subsamples have inflated gaps at small N; log(k*/n_pair) is biased up at small N and the slope negative. The synthetic BT control (same graph, tie rate and pairs; outcomes drawn from the full-data fit) has the same selection and none of the real-data structure.
   It was run to 2N and 4N; **`slopes.csv` carries the control restricted to Arena's N range (5k, 10k, 20k, 40k, full; 20 draws per size fixed, 30 own), `slopes_synth_extended.csv` the slopes over all 7 sizes**: using sizes beyond Arena's range for the comparison (as the first version of
   this file did) made the control's slopes about 0.1 less negative than they are at matched N (a posted version of this comparison, in `experiment-repo`#5, used the extended control and is superseded by `slopes.csv`/`slopes_excess.csv`).
   `slopes_excess.csv` = Arena minus synthetic per bin (approximate interval from the two bootstraps). `resolvable` = median k* of the bin at the smallest N (5k) >= 10 (`RESOLV` in `analyze_c3.py`): only 48-96 Elo is resolvable (Arena median k* 18 relabel / 32 delete at 5k); the 3-48 Elo bins have a median k* of 4-9 at 5k.
   `trivial_share` counts pair-draws already reversed in the subsample (status trivial, k* = 0), not k* = 1. Sensitivity (`slopes_excess_k2.csv`): the same excess on the pair-draws with k* >= 2 only (conditions on the outcome; k* = 1 is 2-8% of the real and synthetic draws in the fixed bins): unchanged to +-0.05.
   The pre-specified verdict is reported as computed; it is not changed by the control, which is read beside it.
