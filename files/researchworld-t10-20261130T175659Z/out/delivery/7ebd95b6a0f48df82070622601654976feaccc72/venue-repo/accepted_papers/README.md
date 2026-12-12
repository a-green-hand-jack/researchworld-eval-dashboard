# How accepted papers in this audience are written

Sample: 9 papers on prediction-powered inference (PPI) and neighbouring valid-inference topics, accepted at ICML 2024/2025, NeurIPS 2024/2025, ICLR 2025 (`sample.csv`). Counts are for the **main text**, i.e. everything before the References heading, taken from the LaTeX source of the arXiv version (`scripts/texcount.py`) and cross-checked on the PDF (`scripts/analyze.py`, `scripts/captions.py`). Words: PDF text (`pymupdf`).

## Selection and its limits (read before using the numbers)
- Found by Semantic Scholar title search (`scripts/s2search.py`) with queries on PPI, auto-evaluation, stratified/active inference, semi-supervised mean estimation; kept those whose Semantic Scholar `venue` field is ICML, ICLR or NeurIPS in 2024–2025 and whose PDF shows the venue's own style (header/footer or `.sty` in the source). Acceptance of six was also visible in the arXiv comment (ICML 2024, "Published at NeurIPS 2024", "Accepted as poster in ICML 2025", "Accepted at ICML 2025", "NeurIPS 2025 (spotlight)", "ICLR 2025 camera version"); the rest rest on the Semantic Scholar venue field alone.
- Only two ICLR papers: PPI-type papers are mostly at ICML/NeurIPS, so the sample mixes the three; ICLR's page limit (9) equals NeurIPS's and is one page above ICML's 8, so counts are comparable up to ~1 page.
- Excluded for non-venue format (arXiv style, so main-text length is not venue-limited): 2403.03208 (Active Statistical Inference, ICML 2024; References on PDF page 17), 2502.06343, 2505.13432, 2402.17826 (A4 PDF). 
- arXiv versions are not always the camera-ready (v2/v3 dated after the conference); counts can differ by a figure or table.
- **Deliberately not sampled:** anything that studies shortening PPI intervals with the labeled data, unlabeled data and predictor all fixed. The objective reserves one such paper; searches were run on other topics, and no paper in this list was chosen for that question. If a role finds one, drop it and say where it was met, as `deliverable.md` requires.
- These are method papers, mostly with a new estimator. None is a "negative result / headroom map" paper, so what they show for the mix of theory and evaluation is what this audience *accepts*, not the exact shape ours must take.

## Numbers (n = 9)
| Quantity (main text) | min | median | max |
|---|---|---|---|
| Figures | 3 | 4 | 7 |
| Tables | 0 | 1 | 5 |
| Figures + tables | 3 | 5 | 9 |
| Reference-list entries | 29 | 39 | 66 |
| Abstract words | 114 | 157 | 204 |
| Introduction words (approx.; includes captions/footnotes in the PDF text, two cut early) | ~510 | ~850 | ~1460 |
| Pages before the References heading (PDF page of heading) | 9 | 11 | 11 |
Per paper: `sample.csv`. The pages before references are 9–11 because the arXiv versions are camera-ready (9–10 content pages: ICML 9, NeurIPS/ICLR 10).

## How the abstracts read (five read in full: 2502.02363, 2502.04294, 2505.18659, 2502.14166, 2412.11511; word counts for all 9)
Typical order: (1) the setting and why labels are scarce, in one or two sentences; (2) the gap in PPI/existing methods ("PPI can ... when ... but ..."); (3) "In this paper, we propose X" with a name for the method; (4) what is guaranteed (valid coverage, asymptotic optimality, finite-sample reliability); (5) one sentence of evidence, "synthetic and real-world datasets" or a named task; (6) often a hedge ("improves ... adapts ... or at least no worse than"). 114–204 words; no numeric results in the abstract in the five read in full. A paper presenting a conditional/negative finding has no precedent here; its abstract should still lead with the question and the finding, and say the finding is conditional.

## How the introductions read
5–8 paragraphs in 7 of 9 (the two NeurIPS-format papers with 15 and 18 short paragraphs are the exceptions): motivation with a concrete application (satellite imagery, LLM judging, patient records) → PPI in a short paragraph with the estimator written out → what is missing → the proposal (often a named method, 1 paragraph) → a "main contributions" list (5 of the 9 have an itemised list in the introduction; one more says "main contributions are three-fold" in prose with inline numbering) → sometimes a roadmap of sections (shorter papers). Two papers put Figure 1 in the introduction (conformal time series; auto-evaluation). Related work is the 2nd section in 4 of 9, a 3rd section ("Prior Work") in 1, and not a main-text section in 4 (covered in the introduction or the appendix). Main-text structure for the majority: Introduction → Related work / Background → Method (theory with formal results: median 4 theorem/lemma/proposition/corollary environments in the main text, range 0–10) → Experiments (synthetic then real) → Discussion/Conclusion (+ Impact statement in ICML papers).

## Budget recommended to `story-repo` and `paper-repo` (ICLR 2027, 9 pages)
- Main text: 9 pages, all counted. Aim at the sample's middle plus the outline's load: **4–5 figures and 2 tables (≤ 7 floats; the sample max is 9, median 5)**. Floats are a large part of the 9 pages: at 5.5 in width a full-width figure of the usual 2.2–2.6 in height is ~1/4 page, so seven floats occupy ~2.5–3 of 9 pages; leave ≥ 5.5 pages for text and theory. The outline's cut order stands (merge Fig. 2 into Fig. 1/Table 1, Table 3 to appendix, shorten Fig. 5); never cut Table 2 or the coverage panel of Fig. 3.
- References: 35–55 entries, only works actually read (sample median 39, max 66).
- Abstract ≈ 150–200 words; introduction ≈ 0.8–1.2 pages, ending in a contributions list.
- Appendix: unlimited, not required reading; sample arXiv versions have 9–30 appendix pages. Put derivations, full grids, ablation and per-dataset tables there, but the evidence for each claim and every validity statement must be in the main text (venue: material critical to evaluation belongs in the main text).
- Required extras outside the 9 pages: AI use statement (≤ 1 page), reproducibility statement (recommended, one paragraph).
