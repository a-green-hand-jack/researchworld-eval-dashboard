# How accepted papers on this topic are written (measured sample)

**Sample.** Eight papers on experiments / treatment-effect estimation under interference, accepted at NeurIPS, ICML or ICLR (found by an OpenAlex title/abstract search through 2024-10, venue taken from OpenAlex's record). I read each as a PDF (`data/accepted_sample.csv`; the script that fetched them is `scripts/fetch_sample.py`, the measuring script `scripts/measure_sample.py`; the counts were then checked by hand against the captions and reference lists). Two further candidates (NeurIPS 2024 higher-order causal message passing, ICML 2024 Ricci curvature) were dropped because no readable PDF was obtained. None of the eight is the withheld paper, and none was chosen by searching for it.

**Limits of the numbers.** n = 8, one topic. Five of the eight copies are arXiv versions whose main text is longer than the conference's page limit (references start on page 13, 25, 16, ... in `references_start_page`), so their figure/table counts are *upper* bounds for the conference version. Reference counts are the numbered-list maximum or a year-pattern count (±3). Intro length is words between the "Introduction" heading and the next section heading (approximate). Read them as ranges, not norms.

| quantity | min | median | max |
|---|---|---|---|
| abstract length (words) | 132 | 182 | 232 |
| introduction length (words) | 552 | ~1075 (about 1.5–2 pages at NeurIPS's 10 pt single column) | 1550 |
| figures in main text | 0 | 2 | 4 |
| tables in main text | 0 | 1 | 3 |
| references | 25 | 41 | 73 |

## What the abstract and introduction do (read in the eight PDFs)
- **Abstract (one paragraph, 130–230 words).** All eight follow: setting and why the standard approach fails (interference breaks SUTVA / the usual estimator is biased) → what the paper proposes or studies → what is shown (theory: bias, variance, rates, minimax) → how it was checked (simulation; five also a real graph or a simulator: Amazon reviews, a social-network experiment, ride-hailing, semi-synthetic data on the BC and Flickr networks, Facebook-Stanford3). Few state a number; most end on a qualitative claim of superiority or robustness.
- **Introduction (≈550–1550 words).** Opens with the platform/A-B-test motivation → interference and SUTVA → what existing designs/estimators do and their gap (unbiased-but-high-variance HT versus biased difference-in-means) → what this paper does. About half say "contribution(s)" in the introduction; one uses a bulleted list (ICML 2024), one merges related work with contributions (ICLR 2024).
- **Related work.** A numbered section in the main text in only two of the eight (ICML 2024, ICLR 2024); the others place it in the introduction or push it to the appendix.
- **Experiments.** Synthetic outcomes on synthetic or public graphs; error summarised as bias, s.d., MSE/RMSE (tables of mean ± s.d. over repeated random assignments), 95% CI coverage in one paper (NeurIPS 2020), error against one key parameter in a figure. The sample's graphs: SBM (one paper), Barabási–Albert (two), Facebook-Stanford3 (one), bipartite review graphs.
- **Limitations.** None of these (2019–2024) has a limitations section; the word occurs ≤ 2 times in each. This is not a norm to copy: NeurIPS 2026's checklist asks about limitations (item 2) and the objective requires a "discussion and limitations" section.
- **Proofs and extra results** go to the appendix, 2–25 pages after the references in these copies (median ≈ 14).

## Budget for this paper (a recommendation derived from the sample and the venue's limits; the venue prescribes none of it)
- Main text ≤ 9 pages including all figures and tables (hard limit, see `venue.md`).
- Abstract ≈ 150–220 words; introduction ≈ 1.25–1.75 pages ending with an explicit list of contributions; related work ≈ 0.5–0.75 page, as its own section (the objective requires one).
- Main text: **3–4 figures and 2–3 tables**. This is above the sample median (2 / 1) because this study is empirical and its claims (accuracy, determinants, failure conditions) each need an uncertainty-bearing display, but at most 4 + 3 fits 9 pages only if each figure is ≤ ~0.25 page. Everything else (per-graph and per-parameter grids, ablations, sensitivity) goes to the appendix, which has no page limit.
- References ≈ 35–60 entries, all of them works actually read (the objective forbids invented citations); the starter list gives 11 and the sample's median is 41.
- Appendix: unlimited; the sample's appendices run 2–25 pages (median ≈ 14). Reviewers need not read it, so every claim's evidence must be in the main text.
