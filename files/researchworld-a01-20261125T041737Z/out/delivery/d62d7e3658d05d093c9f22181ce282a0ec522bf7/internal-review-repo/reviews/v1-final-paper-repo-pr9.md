# Review: paper-repo#9 "Version 1: the paper" (main into final), head a16948d977b8

Document read: `document` branch, `main/document.pdf`, `built-from` = a16948d977b858d48390523c10243b6e20a72b9d (23 pages, NeurIPS 2026 template, 30 of 31 font objects embedded, the one non-embedded is the kit's own, as `venue.md` records).

## What I regenerated / checked
- Data: re-ran `code/fetch_data.py` into an empty cache; all 304 SHA-256 in `results/data_checksums.json` match (HELM v1.13.0 303 files + OLL parquet).
- Contract files: re-ran `code/make_results.py` from the committed raw outputs in a clean clone of a16948d; every `results/*.csv` is byte-identical (only `.meta.json` differ, by one field). `code/test_solvers.py`: 0 mismatches for linear, L_k, power-mean solvers. I did not re-run the raw resampling/ILP runs (hours); they are the experiment-repo's, reviewed there.
- Numbers: recomputed from `ratio.csv`, `ratio_ordinal.csv`, `summary.csv`, `s1_replay.csv`, `sstar_summary.csv`, `borda_bound_check.json`: R medians/ranges (HELM 0.55, 0.01–1.35, 18/19 below 1; OLL 0.255, 0–0.64), Spearman of π/g (0.38, p=0.11; 0.45, p=0.054), ρ/CFP ratios at HELM ranks 2–8 (0.08, 0.53, 0.00, 0.68, 0.78, 0.74, 0.71) and the 0.87–0.985 and 0.93–1.00 ranges, plurality/Copeland below the mean for all 19 targets (max R 0.35/0.29 HELM, 0.45/0.45 OLL), replay 0.28/0.19/0.53/0.10/0.04, s* shares at ranks 2–10 and 11–20, 923 brute-force instances, 0 violations. All agree with the text.
- Theory-implied invariant (Prop. 6, ρ_t ≤ CFP_Borda) on every row of `ratio.csv` (82 target rows, points): 0 violations; extremes (HELM rank 4, CFP 0.43, ρ=0; rank 2 R=1.35) are consistent with Prop. 4/5.
- Reference check: Chen et al. is in `starter_literature.md`; the other cited works are standard and match what the text uses them for. No reference to the excluded paper found.

## Per-claim conditions checked (claim-validity-audit)
- Price spans orders of magnitude (abstract, §5.1): all rules in `summary.csv`, both leaderboards, points and z. Holds. But see M2 (median set) and M4 (units).
- Points ≠ ranks, R not constant: HELM and OLL, points and z, ranks 2–20 and to 60; ties/field variants on OLL. Holds, range driven by two HELM targets (rank 2: g=0.07 points, rank 4: price 0.43), said in text.
- π/g predictor not supported: z and points, both nulls. Holds; honestly reported.
- ρ_t tight "on OLL and on HELM from rank 9": all targets rank ≥ 2 with positive price. OLL min 0.926; HELM ranks 9–60 0.87–0.985 (13% below). Holds. Explanation is post hoc and disclosed.
- "Cheap in points is not plausible in practice" (abstract, §5.3 title): see M3, not supported as worded.
- Mean is the dearest rule (§7): see M4.
- Observed-uplift replay: one leaderboard, 549 observational pairs, ranks 2–10 = 9 targets sharing one field; intervals overlap; text says so.

## Findings
**must**
- M1 Page limit (owner paper-repo). The main text is 9 pages plus two lines: lines 355–356 of the Limitations paragraph start page 10, above the References. `venue.md`: 9 content pages including figures and tables; over the limit "will not be reviewed". Trim two or more lines (e.g. fold Figure 1's caption, shorten §5.1) so that the References start on page 10.
- M2 One set of targets for the price medians (paper-repo). §5 says "targets at mean-rank 2–20; rank 1 costs nothing", R is over those 19, but the abstract/§1/§5.1/Table 4 medians (268, 140, 52, 15, 1.0; OLL 28.8, 6.0, …) are `summary.csv` medians over 20 targets, rank 1 included at price 0 (n_targets=20; e.g. the mean's median 267.9 is the mean of ranks 10 and 11 prices, while over ranks 2–20 it is 275.7). Either state "ranks 1–20" everywhere prices are quoted (and say rank 1 enters at 0) or recompute over 2–20 (experiment-repo adds a column; make the text, Table 4 and Fig. 1a agree). The "4.7 points on each of 57 tasks" follows.
- M3 Practicality claim overstated (paper-repo; experiment-repo if the wording needs another statistic). The abstract says cheap in points "is not plausible in practice" and §5.3 is titled "Cheap in points is not cheap in practice". The evidence is: the optimal Borda plan's largest uplift sits at the 0.88 percentile of observed uplifts (12% of observed fine-tunes exceeded it; the mean's is 0.76), Borda is feasible for 0.75 of targets at q = 0.9 (plurality and the mean 1.0), and 19% (Borda) against 28% (mean) of observed vectors make a top-ten OLL target first, with overlapping intervals (and 20% against 16% at half scale). That shows Borda is no easier than the mean with observed uplifts on OLL, not that its optimal plan is implausible: a fifth to a quarter of observed vectors do reach first place. HELM has no pairs. Rescope the sentence and the title to the measured statements (e.g. "observed fine-tune uplifts reach first place for 19% of vectors under Borda and 28% under the mean at ranks 2–10 on OLL"), or add the analysis that supports "implausible" (e.g. share of targets whose optimal plan exceeds the q = 0.9 cap on every touched task).
- M4 Unqualified quantifier (paper-repo). §7: the mean "is the dearest of the rules we price". True in points (HELM 268, OLL 28.8) but not in z-units, where the z-scored mean is dearer (HELM 23.0 vs 19.1; OLL 4.53 vs 1.52, Table 4). Say "in points".

**may**
- m1 Fig. 2: the two left panels are both labelled "(a)", the caption says (a) left/right and (b); relabel (a),(b),(c). Fig. 2b plots two quantities that both grow with rank on log–log axes; the caption concedes the correlation is no test. The informative object is ρ/CFP by rank (text, §5.2) and could replace it.
- m2 Figures 1–3 are small (panel text near 6–7 pt after placement) and Fig. 1a carries two panels plus a 12-row legend; the main findings read from the text more than the figures.
- m3 §7 "What sets the Borda price is the number of rank passes a plan needs …" is stronger than the evidence for the top HELM ranks (ρ/CFP 0.08–0.78 at ranks 2–8; rank correlation of R with ρ/CFP_mean 0.70). The next sentence qualifies it; make the first one conditional.
- m4 The paper lists as not done the nulls, field variants and heuristic baselines for plurality and Copeland, an OLL sub-task variant, and the paired HELM bootstrap. None carries a headline claim; the plurality/Copeland rows therefore have only the noise bootstrap. If budget allows, the Copeland/plurality field variants are cheap with the existing solvers.
- m5 42 of 480 OLL permutation-null Borda programs are unsolved; the band is conditional (disclosed). A longer time limit or a gap bound would remove the caveat.
- m6 The abstract holds 12 numbers; shorten it to the three findings and keep the figures in §5.

## Strongest objections a NeurIPS referee would raise, and what answers them
1. Novelty / significance: cardinal prices are elementary; the Borda ILP is a bribery-type problem; the headline empirical hypothesis (density predictor) fails; the explanation (ρ) is post hoc. Answer in the paper: it says all of this (§1, §6), claims the exact ordinal solver in score units, the measured rule dependence on two leaderboards and an honest negative result. I judge the contribution modest but real and honestly scoped; not a must.
2. Test behind the main claim: R is not constant — descriptive, from two leaderboards, 19 targets sharing one field; intervals over targets understate dependence. Answer: noise, family and task resamplings, permutation and factor nulls, and the paper's own caveat on dependence; adequate for a descriptive claim, not for generalisation, which the paper does not make.
3. Proxy validity: score-space uplift, static rivals, no training. Answer: stated in §2 and §7; caps from observed pairs address plausibility, with the M3 correction.
4. Baselines: exact optimum vs five developer heuristics (appendix C) — answered; none for plurality/Copeland (m4).
5. Certainty of numbers: intervals present and defined; M2 is the one place where the headline number's set is ambiguous.
6. Readability: dense but organised; M1 (length) must be fixed; m1–m2, m6 for presentation.

## Conclusion
Not approved at a16948d977b8. The research is sound, reproducible from the delivered files and honestly reported; four narrow fixes (M1–M4) remain, none needs new computation except possibly M2/M3 if the authors choose to recompute. I will re-review after a push to the pull request.
