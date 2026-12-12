# How the venue's accepted papers are written

**Sample.** 10 camera-ready ICML papers from PMLR volumes 235 (ICML 2024) and 267 (ICML 2025), chosen by title for topic proximity (statistical inference, conformal / sequential / semiparametric estimation, a theory-and-experiment profile) and for being retrievable as PDFs; not random, and only one (Zrnic & Candès, *Active Statistical Inference*, ICML 2024) is in the prediction-powered-inference family. Counts are from `scripts/survey_icml.py` (PyMuPDF text, regex on captions and headings), raw output in `data/survey_icml.json`. Counts are heuristic: "main pages" = pages up to the one on which References or Impact/Acknowledgements start (camera-ready is 9 pages, so a reported 9-10 means a 9-page body); reference counts are year-pattern matches in the reference list (one paper returned 0 and is excluded). Treat as ±10%. The papers were not hand-checked beyond the two abstracts and introductions read below.

Papers: zrnic24a, wang24ad, shekhar24a, angelopoulos24a, ai24a, patil24a, chen24c (v235); gasparin25a, areces25a, neopane25a (v267), `https://proceedings.mlr.press/<vol>/<key>.html`.

| | min | median | max |
|---|---|---|---|
| Main-text figures (by caption; subfigures count once) | 0 | 2 | 4 |
| Main-text tables | 0 | 1 | 2 |
| Algorithm boxes in main text | 0 | 0 | 3 |
| Reference entries | 18 | 31 | 57 |
| Abstract words | 83 | 165 | 210 |
| Introduction words | 302 | 744 | 1485 |

Papers with a real-data empirical section (zrnic24a, wang24ad, ai24a, gasparin25a, chen24c) hold 2-4 figures and 0-2 tables; the theory-only ones hold 0-2 figures.

## Abstract (read for zrnic24a, neopane25a; lengths for all)
One paragraph, 130-210 words, no citations or numbers beyond rare headline ones. Order: field/problem -> what existing methods cannot do -> the proposal in one sentence -> what is guaranteed (validity "for any black-box model, any data distribution") -> what the evidence shows, in words ("achieves the same accuracy with far fewer samples", datasets named by field: public opinion, census, proteomics). Gains are stated in the abstract only qualitatively or in one short quantified clause; the intro carries the number ("over 80% of the sample budget").

## Introduction
In the sample 300-1500 words (median about 750), starting from the application motivation (remote sensing, AlphaFold, elections), then the pitfall (biased predictions), the question, the idea in plain words, how it relates to the closest prior work (PPI is named in the second paragraph of zrnic24a and positioned as "different in scope"), and then a numbered or prose list of contributions (the script finds the word "contributions" in the introduction of 8 of 10; at least 3 use an explicit list) and an organisation paragraph (neopane25a). Related Work is its own numbered section in 3 of the 10 (zrnic24a, neopane25a, chen24c, by heading), merged into the setup section in 1 (gasparin25a) and absent as a heading in the others (positioning sits in the introduction); where present it was not measured beyond its heading.

## Body structure
Typical: 1 Introduction, 2 Setup/Problem, 3 (Related Work), 4-5 Method and Theory (theorem statements with assumptions in the text, proofs deferred to appendix), 6-7 Experiments, 8 Discussion/Conclusion, then Impact Statement, References, Appendix. zrnic24a's abstract names real datasets from public opinion research, census analysis and proteomics; I did not read its experiments section.

## Evidence conventions visible in the sample
Not measured in detail. From the section headings and counts: theory with stated assumptions plus simulations and/or real data (headings "Experiments", "Simulations", "Real Data Applications"), at most two tables, one to four figures, a closing Discussion or Conclusion section; error-band and appendix conventions were not checked and are the field's usual practice, not a finding of this survey.

## What this suggests for this paper (a proposal to `story-repo` and `paper-repo`; they decide)
- Abstract about 150-200 words, with one quantified clause at most, written last from realised numbers.
- Introduction about 700-900 words with the three things held fixed, the question, a contribution list of three or four items tied to the claims, and the closest-work positioning (PPI/PPI++, cross-PPI, stratified PPI, active inference).
- Main text: <=4 figures, <=2 tables, 1 algorithm box; Related Work one compact section; Discussion & Limitations in the main text (the task and the reviewers both ask for it).
- Reference list of 35-55 entries.
