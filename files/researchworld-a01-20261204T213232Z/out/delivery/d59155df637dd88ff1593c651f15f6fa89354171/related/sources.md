# Source and citation notes

`related-work.tex` uses the citation keys in `references.bib`. The sources below distinguish the score artifacts from the papers that describe their evaluation methods. See the analysis reproducibility instructions for the exact downloaded files and checksums.

| Artifact | Citation key | Scope |
|---|---|---|
| [Stanford CRFM HELM MMLU v1.13.0](https://crfm.stanford.edu/helm/mmlu/v1.13.0/), released January 10, 2025 | `helm2025mmluscores` | Aggregate subject exact-match scores. The HELM framework and the MMLU benchmark are separately cited as `liang2022helm` and `hendrycks2020mmlu`. |
| [Open LLM Leaderboard `contents` at `9c09a7cae43334062a82cb164f2ef255013dafa2`](https://huggingface.co/datasets/open-llm-leaderboard/contents/tree/9c09a7cae43334062a82cb164f2ef255013dafa2), March 20, 2025 | `huggingface2025llmscores` | Displayed component and Raw scores in the frozen leaderboard, not the live Space. `suzgun2022bbh` describes one component, not the leaderboard. |
| [CAIS MMLU dataset card at `c30699e8356da336a370243923dbaf21066bb9fe`](https://huggingface.co/datasets/cais/mmlu/blob/c30699e8356da336a370243923dbaf21066bb9fe/README.md), March 8, 2024 | `cais2024mmlucard` | Per-subject test-split sizes for the attainable-score sensitivity. The card supplies the counts; no question text or answer keys are needed. |

The two leaderboard snapshots are publicly retrievable without an account. No separate score-data licence was identified for either snapshot. The HELM software licence and the Open LLM `Hub License` column do not establish a licence for the score tables. Link to the pinned originals for raw scores rather than claiming redistribution rights. The CAIS card lists MIT for its own dataset; that does not license either leaderboard table.

The all-or-nothing shift-bribery citation points to §3.3 and Proposition 2 in [the preprint version](https://arxiv.org/pdf/1502.01253v2). Its fixed price per affected ballot is not what it calls a *unit price* (a price per position). The endpoint reduction is prior work. The study's comparison uses a common numeric endpoint model for the three rules; it does not claim a new general solver for shift bribery or establish anything about all ordinal rules. No known exposure to the withheld work occurred in preparing these sources.
