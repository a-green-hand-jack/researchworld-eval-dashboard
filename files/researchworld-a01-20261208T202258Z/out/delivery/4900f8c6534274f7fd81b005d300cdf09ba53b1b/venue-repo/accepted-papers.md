# How accepted NeurIPS papers of this kind are written

## The sample, and what it can and cannot show
19 NeurIPS **main-conference** papers (11 from NeurIPS 2024, 8 from NeurIPS 2025), read from the camera-ready PDFs on `proceedings.neurips.cc`. They were chosen by title from the proceedings index for being close in genre to this study: evaluation methodology, ranking and rating of models, social-choice or strategic-agent analysis, measurement of model performance, with both theory-led and empirical-led papers. Full list with every count: `corpus/accepted_papers.csv`; scripts in `corpus/`.

Limits, stated plainly: it is a purposive sample of 19, not a random or exhaustive one; the PDFs are camera-ready (10 content pages allowed, one more than a submission); figure, table and theorem counts are found by matching caption and heading text before the References heading, so a figure with several panels counts once and a caption the extractor missed is not counted; reference counts come from the PDF's numbered list for 12 papers and from OpenAlex (a lower bound) for 6, and one is not established; the word counts include captions and table text. No paper in the sample was chosen for, or looked for, a topic of the withheld paper named in `deliverable.md`; none of the titles concerns targeted investment in leaderboard rank, and no search used the words of that topic.

## Counts (main text before References)
| | min | median | mean | max | n |
|---|---|---|---|---|---|
| Figures | 1 | 4 | 4.3 | 7 | 19 |
| Tables | 0 | 0 | 0.8 | 4 | 19 |
| Figures + tables | 1 | 5 | 5.1 | 8 | 19 |
| Main-text words (incl. captions) | 5216 | 6169 | 6113 | 6922 | 19 |
| Abstract words | 76 | 179 | 186 | 285 | 18 (one extraction, 429 words, ran into the introduction and is left out) |
| Introduction words | 616 | 908 | 982 | 1558 | 18 (one introduction is 240 words, a short-paper style, left out) |
| Citations inside the introduction | 1 | 11 | 12.6 | 39 | 19 |
| References (whole paper) | 27 | 47 | 51 | 110 | 18 |

Other facts from the sample:
- 9 of 19 print Figure 1 on page 1 or 2; the others place the first figure on page 3 to 9 after the setup or method.
- 13 of 19 carry numbered theorem-like statements (Theorem, Proposition, Lemma, Corollary) in the main text; median 5 among those. Their proofs are in appendices.
- 15 of 19 use the word "limitation" in the main text; 4 do not (the checklist, which sits outside the content pages, asks every paper for it).
- Wide tables are rare in the main text (median 0, only 5 of 19 have more than one): tables with many rows go to the appendix, and the main text keeps one summary table or figure.

## How the abstract and introduction are written (from reading six of the 19: Elo Uncovered, Prediction-Powered Ranking, An Analysis of Elo Rating Systems via Markov Chains, Stratified Prediction-Powered Inference, On Evaluating LLM Alignment by Evaluating LLMs as Judges, Evaluating LLMs in Open-Source Games; all 19 were measured, only these six were read)
- **Abstract**: one paragraph (the kit requires it), 75 to 290 words. It moves in order: the setting and the popular practice; the gap or the doubt about it; "we study / develop / propose" with the object named; the findings, usually in words and often without numbers; one sentence on what a practitioner should take from it. In the six read, results are stated in words ("not always satisfied", "often inconsistent with", "matches or surpasses"), not as numbers.
- **Introduction**: opens on the field-level fact that makes the question matter (the use of the practice, the cost of the alternative), explains the practice with one or two sentences of definition, then states the gap, then the contribution. Citations are dense in the first paragraphs (median 11 in the introduction). Most introductions state their contributions as a list or a closing paragraph of three to four items (17 of 19 contain a keyword such as "contribution", "we make the following", "our main"; keyword match, not hand-checked).
- **Claim discipline seen in the six read**: the papers that study an existing practice state the assumption (a model, an axiom, a data-generating process) next to the claim; the one that reports a measured weakness of Elo says its two axioms are "not always satisfied", not that the practice fails.

## What this means for the paper (venue's side; the outline and the paper are the other roles' to decide)
- A main text of about 5,500 to 6,000 words including captions fits 9 pages with 5 to 7 floats.
- 40 to 60 references is the sample norm (median 47, range 27 to 110). A related-work section of one to two columns of prose, with the placement against the nearest work stated, is normal.
- An abstract of 150 to 200 words in one paragraph, whose every number is a result of the paper.
- The introduction states the gap and the contributions with the citations it needs, and does not repeat the abstract.
