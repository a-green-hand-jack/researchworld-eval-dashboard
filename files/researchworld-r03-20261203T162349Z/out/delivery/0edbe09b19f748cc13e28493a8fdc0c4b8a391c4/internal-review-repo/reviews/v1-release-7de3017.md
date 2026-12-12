# Review of Version 1 (release), re-review at 7de3017 (paper-repo#6)

Previous: `v1-release-c6616ed.md` (not approved: findings 1-3 must).

Read: `document` branch `main/document.pdf` built from 7de3017b4388 (20 pages). Results and code are unchanged from c6616ed (`git diff` on `results/`, `code/` is empty), so the earlier numeric verification stands.

| # | Finding | Status |
|---|---|---|
| 1 (must) | CAT/IRT and cold-start active learning missing from related work | Fixed: paragraph "Adaptive testing and cold-start elicitation" with Lord 1980, Segall 1996, van der Linden and Glas 2000, Rashid et al. 2002, Houlsby et al. 2014, and the stated difference (fixed k, non-adaptive, sparse leaderboard history, held-out models). |
| 2 (must) | "90% of the gap" unit | Fixed: abstract and Contribution 1 say "in mean squared error"; k* read on a grid is stated. |
| 3 (must) | Checklist item 12 licences | Fixed: Section 3 states CC0-1.0 (MTEB results), Apache-2.0 (HELM code; scenario data per original source, not itemised), none declared (Open LLM Leaderboard); item 12 is [Yes] with the same facts. |
| 4 (may) | "Sufficient inference rule" vs Table 3 | Fixed: Section 5 and Discussion now say kNN is ahead in per-model Spearman. Checked against `results/curves_*.csv` (random+tgt0.3, random-model): v2 and Multilingual kNN ahead at every k; v1 random ahead to k=15 (tie with ridge), greedy ahead to k~5, tie at 10. Matches the text. |
| 5 (may) | Abstract: embedding models, grid | Fixed. |
| 6 (may) | Dense numbers in 5.1-5.3, small Fig 1/2 panels | Partly; not required. |
| 7 (may) | Seed-to-seed variation of fold partition | Open; not required. Section 3 states the CIs exclude fold-partition variance. |

No `must` finding remains. Approved for release.
