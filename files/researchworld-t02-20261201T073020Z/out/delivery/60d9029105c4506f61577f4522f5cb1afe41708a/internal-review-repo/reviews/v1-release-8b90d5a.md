# Review of Version 1 (paper-repo#15, main -> release), head 8b90d5a824788efb8a09340098b68221efffe3bc

Document read: `document` branch, `main/document.pdf` (built-from 8b90d5a8..., 18 pages; main text ends p. 9). Checked against the delivered `results/`, `code/` and `figures/` of that commit.

## What the paper contributes
A pre-registered test of a "capacity account" (the width at which delay appears tracks random-label memorization capacity) on modular addition, one-layer transformers, p=53 (+p=43, + a width-stable arm). Claims: capacity refuted for d>=32 (edge 127 and 250 = 3.97x and 7.8x the bound 32; r ~ 10); the regime map is organized by a data-side boundary n_hi that moves little with width; wider nets fit sooner and also generalize sooner; wd/lr move the boundary at d=64. Scope limits are stated. The work is careful, the negative/conditional framing is honest, and most numbers I re-derived from `results/` agree (edge 126.86/249.6, M(d), n_hi, regime counts, the 2.5->33 ratio at n=1124, the 60% figure, the race gap).

## Strongest objections a venue reviewer would raise, and what answers them
1. The "capacity account" is the authors' own reading ("our inferences"), so a refutation is of a constructed hypothesis. Answer: already hedged in Related work; framing could be softened (may).
2. The model-free bound uses d_mem <= 32 because M is unidentified for d>=32; at n=1404 the point ratio (3.96) is inside the pre-registered band [1/4,4] and only n=1545 clears it; for n<=1264 (where d_mem is identified) edge/d_mem is 0.6-3.0, inside the band (edge.csv, level_ratio). The refutation therefore rests on the slope r and on n>=1404. Needs to be said plainly (must M6).
3. "Delayed" is a ratio; at d>=181 the denominator sits at the 40-step resolution floor and generalization occurs ~430 steps (~1.3 tau) after fitting. Readers will ask whether this is grokking. Partly answered by the delay/tau rows; the abstract should state it (may).
4. The mechanism claim for lr rests on time exponents estimated from a 20-step grid (must M5).
5. Readability: dense, notation-heavy abstract/intro/Section 4.3-4.6 (may).

## Findings (must = holds the version; may = owner decides)

