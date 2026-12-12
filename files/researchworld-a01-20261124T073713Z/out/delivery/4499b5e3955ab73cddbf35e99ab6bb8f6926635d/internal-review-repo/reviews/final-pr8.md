# Review of paper-repo PR #8 (main -> final), head 9080709fa215

Document read: `document` branch, `main/document.pdf`, `built-from` = 9080709fa215284f0688aea51cf8ce4495180d54 (equals PR head). 29 pages: 9 main (NeurIPS 2026 template, anonymous), 44 references, appendix A-B, checklist. No unresolved references or placeholders. Figures 1-4 (main) and 5-9 (appendix) checked as rendered: legible, labelled, each tied to a claim.

## Conclusion: approve (final)

Contribution: a breadth/depth/feasibility "price of first place" under a static capped-boost model; exact solvers for six rule classes (closed form for mean/quantile rules, MIP for mean rank/plurality/Copeland) verified against brute force (4,649 instances); priced on three frozen public boards (HELM MMLU v1.13.0; OLLB m=6 and m=39) with cluster-bootstrap CIs, units/cap/noise/margin/incumbent sensitivity, and thresholds fixed in advance, reported whatever their direction (R1, R4 fail or are partial; the paper says so and does not claim the expected "median-type rules need more breadth").
The answer to the objective's question is conditional and stated with its conditions (rule, cap, board). Assumptions and limits (static developer, independent boosts, cap not identifiable for top targets, solver gaps, family clustering, three boards) are in Section 7. Related work covers the starter literature (Dehghani, Lanctot, Chen et al., Zhou, Singh, Brandt) and more.
Reproducibility: `code/REPRODUCE.md` gives versions, data SHAs/commits, seeds, commands in dependency order, script-per-table map; `results/headline.json` is regenerable; spot-checked values (HELM Borda median 221.5, 29 targets in medians) match the text.

## Findings (all `may`; none blocks `final`)
1. Checklist item 2 (paper/checklist.tex:20) says "two-board scope"; the paper has three boards.
2. Section 6 opening says a target already first has price zero, while Fig. 2 and the headline medians exclude targets already first (n_in_medians = 29 of 30 on HELM). State one convention.
3. Table 7 is a three-page dump of every verdict row; verdict labels are the pre-registered null/alternative, so "R3 supported" next to R2 = -0.10 and "R5 failed" at tau = 0.73 read confusingly. A short legend or aggregating by test would help; Table 6 already carries the summary.
4. The headline "equal-weight mean is costliest" is in points and, as R5 shows, unit-dependent at finite caps; the abstract says "in points" but the Section 8 conclusion drops the qualifier.

## Strongest reviewer objections and answers
- "A static boost model says nothing about real developers." Stated as scope in abstract, 3, 7; observed fine-tune gains used to calibrate the cap (6.4, Fig. 5), with the caveat that they come from smaller models.
- "Price in total points scales with m, so cross-board comparison is unsound." Breadth fractions k/m, sigma units, headroom and convex-cost units reported (R5); conclusion stated per board.
- "Effective sample size is small (families)." Cluster bootstrap over families; 19/13 families disclosed; wide intervals reported rather than hidden.
- "Heuristic solver gaps." Optimality gaps and time-limit shares reported (<=1.7% of solves, gaps up to 0.37), time-limit sensitivity run shows no verdict changes.
- "Pre-registered R3 was changed after running." Disclosed in the text; the original transfer fit is reported and not used for any claim.

Routing: no findings on evidence for experiment-repo; none on venue requirements for venue-repo.

## Re-review at head ceeba20bf2d4 (after PR #9 into main)
Delta from 9080709: four wording changes (checklist "three-board scope"; Section 6 zero-price convention now says R1 leaves already-first targets out; Table 6 caption explains partial/failed; conclusion says "in points"). Document rebuilt from ceeba20 (built-from checked), 29 pages, main text still 9 pages, no unresolved references. Findings 1, 3, 4 closed; 2 partly (the sentence still says medians include price-zero targets while Fig. 2 and headline medians exclude them: `may`). Approved.

## Re-review at head ab0a3a3f7cb9 (after PR #10 into main)

Delta from ceeba20: one sentence in the opening of Section 6 (`paper/sections/results.tex`): medians are over the top-30 targets that do not already lead under the rule; a leading target has price zero and is left out of medians, of the R1 breadth comparisons and of price ratios. This is the convention Fig. 2 and the headline medians use, so the last `may` finding (finding 2) is closed. `built-from` on the `document` branch equals the head; 29 pages, no unresolved references, main text unchanged in length. No `must` findings. Approved.
