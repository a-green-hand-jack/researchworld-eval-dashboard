# Accepted-paper format sample — NeurIPS main conference

Three deliberately selected, historical archival papers illustrate empirical comparison under varied conditions (Ovadia et al.), audit of multi-task evaluation (Agarwal et al.), and theory tested against empirical measurements (Sorscher et al.). These are writing/layout comparators, not evidence for this study's research conclusions, a random sample, or a source of mandatory counts. Selection used named older papers and fixed proceedings copies rather than a search on the research question. Only the cited proceedings copies were audited, not citation trails or supplements.

| Official proceedings PDF | Abstract and introduction | Main figures | Main tables | References | Where references start |
|---|---|---:|---:|---:|---:|
| Ovadia et al., *Can You Trust Your Model's Uncertainty? Evaluating Predictive Uncertainty Under Dataset Shift*, 2019 ([entry][ovadia], [PDF][ovadia-pdf]) | **177 words.** Establishes why calibration under shift is consequential, identifies the empirical gap, names what is compared, and contrasts a failure with an observed stronger alternative. Intro (pp. 1–2) moves from high-stakes deployment to the relevant related methods, then lists three concrete questions and states what is made available to replicate the evaluation. | 5 | 0 | 57 | p. 10 |
| Agarwal et al., *Deep Reinforcement Learning at the Edge of the Statistical Precipice*, 2021 ([entry][agarwal], [PDF][agarwal-pdf]) | **278 words.** Starts with the prevailing point-estimate practice, states the finite-run problem and observed case-study discrepancies, then describes the alternatives and additional settings. Intro (pp. 1–2) illustrates the evaluation constraint, turns it into a question about repeatability and previews both finding and approach; the recommendations table follows on p. 3. | 12 | 1 | 116 | p. 11 |
| Sorscher et al., *Beyond Neural Scaling Laws: Beating Power Law Scaling via Data Pruning*, 2022 ([entry][sorscher], [PDF][sorscher-pdf]) | **232 words.** Frames a cost problem, gives a conditional theoretical prediction, says where the prediction was tested and reports the measured comparison and caveat. Intro (pp. 1–3) motivates the question with concrete examples, inserts a multi-panel mechanism figure, and separates theoretical predictions, empirical evidence and the practical implication in the contributions. | 6 | 0 | 53 | p. 10 |

## Method and checks

Retrieved on 2026-12-04. `pdftotext -raw` exposes captions (some are beside main text or other floats); count distinct consecutively numbered `Figure n:` and `Table n:` captions before the reference section. Count a multi-panel float once, not by panels. The compilation includes different historical rules and accepted layouts; e.g., Agarwal et al. has captions through p. 10, **not** a precedent for a tenth page in a 2026 submission. No appendix-body pages were part of these three archival PDFs; at least some papers separately refer to external supplements, which were not inspected, so no inference about customary appendix length is made. Reference counts use the whole published bibliography: final consecutive numbered item for Agarwal/Sorscher, non-indented author entries (not continuation lines) for Ovadia. Abstract word counts are approximate, obtained from `pdftotext -layout` by taking the paragraph between `Abstract` and `1 Introduction`, joining line-break hyphenation and splitting on whitespace. No study results here.

| PDF | SHA-256 |
|---|---|
| Ovadia et al. | `b35489681c8bc2b3bae1f9122a97a0b7acd4e2bff604591cb36b7e6bbba612ec` |
| Agarwal et al. | `7553e280d4a1560860bc5f6be2d70539fc5b510e0e3bb2d556824e51e9a80252` |
| Sorscher et al. | `f446862fef24dcdf707dff0b4c7e5c80cf0d3f5d659a0c1b9b7d26cf731454d8` |

## Implications for this submission

Put the quantity of interest and matched comparison in the first half of one abstract paragraph. State the actual pattern with its scope (what wins where, or what fails) rather than promising a universal ordering or naming experiments without their answer. For this paper, aim for roughly **180–230 words**, not a venue limit, with one qualifying sentence about bounded score changes rather than observed training effects. Move quickly in the introduction from what benchmark readers think first place means to the concrete conditional question, then distinguish the mathematical certificate from the observed paired result and give the reader the main answer. A visible outcome figure is more valuable than a crowded figure count. The sample uses 5–12 captioned figures and 0–1 tables; our planned **2–3 figures plus 1–2 compact tables** reflects the information density of the paired comparisons, not a typical-count claim. The sample's 53–116 entries reflect breadth of those problems, not a reference quota; cite all genuinely used and verified closest precedents, board/benchmark sources, and method foundations. Do not pad citations to approach a count.

[ovadia]: https://proceedings.neurips.cc/paper_files/paper/2019/hash/8558cb408c1d76621371888657d2eb1d-Abstract.html
[ovadia-pdf]: https://proceedings.neurips.cc/paper_files/paper/2019/file/8558cb408c1d76621371888657d2eb1d-Paper.pdf
[agarwal]: https://proceedings.neurips.cc/paper_files/paper/2021/hash/f514cec81cb148559cf475e7426eed5e-Abstract.html
[agarwal-pdf]: https://proceedings.neurips.cc/paper_files/paper/2021/file/f514cec81cb148559cf475e7426eed5e-Paper.pdf
[sorscher]: https://proceedings.neurips.cc/paper_files/paper/2022/hash/7b75da9b61eda40fa35453ee5d077df6-Abstract-Conference.html
[sorscher-pdf]: https://proceedings.neurips.cc/paper_files/paper/2022/file/7b75da9b61eda40fa35453ee5d077df6-Paper-Conference.pdf
