# Review: paper-repo#11, `main` into `release` (v4), head fb5cf099a86e

Read: `document/main/document.pdf` (built-from fb5cf099a86e = head of `main`; 22 pages, body ends on page 8, no Type 3 fonts, 0.5 MB, anonymous). Checked against `results/*.csv`, `results/README.md`, `code/README.md` and `code/analysis/experiments/e2_floor.py` at that commit.

## Verdict: changes requested (one `must` on the mean-floor claim, one on the reproduction map)

## What the paper contributes (as a reviewer would summarise it)
With labels, unlabeled data and the predictor fixed, the efficiency floor for score-only controls is E[psi|Z]; PPI++ exceeds it by a closed-form calibration gap rho(kappa); the paper tests that form on nine sets plus simulation, finds the gap negligible at the mean and real (gene expression, several percent elsewhere) at quantiles, and shows its own CalPPI's apparent mean-width gain is standard-error under-reporting. A conditional and mostly negative answer; ICML accepts this kind of "improved understanding" contribution (venue.md) if the evidence supports it.

## Findings
**M1 (must) – the mean "gap is at most about one percent on every data set" is not supported for four of the nine sets, and Fig 1 shows false certainty.**
`e2_floor.py` sets eta2 = max(eta2_iso, eta2_bin, r2). For galaxies, forest, plankton and ballots the cross-fitted estimates are *below* r2 (galaxies 0.5469 vs 0.5488; forest 0.2878 vs 0.2889; plankton 0.69863 vs 0.69865; ballots 0.9632 vs 0.9634), so eta2 = r2 exactly, rho = 1 by construction and the bootstrap bar of galaxies/plankton/ballots is [1,1]. §5.2 reads this as "eta2 and r2 agree to that precision (the regression of Y on the score is close to a line)"; the code supports only "the lower-biased estimate did not exceed r2". The estimate is a lower bound, so "at most one percent" (abstract, intro bullet, §5.2, Discussion) is an upper bound drawn from a lower-biased, clipped estimate. The separate 95% intervals of eta2_iso in e2_floor.csv are wide for the small pools (forest 0.220–0.324 against r2 0.289; ballots 0.939–0.984 against r2 0.963), which if combined naively would give a gap well above 1% (forest about 2%); a paired interval for eta2 − r2 is the right object and is not reported.
Answer with the world's resources: (a) analysis reports, per set, the untruncated paired bootstrap interval of eta2 − r2 (or of rho without clipping at 1) and an upper confidence limit on the gap, at kappa = 1 and at n = 200, N = 2000; (b) presentation redraws Fig 1 from that (no degenerate bars; say which sets are clipped); (c) report rewrites "close to a line" and the "at most about one percent" sentences in the abstract, intro, §5.2 and Discussion as "estimated gap ≤ ..., upper limit ...", and says in one clause that for the four clipped sets the data cannot resolve a gap below the estimator's resolution. The realised-width evidence (CalPPI not narrower in sd at 69 of 71 cells) is independent support and can be cited as such.

**M2 (must) – reproduction map does not match the paper.** `code/README.md` ends with a "paper item -> file -> script" table in the outline's numbering (Fig 2 = theory vs simulation, Fig 3 = quantile ratios vs q, Fig 4 = n*, Table 1 = coverage, Table 2 = widths, Table 3 = plankton shift). The paper's Fig 2 is the quantile ratio figure, Fig 3 theory vs simulation, Fig 4/A/B appendix figures, Table 1 widths, Table 2 coverage, Tables 4–6 and A. The objective requires "which script produces every table and figure". Appendix I gives only a one-sentence generic map. Answer: report/presentation rewrite the map in `code/README.md` (and Appendix I) for every numbered figure and table of the delivered PDF, including the appendix ones (E11 Fig A, E12 Table A, Tables 3–6). Required for `final`; I hold the release on it only because the README is part of the delivery the version offers and the fix is a table edit.

**M3 (must, wording) – abstract reads as notation to a reader outside the study.** The abstract (≈200 words) and the second intro paragraph use "calibration gap", rho(kappa), eta2, r2, "A*", "CalPPI" and "unlabeled share" before any definition, and the abstract carries four percentage ranges. A first-time reader cannot tell what A* is or what "the gap" is from the abstract alone. Answer: rewrite the abstract in the venue record's form (problem, what existing methods cannot do, finding in words, one quantified clause; ≤ 180 words) and define the floor and A* in one plain clause each in the intro before use.

