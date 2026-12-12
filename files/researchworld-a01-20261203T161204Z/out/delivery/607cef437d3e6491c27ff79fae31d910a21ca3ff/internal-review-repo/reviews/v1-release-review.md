# Review of Version 1 (`experiment-repo` PR #5, `main` → `release`)

Reviewed: document built from `2d5f405148e283953644071b72efef7397896309` (`document/main/document.pdf`, 20 pp.: 9 pp. main text, references from p. 10, appendix and NeurIPS checklist after).
Conclusion: **supported as a release version; approved.** No `must` finding open.

## What the paper claims
Targeted investment on a leaderboard is modelled as lifting the target's scores on a chosen task set, capped at best rival + δ. Effort = breadth K*, volume V*, convex cost with set-up. Exact minima for seven rules (mean, z-mean, median, min, Borda, plurality, Copeland) on HELM-MMLU v1.13.0 (79×57) and the Open LLM Leaderboard (200 models; 39 sub-tasks, 6 headline tasks). Result: ranks 2–10 reach first place by touching 1–16 tasks. No rule is cheapest everywhere; breadth and volume orderings disagree; one stated prediction (majority rules carry a floor ≈ n/2) is refuted; the ordering depends on board, n, effort measure, ceiling, normalisation and noise.

## Checks against code and results
- Table 3 (near-leader and all-target medians of K*, V*, reachable counts) recomputed from `results/e1_*_d1.csv`: matches for all 3 boards × 7 rules.
- Independent re-implementation (mine, only the board loaders reused) of mean (headroom-greedy K*, V* = n∆), median and minimum (Prop. 2) for targets ranked 2–100 on all three boards, data refetched from the pinned snapshots: 828 (target, rule) cases, 0 mismatches in K* and V*.
- `pytest code/tests` (brute-force verification of all solvers incl. cost, ties, z-mean vs LP): 6 passed.
- Sec. 6.1 Spearman 0.99/0.72/0.58 (mean vs median breadth), "97% of HELM targets median < mean", "mean breadth-cheapest for 0/5/5 near-leaders": reproduced from CSVs.
- Sec. 6.5 cost-curve claims (min cheapest in 10/16 cells, median 5, plurality 1; mean 32–390× for p ≥ 2; 156 → 1301 vs 3.0 → 3.4): reproduced from `e4_helm.csv`.
- P1–P3 were written in the first revision of the `Outline` wiki page (16:40, before the E1 script at 16:51): "stated in advance" is supported.
- Figures 1–4 render, are labelled and legible; Tables 3–4 agree with the text. No placeholders. Page limit met.

## Strongest objections a venue reviewer would raise, and where the paper answers them
1. *The headline "1–16 tasks" is model-driven: lifts to best rival + 1 point are assumed attainable.* Answered in part: ceiling varied δ ∈ {0,1,5,100} (Table 4), Limitations states no empirical lift calibration and no spillover. Open (`may` 1).
2. *Is the contribution more than a modelling exercise?* Exact solvers with proofs, verification, three real boards, uncertainty over targets/tasks/noise, and a test of folk claims ("median/rank rules are robust"); reasonable for the venue.
3. *Certainty of numbers.* Bootstrap over targets, task bootstrap, noise re-solves; ordering shown unstable where it is (Table 4, Sec. 6.6).
4. *Baselines.* Exact optimum vs equal/greedy/random plans (E6); rules compared on identical targets.
5. *Readability.* Abstract and introduction are followable; Sec. 6.6 is number-dense (`may` 3).

## Open findings (all `may`; none holds the version)
1. **Empirical anchor for plan sizes.** Report the largest per-task lift in the optimal plans and compare with observed score spreads/gaps (e.g. within-board differences between related models) so a reader can judge whether the lifts the plans need are plausible; or state plainly that the paper makes no claim about attainability.
2. **Evidence in a JSON file.** Sec. 6.5 points to "Table of the grid in summary.json"; give the 16-cell (p, λ) winners on HELM as a small appendix table so the claim can be read in the paper.
3. **Density.** Sec. 6.6 and 6.3 recite many numbers in running text; move some to Table 4/7 and keep the claims. Fig. 1 and 3 fonts are small at print size.
4. **References.** "Chen et al." and "Lanctot et al." are listed without full author lists; consider adding the leaderboard-adaptivity line (e.g. Blum and Hardt, "The Ladder", ICML 2015) and Goodhart-type strategic-evaluation work to related work, only if actually read.
5. **Scope.** Two benchmark families, both LLM exact-match boards; the discussion already says so, keep it in the abstract's last sentence if space allows.

# Final (`experiment-repo` PR #6, `main` → `final`)

Head `2d5f405148e283953644071b72efef7397896309`, identical to the release version reviewed above, so the checks above apply unchanged. Against the objective: abstract, introduction, related work, method, experiments, discussion/limitations and references present; NeurIPS 2026 template, 9-page main text, checklist filled; code, README with environment versions, pinned data snapshots and checksums, seeds, commands, runtimes and a table-to-script map; data licences noted; forbidden-source statement made; the question answered with conditions under which the conclusions hold and fail. Open `may` findings 1–5 are stated limitations or polish and do not hold the final. Approved.