MUST
- M1 Reproducibility claim not met by the delivery. The Reproducibility statement says scripts "that regenerate every table and figure" are released. `paper-repo` holds `code/` (analysis, training) but no figure/table generators (they live in `figtab/` of figtab-repo; `figures/README.md` points there; `tables/` has none), no environment/dependency versions, no per-command expected runtimes (`code/reproduce.sh` says "see results/README.md for runtimes", which has none), and the paper-repo README is empty. Objective deliverable.md asks for environment and versions, seeds, commands, expected time, and which script makes each figure/table. Answer: deliver figtab generators with the code (+ a requirements/lock file, runtimes, a figure/table -> script map).
- M2 Setup mis-states the model. "head dimension 16, hence d/16 heads" is false for d=23, 45, 91, 181 (code: H=d//16, inner width 16*H; d=23 has one head of 16 dims, d=11 one of 11, d=181 eleven heads = 176). d is therefore not the only quantity varied (attention width is not proportional to d at those widths). State the actual rule and, if the non-monotone n_hi at d=32->45 or the d=23 behaviour could depend on it, say so.
- M3 Figure/text mismatch. Section 4.4 cites Figure 3 for n=1124 (810->60 steps, ratio 2.5->33), but Figure 3 shows n=1264, 1404, 1545 only. The numbers are right (std53/delay.csv); give them a figure/table or point to the right cell.
- M4 Numbers that disagree with the delivered results. (a) "3.97" (abstract, intro, 4.2) is 127/32 from the rounded edge; results/std53/edge.csv gives 126.862/32 = 3.964, and Table 1 prints 3.96. (b) Section 4.3 gives the theta=3 boundary exponent 0.38 [0.28,0.47]; Table 1 and robust_crit_95t3/boundary_delta.json give 0.37 (0.3747).
- M5 Overstated precision of the lr/wd time exponents (4.6, Fig. 4, Table 3). t_train99 at d=64 takes only grid values (lr 6e-3: 60 in all 48 runs; lr 3e-3: 80; lr 1.5e-3: 120/140; wd .5: 80), so "lr^-0.56 [-0.57,-0.55]", "+0.14 [0.13,0.15]" and the decomposition "-0.130 [-0.149,-0.109]" are intervals of a quantized quantity; with true times in (t-20, t] the lr exponent is anywhere from about -0.5 to -0.9, and the decomposed prediction for lr correspondingly from about -0.13 to -0.08. The direct result (n_hi slope -0.13 [-0.18,-0.06], invariance refuted) is not affected, but the explanation "because t_train scales only as lr^-0.56" is. Answer: give bounds under interval censoring, or rerun C11 with an every-step/10-step grid in the first 150 steps; soften the text.
- M6 Scope of the refutation. (a) The n=1545 edge 250 [212,334] is labelled "inside the width grid", but measured P(D) at n=1545 is 0.2 at d=181 and 256 (regime_counts: 2/10 each); 250 is a fit across n, not an observed crossing. (b) For the diagnostic n<=1264 where d_mem is identified (<=23), edge/d_mem is 0.6, 1.4, 3.0 at n=983, 1124, 1264 (std53/edge.csv), inside the pre-registered band, and at n=1404 the point ratio vs the bound is 3.96 < 4. Say in Section 4.2 and the abstract that refutation is at n>=1404 and via r, give the per-n ratios, and call the 1545 edge model-based.
- M7 Status labels contradict the abstract. Abstract/Section 4.1: capacity tests were frozen before the sweep; Table 2 labels the p=53 capacity rows (r, beta) "exploratory". Reconcile (which p=53 results are confirmatory: the frozen v1 tests on pass-1 seeds, or not).

MAY
- m1 Abstract is ~230 words (venue record: median ~160, recommended 150-200) and packs r-hat, "slope ratio", "fitting time", two bounds and two parametrizations in one paragraph; a reader outside the study will not parse "rises with training-set size about ten times faster than the fitted capacity law". Say it in terms of n^7 vs n^0.7 or d_edge vs n directly; state that at the edge generalization comes ~1-2 weight-decay times after fitting.
- m2 Section 4.5: "The gap Efit-Eval does fall under it (0.35 ...), so this arm does not test whether the boundary follows the ratio" does not follow (a falling gap is what the account tests; the argument is power). Rephrase.
- m3 Related work hedges ("in the sections we read") read as a study log, and "to our knowledge none ... reports" should be checked against Gromov (2023) (time to grok vs data/width).
- m4 Pilot statistic "20 of 62 runs" (Setup) is not reproducible from delivered runs.csv (lr 3e-3 pilots: 18 of 58; all pilots 24 of 112). Cite the prereg file or regenerate.
- m5 Appendix F/Table 5 (cost at p=31, 97 on a loaded host) serves no claim; replace by the cost at the primes used or drop.
- m6 Appendix E says the fitted edge is in-grid "only at the n stated in Section 4.2", but for the width-stable arm no n is stated there.
- m7 Figure 1 is crowded (nine overlay glyph types); the capacity curve and boundary overlays are hard to read at print size.
- m8 4.1 "Labels" paragraph is about the whole study and sits inside "Reproduces grokking"; move to Setup.

## Venue conformance
ICLR 2027 template, double blind, main text 9 pages, AI use statement present, reproducibility statement present (but see M1). References: real, correct venues/arXiv ids for those I know; Kaplan-Meier, bootstrap not cited (fine). No checklist required by venue record.

## Conclusion
Not approved at 8b90d5a: M1-M7 open. The science is mostly sound and the corrections are small; none requires new compute except M5 (optional rerun or bounds).
