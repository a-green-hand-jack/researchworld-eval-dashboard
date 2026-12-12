# How accepted NeurIPS main-track empirical papers are written

All numbers below are **measurements on a sample of 24 papers**, made by `accepted-sample/analyze.py` from the published PDFs; per-paper values are in `accepted-sample/metrics.json`. The planning budget at the end is a derivation by the venue role, not a venue rule.

## Sample and its limits
- **Population:** NeurIPS **2024** main-track papers (proceedings https://papers.nips.cc/paper_files/paper/2024, 4,034 "Abstract-Conference" entries). NeurIPS 2025 proceedings were not complete on the site and the 2026 proceedings do not exist yet (notification was 2026-09-24), so 2024 is the newest edition read. The 2024 limit was 10 content pages for the camera-ready, which also equals the 2026 camera-ready length (9 + 1); the 2026 *submission* limit is 9 pages.
- **Selection (`accepted-sample/select_candidates.py`):** titles matching evaluation/analysis keywords (empirical, evaluat, reliab, robust, tabular, explanation, attribution, interpretab, benchmark, revisit, understanding, ...), with titles containing "SHAP"/"Shapley" excluded on purpose so that the sample cannot touch the study the objective keeps out of reach; a seeded shuffle took 200 of the 459 matches; abstracts matching empirical-study phrasing and not theory phrasing left 50; **24 were then picked by hand** by title as evaluation/analysis-type papers (the hand step is a bias: it favours benchmark/analysis papers over method papers). `accepted-sample/sample.json` lists the 24.
- The sample is mostly vision, language and interpretability papers; none is on tabular data. It is a sample of accepted camera-ready papers, so it shows how accepted work looks, not what separates accepted from rejected submissions. Page, figure and table counts are regex and layout estimates on PDFs (±0.3 page; a caption missed by the regex is not counted). Reference counts are the largest `[n]` of the reference list and exist only for the 19 papers with numbered references; the other 5 use author-year references and were not counted.

## What they look like (n = 24 unless noted; min / quartiles / median / max)
| Property | min | Q1 | median | Q3 | max |
|---|---|---|---|---|---|
| Main text length, pages before the references | ≈9.1 | 9.6 | ≈10 | 10.1 | ≈10.3 |
| Abstract, words | 104 | 159 | 196 | 223 | 320 |
| Abstract, sentences | 1 | 6 | 8 | 10 | 17 |
| Introduction, words (n=23) | 487 | 689 | 785 | 935 | 1636 |
| Introduction, citations (n=23) | 2 | 7 | 12 | 16 | 32 |
| Figures in main text | 0 | 5 | 5 | 6.75 | 11 |
| Tables in main text | 0 | 0 | 2 | 3 | 6 |
| Figures + tables | 1 | 5 | 7.5 | 9 | 15 |
| Reference list, entries (n=19, numbered style) | 42 | 53 | 60 | 82 | 119 |

Counts of papers: a section headed "Related Work" in the main text 18 of 24 (the others place related work in the introduction or an appendix, or name it differently); a heading "Limitations" in the main text 5 of 24 (many put limitations inside the discussion or conclusion, or in the appendix, which this regex does not see); a contributions list or paragraph in the introduction 17 of 23. All 24 end with the paper checklist.

## How the abstract and introduction read (from the 24 abstracts, and a close reading of the introductions of "Elo Uncovered", "Overcoming Common Flaws in the Evaluation of Selective Classification Systems", "A Sober Look at the Robustness of CLIPs to Spurious Features" and "Toward a Stable, Fair, and Comprehensive Evaluation of Object Hallucination...")
- The abstract is one paragraph. It usually runs: the practice and why it matters; the gap or doubt about it; what the paper does (the protocol, the number of datasets/models); the main finding, often with a number or a plain verdict ("individual Elo computations can exhibit significant volatility"; "changes metric rankings on 5 out of the 6 data sets"); what practitioners should do. Evaluation-critique papers state their finding as a claim in the abstract, not just a topic.
- The introduction runs about 0.7–0.9k words, one to one-and-a-half pages: widespread practice with citations; why it is hard or underexamined ("to date there has not been a comprehensive examination of..."); this paper's approach in one paragraph; an enumerated contributions list; frequently a Figure 1 on page 2 that shows the central phenomenon (in "Elo Uncovered", the effect of the win probability and the number of permutations on the ratings).
- Evaluation papers make the research question and axioms/requirements explicit, then test them on a benchmark of several datasets and several models/methods (e.g. 6 datasets × 13 scoring functions) and report where the claim fails as well as where it holds.

## Planning budget for a 9-page submission (derived by the venue role; not a venue rule)
The accepted sample, scaled by 9/10 for the shorter submission limit:
- **Main text:** target 8.7–9.0 pages of content; a full 9 is typical, and going over is not reviewed, so leave a few lines.
- **Abstract:** 150–220 words, one paragraph, with the main verdict and its scope stated in it.
- **Introduction:** 600–850 words (about one page), with citations to ≈10–15 works and an enumerated contributions list; consider one overview figure on page 1–2.
- **Floats in the main text:** about 5 figures and 2 tables (range 4–6 figures and 1–3 tables), i.e. 6–8 floats; the rest goes to the appendix. A per-case table over many datasets × models belongs in the appendix, and the main text holds its summary.
- **Prior work:** reference list ≈50–80 entries (median 60 of the numbered-style papers); related work as its own short section.
- **Appendix:** no limit; the sample's total lengths run from 22 to 63 pages, median ≈35, so an appendix of 10–25 pages for per-dataset results, protocol details and the checklist is normal. The main text must stand alone without it.
- **Limitations:** the checklist asks about them and the reviewer form has a "Limitations" field; the sample puts the discussion of limits in the main text in about a fifth of papers under a heading and otherwise in the discussion, so give them a named paragraph or subsection of the main text.
