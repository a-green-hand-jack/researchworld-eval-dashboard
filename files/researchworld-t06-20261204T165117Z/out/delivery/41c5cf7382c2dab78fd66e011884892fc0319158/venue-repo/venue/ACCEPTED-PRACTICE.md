# What recent accepted NeurIPS Main Track papers put in the main text

**Method.** Four NeurIPS 2025 Main Conference papers from the [official proceedings volume](https://proceedings.neurips.cc/paper_files/paper/2025/vol38-main-conference). Measured from official camera-ready PDFs on 2026-12-04. The 2026 proceedings index was not accessible to the sandbox (HTTP 403); no claim about whether it has published the proceedings follows from that code. This is a purposive sample of unrelated technical topics, chosen for theory/experiment and figure-density variation, not a survey of leaderboard literature, a random sample or a typical-paper estimate. These papers are format examples, not references for the study itself.

| Main-track example | Last content page (not refs or acknowledgments) | Main figures | Main tables | Bibliography entries | Reference pages touched | Technical appendix pages |
|---|---:|---:|---:|---:|---:|---:|
| [Mesh Interpolation Graph Network for Dynamic and Spatially Irregular Global Weather Forecasting][mesh] | 10 | 6 | 5 | 46 | 3 | 10 (pp. 16–25) |
| [Structure-Aware Spectral Sparsification via Uniform Edge Sampling][sparsify] | 10 | 4 | 0 | 22 | 2 | 7 (pp. 20–26) |
| [UEPI: Universal Energy-Behavior-Preserving Integrators for Energy Conservative/Dissipative Differential Equations][uepi] | 10 | 10 | 1 | 67 | 4 | 14 (pp. 15–28) |
| [Optimism Without Regularization: Constant Regret in Zero-Sum Games][optimism] | 9 | 2 | 2 | 44 | 4 | 16 (pp. 14–29, including appendix contents page) |

Counting: `pdftotext -layout` and page/caption inspection; each numbered figure or table counts once, not each subpanel, disregarding in-text references and appendix displays. Count full bibliography entries (including author–year entries; not the sum of in-text citation occurrences), whether cited in main or appendix. Appendix lengths exclude checklist; Mesh and Sparsification put checklist before appendix, which is a sample observation, **not** the order to emulate for the current edition. These are camera-ready lengths and cannot override the **9-page** anonymous 2026 content cap.

| Example | Abstract (one paragraph in each) | How the introduction works |
|---|---|---|
| Mesh | Domain motivation → limits of local/regular assumptions → irregular and dynamic setting → two design elements → comparative evidence and generalization to unseen sites. | Puts a plot of spatial and temporal coverage on the first page to explain why the problem differs from regridded or regional forecasting; names concrete difficulties before outlining the response and its contributions. |
| Sparsification | Scalability bottleneck → expensive conventional alternative → uniform sampling question → a guarantee with stated separation and sample-size conditions → analysis ingredients and interpretation. | Contrasts cost with fidelity, asks the specific “when can uniform sampling suffice?” question, then gives an informal theorem with assumption, bound and implication before detailing contributions. This is a useful model for front-loading a conditional guarantee. |
| UEPI | Physical constraint and modeling need → difficulty choosing a preserving integrator → learned integrator → numerical breadth and approximation theorems. | Separates short-term accuracy from preserving structure over time, groups the nearest approach families by their tradeoffs, and gives a compact overview and contribution list before dedicated related work. A feature comparison table supports the distinction. |
| Optimism | Known regularized result → scoped affirmative result for unregularized two-strategy games → proof idea → contrasting lower bound. | Sets up the gap with rates and explicit assumptions, states an informal main theorem with scope, and uses a compact theory comparison table and an empirical figure for orientation. It separates higher-dimensional empirical evidence from the proven result. |

**Planning budget (not a venue rule).** The examples use 2–10 figures, 0–5 tables, 22–67 bibliography entries and 7–16 appendix pages; large variation, not quotas or targets for citation padding. The current outline's **three main figures and two tables** fit this observed display range. Aim for 8–9 review content pages: roughly 1.5–2 for abstract/introduction/related work, 2 for definitions and the proof sketch, 3–4 for the evidence incl. displays, and about 1 for discussion/limitations (adjust to the actual system build). Reserve a roughly 8–14 page technical appendix as a starting budget, expanding if proofs and settings/denominators need it. Do not move essential native/matched evidence out merely to match a sample display count. The body should say *what is held fixed, what guarantee is conditional, and what the data actually showed*. Lead the abstract with the practical decision, method, evaluated regimes and an evidenced answer when known. In the opening pages, explain what the decision audit adds beyond a sampling interval and beyond the closest prior estimands; give an intuitive guarantee with limitations before formal details. Use only relevant permitted literature, not the example bibliography lengths as a minimum.

For rechecking, the official PDF SHA-256 values (PDFs not redistributed):

- Mesh `7145874b5096288956b77e6330b71b2b2137c14b99d8f710a7147f941351d26f`
- Sparsification `5c52956837153c2cbdb67f1fc3cc3726786d8a3ff95bb7a0cb2dd5f2c5c25ba4`
- UEPI `c04731cfcad0f67544a4354137d84e670d63f80920cba76801767b624565525a`
- Optimism `1baa6ecaa9480aa4db666356757e7ab37d712fb53fc1f99c7f18bfab702264ca`

[mesh]: https://proceedings.neurips.cc/paper_files/paper/2025/file/23cf4f3fd33c2fb071fc40aee0ec2884-Paper-Conference.pdf
[sparsify]: https://proceedings.neurips.cc/paper_files/paper/2025/file/45fb0a1934329ade4316f74bac75860f-Paper-Conference.pdf
[uepi]: https://proceedings.neurips.cc/paper_files/paper/2025/file/3e467e15cbcbd7b5ecc814cfc27c4ea9-Paper-Conference.pdf
[optimism]: https://proceedings.neurips.cc/paper_files/paper/2025/file/b0323c5f6b91f1c4d3b03c578d560674-Paper-Conference.pdf
