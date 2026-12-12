# How published NeurIPS papers close to this study present their evidence

This is a small, purposefully selected sample of **three accepted papers named in the frozen starter literature**. We used official proceedings PDFs and their paper-linked supplements, checked 2026-12-05. No topical search, broad proceedings index, related-paper discovery, or citation chasing was used. These older, camera-ready publications illustrate effective communication patterns, not 2026 formatting compliance, review thresholds, or representative statistics for all accepted papers.

## Measured from the proceedings copies

| Paper | Abstract, approx. words | Numbered figures in main text | Numbered tables in main text | Entries in main reference list | Proceedings technical supplement |
|---|---:|---:|---:|---:|---|
| Lundberg & Lee, [*A Unified Approach to Interpreting Model Predictions*][l] (2017) | 194 | 5 | 0 | 10 | Mixed PDF/notebook ZIP; no single contiguous appendix page count |
| Ding et al., [*Retiring Adult: New Datasets for Fair Machine Learning*][d] (2021) | 189 | 4 | 3 | 34 | 30-page PDF |
| Gorishniy et al., [*Revisiting Deep Learning Models for Tabular Data*][g] (2021) | 206 | 3 | 6 | 47 | 13-page PDF |

Method: `pdftotext -layout` on the proceedings PDFs. Extract abstract through Section 1, undo line-end word splits, and count whitespace-delimited tokens containing at least one letter or digit (approximate because compounds, ligatures and punctuation vary). Count each distinct numbered caption in the main text once, including multi-panel figures once and excluding the supplement. In these proceedings PDFs, figures/tables before the main References heading are part of the main text; none of the three has an appendix in that PDF. Count main bibliography entries, not in-text mentions: consecutive numbered entries for Lundberg and Ding, unindented author–year starts for Gorishniy (4, 21, 22 over three pages). Supplement length is `pdfinfo` total pages of each linked [Ding PDF][ds] / [Gorishniy PDF][gs] (not a count of pages of experiments alone). The [Lundberg ZIP][ls] is not comparable to a single supplement PDF. Current venue requirements supersede historic separate-PDF or ZIP conventions for *written appendices*; they go in the main PDF now.

## What the abstracts and introductions actually do

- **Lundberg & Lee** open the abstract with the accuracy/interpretability trade-off, narrow it to how existing methods relate and when to prefer them, define SHAP as the response, then give distinct conceptual, theoretical and empirical contributions with a comparative closing claim. The introduction gives concise practical stakes, cites and groups the approaches to be unified, and ends with three results tied to sections. The reader knows what novelty to check before the formal definitions.
- **Ding et al.** open with a practical data habit, name the overused benchmark, and explain why its origins matter. They summarize the reconstruction, the contribution of a dataset suite and its shift dimensions, and the classes of empirical findings. The introduction moves from the role of datasets to a concrete threshold/external-validity example, explains what resources the paper adds, then enumerates three observations and their implications. It does not conflate benchmark evidence with a universal conclusion.
- **Gorishniy et al.** open with incomparable tabular benchmarks and weak baselines, name the two architectures and shared training/tuning protocol, then give comparative findings and the important “no universally superior solution” qualification. The introduction motivates the practical comparison to GBDT, makes the protocol/baseline gap precise, then states four concrete contributions and findings. Related work gets a separate section. This is the nearest exemplar for how to make a matched-comparison paper's main result clear without overstating its scope.

Across this small sample: one paragraph and roughly 190–205 words, background narrowed to a concrete gap, design in enough detail to interpret results, a bottom line, and two or more claims/findings enumerated near the end of the introduction. None of the three abstracts quotes a numerical effect estimate; giving a checked headline estimate with a denominator and interval may be useful for this audit, not an imitation requirement. The sample spans 3–5 figures, 0–6 tables and 10–47 references; these are descriptive ranges, not quotas or a reason to add citations or crowd the page.

## Suggested budget to leave room for the main answer

**Planning estimates, not venue rules.** Target one paragraph around 180–210 words. In the introduction, make the display decision and why same-output agreement is not exact-game correctness concrete; then contrast the nearest repeatability, exact-reference and convergence studies; then report checked, scoped findings and signpost where the evidence is. Avoid “first,” “safe,” or “works” without a precise comparison and scope. Use a distinct related-work section as the objective asks. Cite each game/estimator baseline, dataset, statistical/design precedent and closest competing study where it affects the argument; there is no measured reference target for this paper.

| Body allocation | Working budget |
|---|---:|
| Title, abstract and introduction | 1.25 pages |
| Focused related work | 0.75 page |
| Methods and experimental design (including endpoint, access/cap and inference) | 2 pages |
| Main results including **three figures + one table** | 4 pages |
| Discussion, limitations, impacts and conclusion | 1 page |

One-column full-width composites for accuracy/agreement, boundary/severity, and the locked risk–coverage result, plus a compact access/cost table, fit the historical visual budgets and the current outline if sized for legibility. The revised agreement outline adds a same-case contrast: budget its derivation and full support counts for the appendix rather than adding a fourth body figure by default. In the body, distinguish the selection-weighted headline comparison from the same-case diagnostic if the latter changes how a reader should interpret it. This is space guidance, not a mandated plot set; reallocate space around the strongest verified result. Keep headline uncertainty and scope with it, along with enough exact-reference and matched-policy evidence to stand alone. Archive per-cell counts, margins/timing diagnostics, oracle checks, settings, failure/deviation accounting and secondary sensitivities in the appendix. **Budget roughly 10–15 technical appendix pages initially** (close to the smaller observed supplement at 13 and well below the larger at 30); expand if needed for completeness. There is no NeurIPS technical appendix length cap, but reviewer reading is optional. The checklist and references are separate uncounted blocks, not part of this planning estimate.

[l]: https://proceedings.neurips.cc/paper_files/paper/2017/file/8a20a8621978632d76c43dfd28b67767-Paper.pdf
[d]: https://proceedings.neurips.cc/paper_files/paper/2021/file/32e54441e6382a7fbacbbbaf3c450059-Paper.pdf
[g]: https://proceedings.neurips.cc/paper_files/paper/2021/file/9d86d83f925f2149e9edb0ac3b49229c-Paper.pdf
[ls]: https://proceedings.neurips.cc/paper_files/paper/2017/file/8a20a8621978632d76c43dfd28b67767-Supplemental.zip
[ds]: https://proceedings.neurips.cc/paper_files/paper/2021/file/32e54441e6382a7fbacbbbaf3c450059-Supplemental.pdf
[gs]: https://proceedings.neurips.cc/paper_files/paper/2021/file/9d86d83f925f2149e9edb0ac3b49229c-Supplemental.pdf
