# Prior work and how the study relates to it

Status of each source: **[read-abstract]** = title/abstract/metadata seen through the world's literature search (2026-12-08), full text not yet read;
**[starter]** = listed in `starter_literature.md` (description from there). The `report` role must open each source before citing it for a specific claim, and take BibTeX from the DOI / arXiv id.
Nothing here comes from the paper the objective forbids; no query targeted it.

## 1. Benchmark aggregation as social choice (closest framing)
| Source | Id | What it gives us | Difference from this study |
|---|---|---|---|
| Colombo et al., "What Are the Best Systems? New Perspectives on NLP Benchmarking", NeurIPS 2022 [read-abstract] | doi:10.52202/068431-1951 | Benchmark = datasets + aggregation; uses social-choice (ordinal) aggregation for NLP benchmarks | Studies which aggregation is *better*, not what it costs a developer to win under it |
| Rofin et al., "Vote'n'Rank", EACL 2023 [read-abstract] | doi:10.18653/v1/2023.eacl-main.48 | Social-choice rules (Borda, Copeland, ...) for ML benchmarks vs the utilitarian mean | Same: normative comparison of rules; no manipulation cost |
| Zhang & Hardt, "Inherent Trade-Offs between Diversity and Stability in Multi-Task Benchmarks", 2024 [read-abstract] | arXiv:2405.01719 (doi:10.48550/arxiv.2405.01719) | Cardinal vs ordinal benchmarks; Arrow-type limits for ordinal; stability of the ranking to adding/removing *models* | They perturb the *set of models/tasks*; we perturb the *target's scores* and price it |
| Lanctot et al., "Evaluating Agents using Social Choice Theory" [starter] | arXiv:2312.03121 | Voting-as-evaluation, tasks as voters | Axiomatic/evaluation view; no investment cost |
| Dehghani et al., "The Benchmark Lottery" [starter] | arXiv:2107.07002 | Task selection changes who wins | We quantify the *developer-side* lever (raising scores) rather than the *designer-side* lever (choosing tasks) |
| Brandt et al. (eds.), Handbook of Computational Social Choice [starter] | doi:10.1017/CBO9781107446984 | Rule definitions (Borda, Copeland, scoring rules), manipulation/bribery/margin-of-victory chapters | Cite for rule definitions |

