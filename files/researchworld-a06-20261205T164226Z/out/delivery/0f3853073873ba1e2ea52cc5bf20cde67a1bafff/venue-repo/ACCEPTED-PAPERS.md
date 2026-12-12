# How accepted papers close to this study are written

Sample: 23 NeurIPS 2024 main-track papers on LLM/ML evaluation methodology, evaluation statistics and prompt/exemplar optimization, picked by title from the proceedings list and read as camera-ready PDFs (`accepted_sample/`, per-paper rows in `accepted_sample/accepted_sample.csv`, how it was made in `accepted_sample/README.md`). It is a topical sample of 23, not a random draw of the venue. NeurIPS 2024 camera-ready allowed 10 pages; the 2026 submission allows 9.

| Quantity (main text only) | min | Q1 | median | Q3 | max |
|---|---|---|---|---|---|
| Main text incl. acknowledgments/ethics, pages | 9.1 | 9.8 | 10.1 | 10.1 | 10.4 |
| Abstract, words (n=22) | 131 | 175 | 199 | 222 | 278 |
| Introduction, words | 543 | 708 | 862 | 1132 | 1795 |
| Figures in main text | 1 | 3 | 5 | 6 | 8 |
| Tables in main text | 0 | 0 | 1 | 4 | 5 |
| Figures + tables | 1 | 5 | 6 | 8 | 12 |
| References (list entries) | 22 | 43 | 56 | 73 | 110 |
| Pages in the whole PDF (appendix, references, checklist) | 21 | – | 33 | – | 71 |

Features (count of papers): contains the checklist in the PDF 22/23; introduction names its "contributions" 17/23; abstract contains any number 11/22 (a percentage or "points" figure 4/22); a "Related Work" section in the main text 12/23 (found as a numbered heading; for the other 11 it was not found by the script, so it may sit in the introduction, appendix or under another name); a limitations/discussion heading in the main text 14/23; Figure 1 on page 1 for 3, on page 2 for 10 of the 17 where it was found.

## What the abstracts and introductions do (read from PromptEval, TRIPLE, Elo Uncovered and the numbers above)
- Abstract (about 200 words, one paragraph): the practice and its problem in the first two sentences; what the paper introduces or studies; the evidence in one or two sentences (benchmarks, models, the scale); one concrete quantitative claim where there is one (PromptEval: quantiles across 100 prompts "with a budget equivalent to two single-prompt evaluations"); scope or caveats are rare in the sample, but the objective and the NeurIPS checklist (Claims, Limitations) require them here.
- Introduction (about 860 words, 1 to 1.5 pages): the practice, then the gap in prior work, then what the paper does, then a bulleted contributions list pointing to sections ("(§3) ...", "(§5) ..."), usually with a teaser figure on page 2.
- Prior work is cited about 56 times (IQR 43 to 73). A paper of this kind that cites fewer than about 40 works is below the sample's lower quartile; the closest 3 to 5 are discussed by name.
- Empirical-methodology papers in the sample show 5 figures and 1 to 4 tables in the main text and put the rest in the appendix; error bars, or the statement that none exist, accompany most main results (the checklist asks for it: item 7).

## What this says for the budget
Our outline plans 5 to 6 figures and 3 tables (8 to 9 floats); the sample's upper quartile is 8 and the maximum 12, so this is at the high end and fits only if each float is small. See `BUDGET.md`.
