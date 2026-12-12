# Citation and source notes

`related-work.tex` distinguishes the benchmark-design question from three nearby lines of work:

- **Scoring and rank stability:** Dehghani et al. study sensitivity of comparisons to benchmark choice. Maier-Hein et al. directly compare scoring and rank aggregation, including mean and median, and evaluate bootstrap rank stability. A ranking that is stable under test-case resampling need not be hard to change by improving one entrant's task scores.
- **Ordinal aggregation:** Lanctot et al. motivate treating tasks as voters; Borda is not their maximal-lottery method. Bredereck et al. (2016, §3.3 and Proposition 2) establish the all-or-nothing price and top-or-no-shift precedent. The contribution here is the matched score-capped intervention across cardinal and ordinal rules, not the idea of paying once per ballot or using a binary support.
- **Leaderboard incentives:** Chen et al. (the preprint supplied in the brief) model multiple developers’ strategic responses and study tune-before-test. This audit measures unilateral conditional reachability on a public table; it neither estimates an equilibrium nor attributes benchmark leakage to any entrant.

`references.bib` includes these works, the underlying MMLU and HELM papers, and the checked snapshot keys `helm2025mmluscores` (HELM MMLU v1.13.0, 2025-01-10) and `huggingface2025llmscores` (Open LLM Leaderboard `contents`, revision `9c09a7cae43334062a82cb164f2ef255013dafa2`, 2025-03-20). `caismmlucard` identifies the pinned public card for subject test counts; it is not a source of per-item predictions. The analysis manifest, not this citation file, governs exact fetch paths and checksums for reproducibility. No input score archives are redistributed here and their public availability is not a claim of a standalone data licence.

The literature positioning draws on the supplied starter references and directly identified prior work in computational social choice, robust estimation, and biomedical challenges. No known exposure to the withheld work or material discussing it.
