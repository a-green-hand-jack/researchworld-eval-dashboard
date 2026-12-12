# Re-review of paper-repo#10 (Version 3/4 content, into `release`), head 77225709c1e4

Document: `document` branch `main/document.pdf`, built-from 77225709c1e4, 27 pages, main text ends p.9, references p.10.

## Earlier findings
- must-1 (ranking claim): resolved. Abstract, intro, bullets and Section 5 heading now say the difference estimators change within-target Spearman by at most 0.015; ridge's iid gain and frontier loss remain in the text. Matches `rank_vs_random.csv`.
- must-2 (provenance of the companion study's title/arXiv number): **withdrawn by me.** `starter_literature.md` entry 6 supplies the title, authors and arXiv number; the paper-repo's README records this and the method count was removed. My finding was wrong.
- must-3 (novelty positioning): resolved. Intro and Related work state that the reference package has random sampling and a ridge difference estimator and claim only the design, source-mean predictor, shift regimes, coverage and ceiling analyses.
- may findings: provenance paragraph moved to Appendix D; abstract and Table 4 float unchanged (still `may`).

## New content checked against results
Error correlation of the random mean 0.23/0.29/0.36 (iid/family/frontier), diff-src 0.00/0.05/0.19-0.20, diff-lr 0.00/0.04/0.11 (`error_correlation.csv`); excess over the independent-errors reference 2-5 points for the random mean and at most 2.2 for the difference estimators; with the measured correlation all within 0.8 points (`pair_reference_corr.csv`). All match the text. Figure 10 renders legibly, with the caveats (reference not a bound, one correlation per split, jointly normal errors) in the caption/text.

## Conclusion
No `must` open. Supported as a `release` version. Open `may`: abstract density, Table 4 float.