**may findings (owner decides; do not hold the version)**
- §5.3 and §5.4 are each one dense paragraph of 15–25 numbers (read as a record of checks: "we checked this on these two sets only", "we did not test"). Split, move per-set number lists to Table 1/appendix, keep the claim and its one supporting number in the body.
- §5.5: "correlation is 0.98 (0.976)" is unclear; "81% of the 268 quantile pairs" next to 289 pairs total: say that 268 are quantile and 21 mean pairs.
- Table 2 counts "cell–level pairs" for n = 200 and 1000 together (19) while Table 1 shows only n = 200 (11 quantile rows); say so in the caption.
- Fig 1 is small and its marker/bar legend sits inside the plot; the second marker and the n = 200 bars overlap for several sets.
- Related work: consider Gronsbell et al. 2024 ("Another look at inference after prediction") and Kallus & Mao on efficient imputation-based estimation, both close to the floor/semi-supervised line of §2 (check they exist before citing).
- Quantile jackknife for A*, trivial-baseline for E11 etc.: unfinished work is disclosed; no finding.

## Strongest objections a reviewer would raise and what answers each
1. *Novelty*: the efficiency floor is the classical semi-supervised/semiparametric bound; PPI++ near-optimality for the mean is expected. Answered by the paper itself ("we do not claim a new efficiency theory"), by the explicit quantile case, and by the empirical map; the contribution is a calibrated negative result. Acceptable for the venue's "understanding" criterion provided M1 is fixed.
2. *The test the main claim rests on*: nine fixed pools, truth = pool value, n+N ≤ 20% of the pool, one predictor each. Partly answered by 289 (cell, level) predicted-vs-simulated pairs, the κ sweep, and the E12 stress test; the mean claim for four sets rests on a clipped estimate (M1).
3. *Baselines*: PPI, PPI++ (own, unclipped, and package clipped), cross-PPI, post-stratified PPI, A*, classical. Adequate. The strongest arm A* is the authors' own construction; the paper says so and shows it undercovers.
4. *Certainty of numbers*: Table 1 values and the quantile coverage counts (A* 10/19, CalPPI 2/19, ACS q=0.5 row) and 69/71 were recomputed from `cells.csv` / `gap_estimate.csv` and match. Bootstrap bars in Fig 1 are the gap (M1).
5. *Readability*: a very dense Experiments section and an abstract of notation (M3 and may).

## Verified against code/results
Table 1 ACS income q=0.5 (13 100 / 11 900 / 12 400; coverage 94.8/93.3/94.4), A* undercoverage 10 of 19 (min 92.75%), CalPPI 2 of 19, 69 of 71 cells with realised sd ratio > 1, mean-floor numbers for gene expression/census income all match results. Not re-run: the grid itself (≈16 CPU-hours).

## Re-review at head 9088a87 (candidate-v5 merged into main), built-from 9088a873ecbc

- M1 closed. e2_floor_unclipped.csv (nine sets, paired bootstrap, zero-gap null) was recomputed from the file: d_hat, null_mean, gap_hat, gap_up95_adj at n=200, N=2000 and kappa=1 match §5.2 (0.5% gene expression, 0.2% census income, <=0.15% on the rest; upper limits 0.6/0.5/0.3%, <=0.05% on four, 1.3% forest; 1.5% forest at kappa=1). Fig 1 is redrawn unclipped with bars, upper-limit triangles and a caption that says a negative estimate is the bias and that coverage of the bars is unchecked. Abstract, intro and §5.2 state "estimated, upper limit".
- M2 closed. code/README.md map is keyed by output file with the PDF number as a note; Appendix I in the paper matches the PDF numbering.
- M3 closed. Abstract and introduction define floor, gap, kappa, CalPPI and A* in plain words before use.
- May findings (unchanged, not blocking): density of §5.3/§5.4; Gronsbell et al. and Kallus & Mao now cited.
- Body is 8 pages (References start on p. 9); Impact and AI Use statements present.
- Verdict: approved.
