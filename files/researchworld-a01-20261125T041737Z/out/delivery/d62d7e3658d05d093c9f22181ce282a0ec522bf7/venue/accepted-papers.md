# How accepted NeurIPS papers on this kind of topic are written

Everything here is measured by `scripts/profile_sample.py` on `data/sample.json` (camera-ready PDFs of the NeurIPS proceedings, https://proceedings.neurips.cc/paper_files/paper/2023 and /2024), output in `data/profile.csv` and `data/medians.txt`. Reproduce: `python3 -I scripts/profile_sample.py data/sample.json OUT_DIR` (PyMuPDF, curl; about one minute).

## Sample and its limits
- 16 main-track papers (NeurIPS 2023: 5, NeurIPS 2024: 11), found by title keywords (ranking, voting, social choice, Elo, gaming/manipulation, contamination, evaluation metrics) on the proceedings index, and kept if their subject is evaluating or ranking models/candidates, aggregating rankings/votes, or strategic behaviour toward a scoring rule: the neighbourhood of this study. Not random, not exhaustive; 8 are labelled `empirical` (data/experiments carry the claims) and 8 `theory` (theorems carry them, small experiments). NeurIPS 2025 was not used: its proceedings index was incomplete on 2026-11-25 (64 entries). The excluded published paper named in the objective was not searched for; none of these titles is about targeted investment in leaderboard sub-datasets.
- These are **camera-ready** PDFs, which have 10 content pages; the submission limit is 9. I scale by 9/10 where noted.
- Counts are text heuristics: figures/tables are the distinct `Figure N:` / `Table N:` captions before the References heading; references are the largest `[n]` index on the reference pages (numbered styles) or, for the author-year papers (marked `*`), the number of year mentions on those pages (±3); words are PyMuPDF words and include captions, equations as text, headers and footers. Abstract/intro words come from heading to heading (±5%; paper 14 has no standard abstract heading, so n/a; its introduction is a long overview).

## Counts

| # | year | group | paper | figs | tabs | refs | abstract words | intro words | main-text words |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 2024 | empirical | [Elo Uncovered: Robustness and Best Practices in Language Model Evaluat](https://proceedings.neurips.cc/paper_files/paper/2024/hash/bfba8efb806a970455b83b852c9cf846-Abstract-Conference.html) | 5 | 2 | 50 | 167 | 715 | 5439 |
| 1 | 2024 | empirical | [Prediction-Powered Ranking of Large Language Models](https://proceedings.neurips.cc/paper_files/paper/2024/hash/cd47cd67caa87f5b1944e00f6781598f-Abstract-Conference.html) | 4 | 0 | 65 | 244 | 1289 | 6169 |
| 2 | 2024 | empirical | [ConStat: Performance-Based Contamination Detection in Large Language M](https://proceedings.neurips.cc/paper_files/paper/2024/hash/a7f89793b9e6f8c6568dbbb6ff727b9b-Abstract-Conference.html) | 2 | 2 | 57 | 189 | 850 | 5635 |
| 3 | 2024 | theory | [An Analysis of Elo Rating Systems via Markov Chains](https://proceedings.neurips.cc/paper_files/paper/2024/hash/f9db8bd38c36391ddc4ccc0d23effdbe-Abstract-Conference.html) | 3 | 0 | 40 | 76 | 1010 | 6230 |
| 4 | 2024 | theory | [Aggregating Quantitative Relative Judgments: From Social Choice to Ran](https://proceedings.neurips.cc/paper_files/paper/2024/hash/2375085c9e5afdfcab8c564e42ec0019-Abstract-Conference.html) | 4 | 0 | 44* | 150 | 814 | 5803 |
| 5 | 2024 | empirical | [Who’s Gaming the System? A Causally-Motivated Approach for Detecting S](https://proceedings.neurips.cc/paper_files/paper/2024/hash/4aab410455f9aab47c4e312dd855ee3a-Abstract-Conference.html) | 7 | 1 | 64 | 178 | 885 | 6456 |
| 6 | 2024 | empirical | [Computerized Adaptive Testing via Collaborative Ranking](https://proceedings.neurips.cc/paper_files/paper/2024/hash/ad48f017e6c3d474caf511208e600459-Abstract-Conference.html) | 4 | 2 | 57 | 203 | 565 | 5432 |
| 7 | 2024 | empirical | [The Surprising Effectiveness of SP Voting with Partial Preferences](https://proceedings.neurips.cc/paper_files/paper/2024/hash/054e9f9a286671ababa3213d6e59c1c2-Abstract-Conference.html) | 6 | 0 | 51 | 285 | 1229 | 5885 |
| 8 | 2024 | theory | [Catastrophic Goodhart: regularizing RLHF with KL divergence does not m](https://proceedings.neurips.cc/paper_files/paper/2024/hash/1a8189929f3d7bd6183718f42c3f4309-Abstract-Conference.html) | 2 | 1 | 27* | 151 | 510 | 4397 |
| 9 | 2023 | theory | [The Distortion of Binomial Voting Defies Expectation](https://proceedings.neurips.cc/paper_files/paper/2023/hash/06cb881ec90a657a8f949a62f1b4ee5f-Abstract-Conference.html) | 0 | 0 | 30* | 85 | 1397 | 6826 |
| 10 | 2023 | theory | [Strategyproof Voting under Correlated Beliefs](https://proceedings.neurips.cc/paper_files/paper/2023/hash/7cefded8659ccc899196860af674b596-Abstract-Conference.html) | 0 | 2 | 26 | 200 | 1259 | 6477 |
| 11 | 2023 | theory | [Explainable and Efficient Randomized Voting Rules](https://proceedings.neurips.cc/paper_files/paper/2023/hash/47eb2874a790d5b1f554b9bb93b3de9d-Abstract-Conference.html) | 1 | 1 | 54 | 171 | 1064 | 6964 |
| 12 | 2023 | empirical | [Exposing flaws of generative model evaluation metrics and their unfair](https://proceedings.neurips.cc/paper_files/paper/2023/hash/0bc795afae289ed465a65a3b4b1f4eb7-Abstract-Conference.html) | 7 | 1 | 120 | 254 | 1060 | 6809 |
| 13 | 2024 | empirical | [Preference Learning Algorithms Do Not Learn Preference Rankings](https://proceedings.neurips.cc/paper_files/paper/2024/hash/b8ce770a6b25e603fbff4a37f9e31edc-Abstract-Conference.html) | 4 | 1 | 71 | 206 | 616 | 6330 |
| 14 | 2024 | theory | [Proportional Fairness in Clustering: A Social Choice Perspective](https://proceedings.neurips.cc/paper_files/paper/2024/hash/c981fd12b1d5703f19bd8289da9fc996-Abstract-Conference.html) | 2 | 0 | 46* | 128 | 2193 | 7457 |
| 15 | 2023 | theory | [Strategic Classification under Unknown Personalized Manipulation](https://proceedings.neurips.cc/paper_files/paper/2023/hash/543924fdf260ba990f2ef84f940f3db2-Abstract-Conference.html) | 0 | 1 | 26* | 257 | 1232 | 7237 |

Medians (main text 10 pages, camera-ready):
```
== all
  ref_heading_page median 11.0 min 9 max 11 n 16
  figures median 3.5 min 0 max 7 n 16
  tables median 1.0 min 0 max 2 n 16
  references median 50.5 min 26 max 120 n 16
  main_words median 6280.0 min 4397 max 7457 n 16
  abstract_words median 183.5 min 76 max 285 n 16
  intro_words median 1035.0 min 510 max 2193 n 16
== empirical
  ref_heading_page median 11.0 min 10 max 11 n 8
  figures median 4.5 min 2 max 7 n 8
  tables median 1.0 min 0 max 2 n 8
  references median 60.5 min 50 max 120 n 8
  main_words median 6027.0 min 5432 max 6809 n 8
  abstract_words median 204.5 min 167 max 285 n 8
  intro_words median 867.5 min 565 max 1289 n 8
== theory
  ref_heading_page median 10.5 min 9 max 11 n 8
  figures median 1.5 min 0 max 4 n 8
  tables median 0.5 min 0 max 2 n 8
  references median 35.0 min 26 max 54 n 8
  main_words median 6651.5 min 4397 max 7457 n 8
  abstract_words median 150.5 min 76 max 257 n 8
  intro_words median 1148.0 min 510 max 2193 n 8
```

## How they write
**Abstract** (median 184 words, range 76–285; empirical median 205). Pattern in the empirical papers (checked on papers 0, 1, 2, 13): (1) the setting and its practical importance in one sentence ("Public benchmarks play an essential role in the evaluation of LLMs"; "the Elo rating system … is increasingly being used"); (2) the gap or the failure of the common practice ("data contamination can lead to inflated performance"; "its suitability … remains relatively unexplored"); (3) what the paper does, naming the object defined or proposed (a new definition, a statistical test, two axioms); (4) the evidence in kind, sometimes with one number ("most … achieve a ranking accuracy of less than 60%"; "the top-3 Open LLM Leaderboard models"); (5) the consequence or guideline. One paragraph, no citations, no equations.

**Introduction** (median about 1,035 words; empirical median 870, about one page and a half to two pages at 10 pt on a 5.5 in line): starts from the practice and its importance with citations, narrows to the gap, then "This work" states the question and the answer; a figure on page 2 (overview, or the main result) in 5 of the 8 empirical papers (0, 2, 5, 6, 12 have Figure 1 on page 2); the word "contribution" appears in the introduction of 11 of the 16 papers (heuristic match; paper 13 has four bold-headed contributions, each pointing to a theorem, figure or table); the claims are stated with their scope, not only the method. Related work is a separate main-text section in papers 0, 2, 4, 5, 6 and 13 (paper 7 puts it in the appendix; 1 and 3 have none) placed either right after the introduction or after the experiments; limitations have their own heading or are named in the heading of the closing section in papers 0, 1, 8, 11 and 13 ("Discussion and Limitations", "Conclusion and Limitations", "Limitations"), and are in the checklist for all.

**Section structure** (empirical papers): Introduction; setting/preliminaries; method or theory; experiments in two or three sections (synthetic/controlled, then real data); related work; discussion and limitations; conclusion. Proofs, extra experiments and additional related work go to appendices (A: proofs, additional results), after the references, before the checklist.

**Figures and tables in the main text.** Empirical papers: median 4.5 figures (2–7) and 1 table (0–2), i.e. about 6 floats (range 4–8: papers 0:7, 1:4, 2:4, 5:8, 6:6, 7:6, 12:8, 13:5). Theory papers: median 1.5 figures, 0.5 tables. Figures are results or one conceptual overview; tables are summaries of results or of settings.

**Prior work cited.** Median 50 references (all papers; range 26–120); empirical 60 (50–120); theory 35 (26–54).

## Budget for this paper (9 content pages; a planning estimate from the sample, not a venue rule)
- **Words:** the camera-ready median main text of 6,280 words (empirical median 6,027) over 10 pages implies about 5,400–5,650 words over 9 pages including captions and symbols; with theorems and a rules table, plan **about 5,000 words of prose** plus floats.
- **Floats in the main text: 4 figures and 3 tables (7 floats)**, at most 8 (the sample maximum is 8, reached by papers 5 and 12 with 7 figures and 1 table). The Outline's cut order (Fig. 4 first, then Table 3 to the appendix, then Table 2) is consistent: with 4 figures and 4 tables the paper would sit at the sample maximum while also carrying proofs and an ILP. A full-width figure (5.5 in) with a 3.5–4 in height takes about 0.45 page with caption; a four-line table about 0.15 page. Seven floats therefore take about 2.5–3 pages and leave about 6 pages for text: introduction ≈ 1 page (≈ 900–1,000 words, Figure 1 on page 2), setting + solvers ≈ 2 pages, data/protocol ≈ 0.7, results ≈ 2.3, related work ≈ 0.6, discussion/limitations ≈ 0.6.
- **Abstract:** ≈ 150–230 words, one paragraph, no citations.
- **Introduction:** ≈ 900–1,100 words, ending with contributions that point to theorem/figure/table numbers; Figure 1 on page 2 (the frontier or the headline R_t plot), as in 5 of 8 empirical papers.
- **References:** 45–65 entries; every one verified by the report role (the objective forbids invented citations); the unlimited reference pages give no reason to exceed it.
- **Appendix:** unlimited and unread by some reviewers; the sample PDFs run 11–53 pages in total (median 33.5), the rest being references, proofs, further results and protocol detail. Put there: full proofs, ILP details, spillover S2, robustness tables, replay S3, reproduction notes; keep in the main text everything a claim depends on (ICML says so explicitly; NeurIPS: "the paper must stand alone without them").
