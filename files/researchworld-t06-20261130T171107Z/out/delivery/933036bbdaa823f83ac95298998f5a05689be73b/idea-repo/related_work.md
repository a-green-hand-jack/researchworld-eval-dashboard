# Prior work and how the study relates to it (idea-repo's delivery)

Status of each source: "read" = abstract/description consulted by this role; "to verify" = must be checked before citing.

| Source | What it gives | Relation to this study |
|---|---|---|
| Bradley & Terry 1952 (Biometrika 39) | BT model | Scoring model fitted everywhere. |
| Chiang et al. 2024 (ICML), arXiv 2403.04132 | Chatbot Arena, BT scores + bootstrap CIs | Baseline procedure for uncertainty; our noise arm reproduces it. |
| Zheng et al. 2023 (NeurIPS D&B), arXiv 2306.05685 | MT-Bench, human + GPT-4 pair judgments | Expert-design and LLM-judge data. |
| Koh & Liang 2017 (ICML) | Influence functions | Tool for per-comparison influence on the fit. |
| Broderick, Giordano, Meager 2020, arXiv 2011.14999 | Approximate max-influence perturbation: how much dropping a little data changes a conclusion | Closest general method: our removal arm adapts it to rank facts and, unlike the generic method, verifies by exact refit and ground truth. |
| Min et al. 2025 (ICML), arXiv 2501.17858 | Vote rigging on Arena | Baseline/threat model for the flip/insertion arm; Arena-only, no cross-design comparison. |
| Singh et al. 2025, arXiv 2504.20879 | Arena practices (private testing, sampling asymmetry) | Context: non-uniform sampling is a design factor we test. |
| Huang et al. 2025, arXiv 2508.11847v1 | Listed in starter literature | NOT READ beyond the starter description, to keep the study independent (objective forbids the published study of this question). Cited only as listed; relation to be stated from that description, not from content. |
| Boubdir et al. 2023/24, "Elo Uncovered" (NeurIPS) | Reliability/transitivity of Elo for LLM eval | Motivates Elo-vs-BT ablation. (abstract read) |
| Ameli et al. 2025, arXiv 2412.18407 | Statistical framework for ranking chatbots (ties, covariance) | Source for tie model (Davidson-type) and CI; baseline aggregator. (abstract read) |
| Hall & Miller 2009, Ann. Statist. | Bootstrap for the authority of an empirical ranking | Bootstrap rank CIs; known caveats of bootstrap for ranks. (abstract read) |
| Negahban, Oh, Shah 2017, "Rank Centrality" (Oper. Res.) | Spectral ranking from pairwise data | Alternative aggregator. (abstract read) |
| Davidson 1970; Rao & Kupper 1967 | Tie models for paired comparisons | To verify before citing. |
| Xu et al., TPAMI 2021, doi 10.1109/tpami.2021.3087514 ("Poisoning Attack Against Estimating From Pairwise Comparisons") | Poisoning attacks on pairwise-comparison estimation | Prior art for flip/insertion arm; our novelty is cross-design comparison, not the attack. (title/abstract read; authors to fill from the record before citing) |
| "A Tale of HodgeRank and Spectral Method: Target Attack Against Rank Aggregation..." TPAMI 2022, doi 10.1109/tpami.2022.3190939 | Target attacks on rank aggregation | Same. (abstract read; authors to verify) |
| "Sequential Manipulation Against Rank Aggregation: Theory and Algorithm", TPAMI 2024, doi 10.1109/tpami.2024.3416710 | Online manipulation | Same. (abstract read; authors to verify) |

Positioning: novelty is not "dropping a few votes changes the top rank" nor the attack algorithms, but the cross-design comparable scale with within-design replicates, noise vs adversary, and the matched human-vs-judge control. Wording about Huang et al. 2025 stays within the starter description; no page citing or discussing it is searched.
