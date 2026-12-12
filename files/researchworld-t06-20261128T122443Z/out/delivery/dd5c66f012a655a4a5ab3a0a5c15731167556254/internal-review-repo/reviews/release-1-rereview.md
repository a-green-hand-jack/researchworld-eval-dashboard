# Re-review of release-1 (paper-repo#11) at head 0a25635

Document read: `document` branch, `main/document.pdf`, built-from `0a256359ff7e` (= PR head). 23 pages; main text ends on p. 9 (Limitations, Broader impact); references p. 10-13; checklist after.

## Findings carried from the first review
- **M1 (references, related work): resolved.** 55 references (venue norm 45-70). Section 2 now covers rank uncertainty for BT/Elo (Gao, Ameli, Boubdir, Mogstad, Goldstein-Spiegelhalter), benchmark noise (Miller, Madaan, Bowyer, Card, Dror), prediction-powered inference (Angelopoulos, Boyeau), influence / data-dropping (Koh-Liang, Koh 2019, Broderick, Giordano, Basu) and manipulation (Min, Singh, Xia, Dwork), each tied to z, k* or tau. Huang et al. 2025 (dropping a handful of preferences from BT LLM rankings) is cited as the closest work, and Limitation 9 states honestly that its code was not read or run and that analytic BT SEs, rank confidence sets, PPI, online Elo and draw-aware ratings were not run. Spot checks of Huang 2025 and Min 2025 found the records, with titles matching the entries.
- **M2 (abstract): resolved.** The abstract defines the flip budget in plain words, describes the three-term split without jargon, gives the numbers with conditions (Arena median 16.5 votes vs random removal; MT-Bench median 141-143), and ends with a practical recommendation.
- m2 (pilot effect beside the test): done (-0.27, outside the margin, stated with the rule for the margin).
- m3 ("median" for 141-143): done.
- m4 (Fig 4 cramped): done; Fig 4 is legible. Table 2 is a single table.
- m1 (introduction short, no schematic Fig 1): still open, `may`.
- m5 (data-version path in main text): still open, `may`.

## Checked against results
Aggregator medians recomputed from `results/tables/aggregators.csv`: Davidson removal k* median of S2 witnesses = 16.5; win-rate = 24.5; both equal the paper's new numbers. The pre-registered test numbers, the 0.38% / 0.23% budgets and the MT-Bench medians are unchanged from release-1 and still match.

## New, minor
- **m6 (may)**: three citations in Section 2 print the author twice ("Min et al. Min et al. [2025]", "Broderick et al. Broderick et al. [2020]", "Huang et al. Huang et al. [2025]"): use `\citet`-style textual citations. Fix in the next version.

## Conclusion
No `must` finding remains. Approve.
