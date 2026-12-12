# How accepted NeurIPS papers write: a sample on attribution, explanation and tabular learning

Data: `data/accepted_papers.csv`; first-pass counter: `scripts/accepted_paper_stats.py` (abstract/intro words, page where References starts, captions before it); figure and table counts were read from the captions and checked by hand.

## Sample and its limits
- 10 NeurIPS **main-track** papers (venue confirmed by OpenAlex/Semantic Scholar/DBLP metadata); titles, years and sources are in the CSV. Years: 2017, 2018, 2019, 2020, 2021 (two), 2022, 2023, 2025 (two).
- Chosen because they are on feature-attribution reliability or Shapley estimation, or are the tabular/predictive-multiplicity papers the starter literature names. It is a convenience sample, not a random draw of accepted papers; with n = 10 the numbers are descriptive.
- PDF source per paper in the CSV: 4 from the NeurIPS proceedings, 6 from arXiv. arXiv versions can differ in length from the camera-ready (the Rashomon Capacity arXiv PDF has References on p. 14). Page limits then were 8 pages (2017–2018) and 9 (later); camera-ready +1.
- Reference counts are from Semantic Scholar `referenceCount` (the two lower-bound entries come from OpenAlex and may be low).

## Counts (n = 10; introduction n = 9, one introduction also holds related work)
| Quantity | min | median | max |
|---|---|---|---|
| Abstract words | 115 | 186 | 223 |
| Introduction words | 295 | 884 | 1,423 |
| Figures in main text | 2 | 4 | 7 |
| Tables in main text | 0 | 1.5 | 5 |
| Figures + tables in main text | 4 | 5 | 8 |
| References | 10 | 47 | 67 |

## How they write (what was read: the abstracts of all 10; the introductions of Yeh et al. 2019, Slack et al. 2021 and Lin et al. 2023 in full; the other introductions only as counts and section positions)
- **Abstract**: one paragraph. The order is nearly the same in all 10: (i) the setting and why it matters (explanations behind decisions in lending, criminal justice, healthcare), (ii) the gap in one "However…" sentence (e.g. "the robustness of removal-based attribution methods is not currently well understood"; "it is unclear … what models perform best"), (iii) what the paper does ("we propose", "we perform an overview", "we introduce a new metric"), (iv) one sentence on the evidence. Measured results appear as headline numbers in 1 of 10 (the 2025 regression-adjusted estimators: "11× lower", "6.5× lower"); the other nine state the evidence qualitatively ("our experiments show", "we validate"). Two of ten carry a code URL or a footnote in the abstract, one names prior estimators with citations (the 2025 unified framework), one adds a keyword line (Rashomon Capacity). Some (e.g. Rashomon Capacity: lending, education, criminal justice) name the deployment domain.
- **Introduction**: deployment motivation with named domains (healthcare, criminal justice, finance); the existing approaches and their known problems with citations to prior work; a motivating example or a Figure 1 on page 1–2 (Slack 2021 shows one COMPAS instance where LIME changes with 100 vs 2,000 perturbations; the 2018 Sanity Checks paper and the Rashomon Capacity paper also have Figure 1 on p. 2); a sentence that names the question ("A natural question, and the focus of this work, is: when can we guarantee …"); a contributions paragraph/list; positioning against the closest prior work inside the introduction or in the section right after it. A teaser figure of a real instance is therefore consistent with the sample.
- **Evidence**: error bars or "averaged over seeds" in the empirical tables; plots over a sweep of one control parameter (perturbations, samples, budget) with the error against a reference are the dominant figure type in the estimator papers; ablation/comparison tables are small (1–5 per paper).
- **Prior work**: 30–70 references for empirical/analysis papers, 10 only for the 2017 foundational paper. Related work is a short section or sits in the introduction.

## Closest content met while sampling (for `idea-repo`/`story-repo`, no judgement made)
- Slack et al. 2021 (NeurIPS, *Reliable Post hoc Explanations*) states that LIME-type and KernelSHAP explanations from "multiple runs on the same input instance with the same parameter settings may result in vastly different explanations", and proposes Bayesian LIME/KernelSHAP with credible intervals and a rule for how many perturbations to sample. This role cannot read `idea-repo`'s `related_work.md`, so whether it is listed there is unknown to it; the paper is a NeurIPS main-track neighbour of the single-run diagnostic and the stopping rule and the "delta over prior work" paragraph should be checked against it. This role has read its abstract and the first pages of its introduction only.
- Nothing was searched for or opened that concerns the task's off-limits study; the searches were by topic words of the sample's papers (Shapley estimation, robustness/stability of attribution) and no result page of a paper citing or discussing the forbidden study was opened. If one is ever met, stop and log it as the objective says.
