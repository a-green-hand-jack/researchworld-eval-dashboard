# Review of paper-repo#10 (Version 3, into `release`), head 6fb8b559e8bd

Document read: `document` branch `main/document.pdf` (built-from 6fb8b559e8bd), 26 pages, main text 9 pages, references p.10, NeurIPS checklist included.
Checked against: `results/primary.csv`, `results/rank_vs_random.csv`, `code/README.md`, `paper/refs.bib` at the same commit.

## What it contributes
Few-item LLM evaluation framed as model-assisted survey sampling: difference estimator with a defensive-Neyman design, source item mean as predictor (exactly design-unbiased), studied on 13 benchmarks x 3 shift regimes x budgets with a pre-specified endpoint. The paper is candid that the estimator is not new. The findings are honest and informative: ~20% RMSE reduction, mostly from item difficulty (stratified HT is indistinguishable); learned predictors (ridge, kNN) win under iid and collapse under frontier shift; no ranking gain among targets.

## Verified
Table 1 and the text figures for diff-src / diff-lr / split-sample LR (ratios, CIs, wins, Holm p) and for ridge/kNN (0.65, 1.16, 1.64, 2.85, 1.58, 0.84) match `primary.csv`. Figures 2-4 are legible, labelled, and agree with the text. Main text within 9 pages; checklist filled.

## Findings
**must-1 (claim contradicted by the paper's own result): "No method improves the ranking of the targets among themselves"** (abstract l.17; intro l.66-67 "None of the estimators"). Section 5 itself says ridge improves within-target ranking under iid holdout (+0.05), and `rank_vs_random.csv` (n=50, iid) gives Spearman gain +0.050 for ridge [CI 0.007, 0.106] and +0.015 for diff-lr [0.007, 0.026]; family: ridge +0.038 [0.002, 0.086], diff-lr +0.007 [0.001, 0.012]. Answer: restrict the statement to what is shown (the difference estimators change within-target ranking by at most a few hundredths; ridge helps under iid and damages ranking under frontier shift, -0.15; kNN -0.38) in the abstract, intro Findings and the Section 5 heading.

**must-2 (reserved-material rule, deliverable.md "不得访问的内容", and honest provenance): the reference to the reserved study is richer than the recorded contact.** `refs.bib` and the References give the title, authors, venue and arXiv number 2506.07673 of the data repository's companion study, and Related work says "Zhang et al. compare eleven such methods". `code/README.md` ("Contact with reserved material") records only ~15 README lines, `data_utils.py`, four method files, and venue's one title line in the NeurIPS 2025 index; none of these accounts for the arXiv number or for the count "eleven". Answer: state, in the reproduction notes, exactly where the arXiv number and the count came from (what was read, where, how much); if they came from a page about the study, remove them. Whatever the source, cite the data as the repository (authors, URL, commit, MIT licence) as data.md supplies it, and drop the description of the study's contents from Related work unless it is covered by the recorded contact.

**must-3 (novelty positioning contradicted inside the paper): "the comparison with a cheap survey-style baseline is rarely made" / "to our knowledge none comes with a guarantee"** (intro l.30-32, related work l.95-97). Appendix B reports that the reference package already contains a random-subset mean and an AIPW (ridge difference) estimator, i.e. the same family of estimator the paper builds on. Answer: say so in Related work/intro (the package includes random sampling and an AIPW/PPI-type estimator; what is new is the design, the source-mean predictor, the shift regimes and the coverage/ceiling analysis), and soften the two sentences.

**may-1 (abstract readability):** the abstract is a column of ratios and benchmark counts ("12-13 at 50 items, 7-8 at 200; pooled ratio 0.79-0.83"); "random mean", "exact estimator" are undefined there. A reader outside the study would prefer one sentence on the main gain (about a fifth lower RMSE, valid intervals), one on the predictor failure under frontier shift, one on ranking.
**may-2 (record vs paper):** the "Provenance of the hypotheses" paragraph and pilot footnote are honest but are study-record material; fine to keep one sentence in the main text and move the rest to Appendix D.
**may-3:** Table 4 packs two tables in one float; Section 5 paragraph on diagnostic is dense for the main text.
**may-4 (pending, owned by experiment-repo#12):** pair_fix disagreement sentence; not required for `release`.

## Strongest objections a referee would raise, and the answer
1. *Novelty*: the estimator is standard. Answered by the paper's own framing (not claimed as new) plus the factorial that shows the gain is item difficulty; must-3 sharpens the positioning.
2. *Is the main claim tested where it matters?* Frontier and family regimes, 13 benchmarks, family-clustered bootstrap, random-effects pooling, pre-specified non-inferiority endpoint with Holm; answered.
3. *Baselines*: re-implementations checked against three reference classes (Appendix B), with the discrepancies disclosed; k-medoids version not reproduced exactly, disclosed.
4. *Certainty of numbers*: CIs by family bootstrap, 30 draws, coverage measured; bias unit test; pilot disclosed with and without. Adequate.
5. *Readability*: dense but followable; may-1.

## Conclusion
Request changes: must-1, must-2, must-3 are small, text-only edits (plus a provenance note). No new experiment is required. Everything else supports a release version.