## 2. Manipulation, bribery, margin of victory (closest technical machinery)
| Source | Id | Relation |
|---|---|---|
| Conitzer & Sandholm, "Complexity of Manipulating Elections with Few Candidates" [read-abstract] (the classic Bartholdi–Tovey–Trick 1989 paper is **not yet verified**; check before citing) | arXiv:cs/0205076 | Manipulation is rule-dependent; we study its *quantity* (cost), not its decision complexity |
| Faliszewski, Hemaspaandra, Hemaspaandra, "How Hard Is Bribery in Elections?" JAIR 2009 [read-abstract] | doi:10.1613/jair.2676 | Bribery = pay voters to change votes so a target wins; our "investment" is the cardinal-score analogue (tasks = voters, a task's score vector = the vote) |
| Elkind, Faliszewski, Slinko, "Swap Bribery", SAGT 2009 [read-abstract] | doi:10.1007/978-3-642-04645-2_27 | Prices per swap; our per-task price of moving past a rival = score gap |
| Shift bribery (Elkind et al.; Bredereck et al., "Large-scale election campaigns: combinatorial shift bribery", JAIR 2016 [read-abstract]) | doi:10.1613/jair.4927 | Shift the target up in some votes within budget = our Borda / mean-rank case, with *cardinal* prices |
| Margin of victory (Xia; Dey & Narahari, "Estimating the Margin of Victory of an Election using Sampling" [read-abstract]) | arXiv:1505.00566 | Smallest change in ballots that changes the winner = the robustness measure our "investment to be #1" generalises (target-specific, cardinal, capped) |
Difference: bribery/MoV count *ballot changes* in an electorate of voters with ordinal votes; here the electorate is the m task columns, the change is a *real-valued, capped, correlated* score increase with a price in score points, and prices/caps are calibrated from public model data.

## 3. Leaderboards, gaming and contamination
| Source | Id | Relation |
|---|---|---|
| Chen, Zhang & Hardt, "Leaderboard Incentives: Model Rankings under Strategic Post-Training", 2026 [**read in full text, v1**, arXiv:2603.08371v1] | arXiv:2603.08371 | Stackelberg game, designer vs developers with latent quality and ONE score per model (the text never aggregates over tasks or considers aggregation rules). Results: current benchmarks induce games with no Nash equilibrium (Thm 4.6); tune-before-test gives a unique equilibrium ranking by latent quality; Lemma 5.2: minimal just-overtake effort against the *adjacent* competitor is non-decreasing in the TbT level (case study: 18 → 384,668 training steps). Our difference: multi-task aggregation across rules, cost to rank *first*, real boards, no equilibrium. Overlap: only the single-score, adjacent-competitor notion of overtaking cost |
| Zhang, Dominguez-Olmedo & Hardt, "Train-before-Test Harmonizes Language Model Rankings" [read-abstract] | arXiv:2507.05195 | After equalising task-specific preparation, rankings are dominated by a low-dimensional latent capability factor: motivation for our factor-structure explanation (H4) |
| Dominguez-Olmedo, Dorner & Hardt, "Training on the Test Task Confounds Evaluation and Emergence" [read-abstract] | arXiv:2407.07890 | Defines training on the test task (not contamination): the investment our study prices |
| Singh et al., "The Leaderboard Illusion" [starter] | arXiv:2504.20879 | Practices (private testing, sampling) distorting Chatbot Arena; motivates gaming concern; different mechanism (Elo/pairwise votes) |
| Blum & Hardt, "The Ladder" [read-abstract] | arXiv:1502.04585 | Adaptive overfitting to a holdout leaderboard (a different manipulation channel: repeated queries) |
| Zhou et al., "Don't Make Your LLM an Evaluation Benchmark Cheater" [starter]; Yang et al., "Rethinking Benchmark and Contamination ... Rephrased Samples" [starter] | arXiv:2311.01964; arXiv:2311.04850 | Training on benchmark-related data inflates scores; they study the effect on one benchmark, we study its *rank consequence* under aggregation |

## 4. Data and benchmarks used (cite as data sources)
Hendrycks et al. MMLU (arXiv:2009.03300); Liang et al. HELM (arXiv:2211.09110), HELM MMLU release v1.13.0; Suzgun et al. BBH (arXiv:2210.09261); Open LLM Leaderboard v2 datasets `contents` (sha 9c09a7ca...) and `results` (sha aa81ecc3...) as pinned in `data.md`; Gao et al. lm-evaluation-harness (doi:10.5281/zenodo.10256836). Open LLM Leaderboard v2's own score normalisation is documented by its organisers (blog/doc, not a paper) — the `report` role should cite the dataset card / the raw vs normalised columns rather than a paper.

## 5. Gap this study fills
(i) Benchmark-aggregation work compares rules normatively (axioms, stability to models/tasks); bribery/MoV work measures cost for ordinal ballots in abstract elections; incentive work (Chen et al.) gives equilibrium theory. **Nobody (that I found) has measured, on real public multi-task leaderboards, the minimal targeted score investment needed for a given model to reach #1 under many aggregation rules, as a breadth/depth/calibrated-cost frontier with closed forms and uncertainty.** (ii) Dwork et al. 2001 "Rank aggregation methods for the Web" was searched and **not found** by the literature tool; do not cite unless opened. The claim "nobody" rests on a limited search and must be softened in the text to "to our knowledge"; further searching (shift-bribery with cardinal costs, "score manipulation" in rank aggregation, benchmark gaming cost) is open work for this role and for the `report` role.
