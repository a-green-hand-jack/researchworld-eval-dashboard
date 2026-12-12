# Accepted-paper profile (NeurIPS main track, close to this study)

**What this is.** A measured sample of 14 NeurIPS main-track papers (2022–2024, camera-ready proceedings PDFs) whose topic is evaluation methodology, ranking / pairwise comparison, or sensitivity of conclusions to data — the audience this paper addresses. It is *not* a random sample of NeurIPS.
**Selection rule (reproducible).** (1) Index pages `proceedings.neurips.cc/paper_files/paper/{2022,2023,2024}` were fetched on 2026-11-30 (links ending `-Abstract-Conference.html` = main track). (2) Titles were filtered with keyword lists (`leaderboard|elo|bradley|ranking|statistical|influence|poison|bootstrap|reproducib|evaluat…|benchmark…|rethinking|revisiting|…`, see `select.py`). (3) From the matches this role chose by title 14 papers on evaluation/ranking/data-sensitivity; selection was by title, before any measurement, and no paper was dropped after measuring. 2025 was not used (proceedings index not available in the same form; also avoids papers that postdate the starter list). Two of the 14 are theory-led (Elo via Markov chains; QRJA) and are kept so that the range is visible.
**Excluded by the task:** the study's own "published paper" is not in the sample; all 14 are dated ≤ 2024, before it, so none can cite it. No page about it was opened.
**Caveats.** (a) The PDFs are camera-ready: NeurIPS allowed 9 pages at submission and 10 in camera-ready (2023–2024), so main text here is up to 10 pages; scale down ≈10% for a 9-page submission. (b) Counts come from PDF text (`measure.py`, PyMuPDF): figure/table = highest numbered caption before the References heading; abstract/intro words from heading to heading; reference count = highest `[n]` index, else number of `YYYY.` year tokens in the bibliography, with the Semantic Scholar `referenceCount` alongside (`results.csv`, `s2_refcounts.json`): the two differ by up to ~15, so read reference counts as ±10. (c) Two cells are blank because extraction failed (GSD-Front: figure page is a vector-text dump, so its figure count is unknown; the Influence-Functions paper and the T2V paper: intro heading did not parse). (d) n = 14: medians are descriptive, not norms.
Files: `select.py` (keyword filters over the index pages; the title list printed from it was read to choose the 14), `sample.json` (titles, URLs, SHA-256 of the PDFs used), `measure.py`, `auto_raw.json` (raw output), `results.csv`, `s2_refcounts.json`.

## Results (n = 14; blank cells excluded)
| quantity | min | Q1 | median | Q3 | max |
|---|---|---|---|---|---|
| figures in main text (n=13) | 3 | 3.5 | **4** | 5.5 | 8 |
| tables in main text (n=14) | 0 | 0 | **1** | 3.25 | 4 |
| figures + tables (n=13) | 3 | – | **7** | – | 9 |
| abstract words | 76 | 155 | **193** | 233 | 275 |
| introduction words (n=12) | 616 | 797 | **956** | 1236 | 1770 |
| reference-list entries (±10) | 19 | 43 | **62** | 76 | 133 |
| total PDF pages incl. appendix | 15 | – | **29.5** | – | 41 |

(T2V paper's intro count, 201, was a parse failure and is blanked in `results.csv`; the Influence-Functions paper's intro did not parse.)

## How these papers are written (from reading the 14 abstracts and the page-2/3 floats)
- **Abstract**, 150–275 words, one paragraph: (1) a sentence on how the object is used ("Elo … increasingly used to evaluate LLMs", "LLMs are often ranked by …"); (2) a **gap** opened by "However"/"Surprisingly" (what practice cannot say or assumes); (3) "we study/propose …" naming the question or the tool; (4) **concrete numbers** in the result sentence (e.g. "<60% ranking accuracy", "pass@k reduced by up to 19.3–28.9%", "GeminiPro gets 42.7% on MMMU with no image"); (5) a consequence/guideline sentence. Negative/“surprising” findings are headline material in this audience ("Do Not Learn Preference Rankings", "a Mirage?", "Are We on the Right Way?").
- **Introduction**, median ≈0.95 k words (≈1.5 pages; IQR 0.8–1.2 k): use of the object → the gap (what current practice reports and why it does not answer the question) → the question or axioms → what is done → contributions; 11 of 13 parsed intros contain the word "contribution(s)" (bullet list or sentence), 9 of 14 papers place a **Figure 1 (overview / headline result) on page 2 or 3**.
- **Floats**: median 4 figures and 1 table in the main text; 7 floats together (range 3–9). 5 figures + 4 tables (the outline's maximum, 9 floats) would be at the top of this audience's range under a **9-page** limit — see the budget below.
- **Citations**: median ≈ 62 entries in the reference list (IQR 43–76); empirical evaluation-analysis papers cluster at 40–75; the survey-like or protocol papers go to ~120–130.
- **Appendix**: every sampled paper carries an appendix (median total length ≈ 3 × the main text); main text stands alone, appendix holds extra replicates, proofs, protocol/prompt details.
- **Evidence style** typical of the evaluation-methodology papers: simulated + real data side by side; ablation/control stated in the main text; limitations and guidelines stated in the paper (not only an appendix).
