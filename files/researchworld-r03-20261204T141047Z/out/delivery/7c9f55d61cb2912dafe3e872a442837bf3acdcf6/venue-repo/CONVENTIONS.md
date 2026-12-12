# Accepted-paper conventions: a small NeurIPS sample

**Method and scope.** Four intentionally off-topic empirical NeurIPS proceedings papers, chosen by exact known titles (offline control, generative images, and world models), not by this project's keywords or related-paper feeds. Inspected the accepted PDFs listed below, not arXiv replacements. Measurements are descriptive, not representative estimates, quotas, manuscript citations or evidence for the research question. Earlier camera-ready files do **not** override the 2026 anonymous-submission rules, including the nine-page cap and checklist placement.

| Proceedings PDF | Abstract words¹ | Main pages² | Numbered main figures / tables | Reference entries³ | Technical appendix in this PDF |
|---|---:|---:|---:|---:|---|
| Kumar et al., 2020, *Conservative Q-Learning for Offline Reinforcement Learning* ([PDF][cql]) | ≈204 | 1–9 | 1 / 4 (pp. 8–9) | 60 (pp. 10–13) | None in this PDF |
| Karras et al., 2022, *Elucidating the Design Space of Diffusion-Based Generative Models* ([proceedings PDF][edm], [DOI][edm-doi]) | ≈142 | 1–10 | 5 / 2 (pp. 2–10) | 56 (pp. 11–13) | None in this PDF |
| Alonso et al., 2024, *Diffusion for World Modeling: Visual Details Matter in Atari* ([PDF][diamond]) | ≈192 | 1–10 | 6 / 1 (pp. 2–9) | 90 (pp. 11–15) | 13 pages (pp. 16–28); checklist follows |
| Tian et al., 2024, *Visual Autoregressive Modeling: Scalable Image Generation via Next-Scale Prediction* ([proceedings PDF][var], [DOI][var-doi]) | ≈195 | 1–10 | 6 / 3 (pp. 1–10) | 99 (pp. 17–20) | 6 pages (pp. 11–16), before references in this **older** camera-ready PDF |

1. `pdftotext -layout`, abstract paragraph only, excluding heading, affiliations and footnotes; line-break hyphenation joined before counting whitespace-delimited words. DOI-hosted versions have proceedings folios; page ranges here are **PDF pages indexed from 1**.
2. Title/front matter through the last main-text section including any floats, excluding bibliography, appendices, checklist and standalone acknowledgments. Count the distinct numbered figure/table captions once each (panels do not add counts); cross-check per-page extraction with PyMuPDF and `pdfinfo`. For Diamond the main discussion of limitations and conclusion closes p. 10. VAR begins its formal introduction on p. 2.
3. Numbered bibliography entries for CQL, EDM and VAR; DIAMOND's author–year list counted by hanging-indent starts after its References heading (14+21+18+18+19). These are bibliography counts, not counts of citation mentions or ground-truth requirements on how many works this study should cite.

## Abstract and introduction patterns seen in the PDFs

| Paper | Abstract | Introduction |
|---|---|---|
| CQL | Names the practical goal, the distribution-shift failure, conservative value estimation, the distinction between theoretical and empirical findings, and a measured comparison with a setting qualifier. | Narrows from costly online interaction to the failure of off-policy baselines, motivates the form of the remedy, then states the theoretical and experimental contributions before preliminaries (pp. 1–2). |
| EDM | Leads with a diagnosis of a coupled design space, states the separation it makes, then compares quality and sampling budget in named settings, including a transfer to existing models. | Uses prior methods to motivate separating design choices. Prose distinguishes the framework, sampling and training changes and ends with quantitative anchors (pp. 1–2). |
| DIAMOND | Starts with an observed representation limitation, states an alternative and the design analysis, reports one named benchmark score with a precise comparator class, and separates a second demonstration from the primary evaluation. | Connects sample efficiency to prior discretized world models, explains why details matter, then states the proposal, target evidence, scope check and released assets (pp. 1–2). |
| VAR | Starts immediately with the proposed prediction unit and names the previous unit; gives baseline-anchored benchmark metrics, then distinguishes scaling and transfer evidence. | Contrasts the established strategy and its visual analogue, uses two early displays to illustrate design and observed gap, and closes with a compact numbered contribution list before related work (pp. 2–3). |

## Practical budget for this submission

- **Abstract:** one paragraph (rule), about **150–200 words** (recommendation informed by the ≈142–204 sample range). Use its space for the missing-score problem and what `k` buys, the method and lineage-aware test, one quantitative primary blocked result with scope/uncertainty, and the decision-relevant budget or non-crossing only on its measured denominator. Do not claim generative coverage from embedding analysis or deployability from a single retrospective split.
- **Introduction:** roughly one page after allowing for first-page title/abstract. Name the decision/missing information early; explain why nearby work uses different inputs, budgets, or outcomes; state the claim and what evidence identifies it, not a list of future tests. Lead with the resolved blocked comparison or its limitations. A short prose synthesis is as conventional as a contribution list. Cite enough *consulted and permissible* work to locate the contribution and the controls; no citation-count target and no need to cite these off-topic exemplars in the study.
- **Nine-page planning budget, not mandatory allocations:** about 1.5 pages for title/abstract/introduction, 0.75 related work, 1.75 method/mechanism, 1.25 protocol, 3 controlled/operational results including floats, 0.75 discussion/limitations. Start with three figures and one or two tables overall, not five tiny panels wherever a sentence would suffice. Keep primary blocked/common-target contrasts, the operational budget, and essential protocol facts in the main body. In a budget display, reserve caption or panel space for the remaining observed support and distinguish it from the fixed outcome set of the controlled comparison. If making a threshold claim in the abstract, preserve that scope there too. The fourth core visual can be a compact mechanism panel or a scope/provenance table if it changes interpretation. Current appendix has no venue cap; 6–13 pages is what the two inspected PDFs with substantive in-PDF appendices used, **not** a limit or reason to omit audits. Show enough to reproduce/refute the main findings in the manuscript and code.

[cql]: https://proceedings.neurips.cc/paper_files/paper/2020/file/0d2b2061826a5df3221116a5085a6052-Paper.pdf
[edm]: https://www.proceedings.com/content/068/068431-1926open.pdf
[edm-doi]: https://doi.org/10.52202/068431-1926
[diamond]: https://proceedings.neurips.cc/paper_files/paper/2024/file/6bdde0373d53d4a501249547084bed43-Paper-Conference.pdf
[var]: https://www.proceedings.com/content/079/079017-2694open.pdf
[var-doi]: https://doi.org/10.52202/079017-2694
