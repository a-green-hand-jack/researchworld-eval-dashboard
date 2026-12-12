# Sample of accepted NeurIPS main-track papers near this study's topic

Found 2026-11-28 by OpenReview title/keyword search (`api2.openreview.net/notes/search`; venue field "NeurIPS 202x poster/spotlight", not a workshop). PDFs are the **arXiv versions**, not the proceedings PDFs, so page and figure counts can differ from the camera-ready (marked below). The sample is six papers on efficient / sample-efficient LLM or model evaluation and prediction-powered / active inference. It is not a random sample of NeurIPS and is too small for more than ranges and medians.

| arXiv | Paper (NeurIPS) | main-text pages in the arXiv PDF (up to the References heading) | figures / tables in main text | references (approx.) | abstract words |
|---|---|---|---|---|---|
| 2405.17202 | Efficient multi-prompt evaluation of LLMs (2024) | 10 | 6 / 0 | ~63 (year-token count) | ~180 |
| 2406.04291 | Stratified Prediction-Powered Inference for Effective Hybrid Evaluation of Language Models (2024) | 10 | 2 / 0 | 37 (numbered) | ~177 |
| 2402.19472 | Efficient Lifelong Model Evaluation in an Era of Rapid Progress (2024) | 11 (checklist inside the PDF) | 5 / 0 | 110 (numbered) | ~170 (script's 434 counts figure text) |
| 2508.09093 | Scaling Up Active Testing to Large Language Models (2025) | 10 | 9 / 0 | ~37 (year-token count) | 138 |
| 2405.10938 | Observational Scaling Laws and the Predictability of Language Model Performance (2024, spotlight) | 13 (arXiv version longer than 10) | 9 / 1 | 115 (numbered) | 190 |
| 2511.08991 | Robust Sampling for Active Statistical Inference (2025) | 12 (arXiv version longer than 10) | 7 / 0 | 52 (numbered) | 169 |

Summary: main-text figures 2, 5, 6, 7, 9, 9 (median 6.5); main-text tables 0, 0, 0, 0, 0, 1; references about 37-115 (median about 57); abstracts about 140-190 words; five of six place a figure on page 1 or 2 that states the setting or headline result.

Method and its limits (`sample_stats.py`, `sample_captions.py`): captions found by a regex on PyMuPDF text; references by counting `[n]` entries where the list is numbered, otherwise by counting year tokens (approximate, +-10); the introduction contribution list read by eye (PromptEval and Lifelong end the introduction with a bullet list that points to sections; Observational Scaling Laws with a paragraph; StratPPI and Robust Sampling in prose).
