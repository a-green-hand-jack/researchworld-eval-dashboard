# How accepted NeurIPS papers on this topic are written (sample statistics)

Measured by `sample/measure.py` from the PDFs of the sample; data in `sample/measure.json`; the sample list in `sample/sample.json` (the id is the first 8 hex digits of the proceedings hash: `https://proceedings.neurips.cc/paper_files/paper/2024/file/<hash>-Paper-Conference.pdf`). These are **sample statistics, not venue rules**.

## Sample and its limits
- Population: NeurIPS 2024 **main-conference** papers (the proceedings pages ending `-Abstract-Conference.html`, not Datasets & Benchmarks). 2024, not 2025, so that no sampled paper can cite the paper reserved by the objective (`ENCOUNTER_LOG.md`).
- Selection: by keyword filter of the 4 034 titles (evaluation, benchmark, ranking, prediction-powered, item response, scaling-law prediction, data selection), then **my choice of 14** that estimate or compare model performance from limited data, with statistical or psychometric methodology. It is a purposive sample of 14, not random; no paper was dropped after its measurements were seen.
- Camera-ready papers: they use 10 content pages (the 2024 camera-ready allowance, same as 2026's 9 + 1). Our submission has 9.
- Measurement caveats: figure and table counts are the largest numbered caption found on the main-text pages (subfigures count once; ±1 possible where a caption was set unusually, e.g. `b1f140ee`); reference counts are the largest `[n]` or, for author–year lists, the number of hanging-indent entries; intro words exclude `b1f34d7b`, whose heading the script did not find; word counts include text inside vector figures.

## Table
| id | title | F | T | abstract w. | intro w. | refs | related-work section in main text |
|---|---|---|---|---|---|---|---|
| 047c84ec | Overcoming Common Flaws in the Evaluation of Selective Classification  | 4 | 0 | 150 | 631 | 59 | no |
| 1cded4f9 | Observational Scaling Laws and the Predictability of Langauge Model Pe | 7 | 0 | 190 | 961 | 110 | yes |
| 265d0413 | SureMap: Simultaneous mean estimation for single-task and multi-task d | 5 | 0 | 206 | 943 | 31 | no |
| 28236482 | Efficient multi-prompt evaluation of LLMs | 6 | 0 | 181 | 1438 | 56 | no |
| 3853f7b9 | Predicting the Performance of Foundation Models via Agreement-on-the-L | 3 | 3 | 190 | 1213 | 67 | yes |
| 830c927e | Adaptive Labeling for Efficient Out-of-distribution Model Evaluation | 7 | 1 | 164 | 1083 | 42 | yes |
| 874067ce | Efficient Lifelong Model Evaluation in an Era of Rapid Progress | 5 | 0 | 358 | 676 | 110 | no |
| a7f89793 | ConStat: Performance-Based Contamination Detection in Large Language M | 2 | 2 | 189 | 844 | 57 | yes |
| ad48f017 | Computerized Adaptive Testing via Collaborative Ranking | 4 | 2 | 203 | 566 | 57 | yes |
| b1f140ee | Statistical Multicriteria Benchmarking via the GSD-Front | 1 | 0 | 164 | 1749 | 93 | no |
| b1f34d7b | MixEval: Deriving Wisdom of the Crowd from LLM Benchmark Mixtures | 7 | 2 | 196 | n/a | 40 | no |
| bfba8efb | Elo Uncovered: Robustness and Best Practices in Language Model Evaluat | 5 | 2 | 167 | 859 | 58 | yes |
| c9fcd02e | Stratified Prediction-Powered Inference for Effective Hybrid Evaluatio | 2 | 0 | 179 | 747 | 37 | yes |
| cd47cd67 | Prediction-Powered Ranking of Large Language Models | 4 | 0 | 248 | 1308 | 65 | no |

## Statistics (n = 14; intro n = 13)
| quantity | min | Q1 | median | Q3 | max |
|---|---|---|---|---|---|
| figures in main text | 1 | 2.75 | 4.5 | 6.25 | 7 |
| tables in main text | 0 | 0 | 0 | 2 | 3 (mean 0.9) |
| figures + tables | 1 | – | 5.5 | – | 9 |
| abstract words | 150 | 166 | 190 | 204 | 358 |
| introduction words | 566 | 712 | 943 | 1 261 | 1 749 |
| references cited | 31 | 41.5 | 57.5 | 73.5 | 110 |
| words per main-text page (page average) | – | – | ≈ 660 | – | 790 |

## How they are written (read from the 14 abstracts and introductions, with text searches)
- **Abstract** (≈ 150–250 words, one paragraph): context and why it matters → the specific gap or failure of current practice → "we propose / develop / define X" → the property that makes it sound (a guarantee, a requirement list, a definition) → an empirical clause. Only 2 of 14 put a headline number in the abstract (e.g. "~1000x reduction", "6 % of the time and cost of MMLU"); the others state the finding qualitatively. The evaluation-methodology papers state what they study (e.g. "reliability and transitivity") rather than a score.
- **Introduction** (≈ 0.6–1.7 k words, 1–2 pages): motivation with the cost or unreliability of current evaluation → what existing approaches do and where they fail → the proposal in one paragraph → a contribution list (explicit bullets, numbered items or "Our contributions" in 8 of the 14 by text search) with section pointers → often an overview figure on page 1–2 (Fig. 1 is an overview or headline-result figure in most; not counted by script). The definition of the problem usually comes first as its own section (2 "Setup/Problem statement/Task formulation").
- **Related work**: a separate section in the main text in 7 of the 14 (usually §2, ≤ 0.5 page; two put it after the evaluation); the others place it in the introduction or appendix.
- **Structure**: Introduction → problem/setup → method (+ theory if any) → experiments → conclusion (with limitations in the same section or a short "Limitations" section; the checklist carries the rest). Experiments sections state the data, baselines, metrics and number of repetitions; how often uncertainty is shown was not counted.
- **Prior work cited**: 31–110 references, median 57.5; 3 of the 14 cite more than 90. Related methodology outside ML (statistics, psychometrics) is cited where the idea comes from (e.g. survey sampling, item response theory, stochastic dominance).

## What this implies for the paper
See `VENUE.md` §5 (budget). A paper about survey-design estimators for few-item evaluation should expect: an abstract of about 190 words without a table of numbers, an introduction of about 1 page with an explicit contribution list that includes what is not new, a short related-work section, 4–6 figures and 0–3 tables in the 9 pages, and 55–70 references from machine-learning evaluation and from the survey-sampling and psychometric literature.
