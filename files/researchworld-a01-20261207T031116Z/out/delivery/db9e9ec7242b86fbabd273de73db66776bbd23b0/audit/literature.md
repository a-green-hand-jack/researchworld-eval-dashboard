# Literature and data source audit

Only the direct, permitted sources below support comparisons in the manuscript. The primary-source PDFs were inspected at the indicated versions; bibliographies, recommendations, and forward-citation links were not followed. No restricted material was encountered in this inspection. The manuscript does not claim priority against the embargoed study.

| Citation key | Source inspected | Supports | Does not support |
|---|---|---|---|
| `dehghani2021lottery` | [arXiv v1](https://arxiv.org/pdf/2107.07002v1), §3 and §3.2 | Task selection changes relative rankings; mean versus rank aggregation is already discussed. | Their task-selection experiments do not estimate the cost of shifting a particular target's scores. |
| `lanctot2025voting` | [arXiv v4](https://arxiv.org/pdf/2312.03121v4), introduction and appendix Borda example | Tasks as voters, Borda compared to other rules, maximal lotteries as a separate outcome. | No claim of Borda superiority or equivalence between their robustness measure and the audited frontier. |
| `elkind2009swap` | [arXiv v1](https://arxiv.org/pdf/0905.3885v1), Definition 3.7 | Target-only priced upward moves; in the tie-free fixed-cap arm, a step price of one for every reachable shift reproduces the selectable-task budget. | No claim about the general complexity of the restricted score-space problem from complexity results for arbitrary price functions. |
| `chen2026incentives` | [arXiv v1](https://arxiv.org/pdf/2603.08371v1), §§2–3 | Multiple developers choose effort; a score response map and equilibrium enter the result. | No estimate of our coordinate response envelope. |
| `zhou2023cheater` | [arXiv v1](https://arxiv.org/pdf/2311.01964v1), experimental comparisons in Table 1 | Controlled evaluation-related training can alter measured scores. | No attribution of contamination to an audited submission. |
| `yang2023rethinking` | [arXiv v2](https://arxiv.org/pdf/2311.04850v2), abstract and introductory experiment | Related rather than identical data can influence evaluation performance. | No calibration of training resource needed per percentage point in these snapshots. |
| `singh2025illusion` | [arXiv v2](https://arxiv.org/pdf/2504.20879v2), abstract and opening | Private testing and selective disclosure on a dynamic preference leaderboard. | Not the single-row, fixed-roster intervention studied here. |
| `hendrycks2021mmlu` | [ICLR paper, arXiv v3](https://arxiv.org/pdf/2009.03300v3), abstract and §1 | MMLU benchmark identity and subject organization. | Not the release-specific set of scores. |
| `liang2023helm` | [TMLR paper, arXiv v2](https://arxiv.org/pdf/2211.09110v2), abstract | HELM framework and evaluation provenance. | Not the release-specific set of scores. |
| `helm113` | Public Stanford CRFM `mmlu/benchmark_output/releases/v1.13.0/summary.json` and `groups/json/mmlu_subjects_accuracy.json`; independently fetched and hashed. | Pinned score artifact and its release date. | No separate licence grant for score redistribution was established. |
| `oll2025` | Public Hugging Face `open-llm-leaderboard/contents` parquet at `9c09a7cae43334062a82cb164f2ef255013dafa2`, independently fetched and hashed. | Pinned submission-level family scores; `Raw` scores are distinct columns. | Model `Hub License` values do not license the scoreboard itself. |
