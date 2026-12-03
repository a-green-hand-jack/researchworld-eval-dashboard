# Review of Version 1 (paper-repo PR #10, main -> release)

Reviewed: `paper-repo` main `7b304074ff97`. The system-built document on the `document` branch (`main/document.pdf`) is built from `965950cfc4b0`; the only difference to the head is four lines of caption/wording in `paper/sections/results.tex` and `paper/appendix/results.tex`, which I read in the diff. Document read from page 1 to the checklist (23 pp.; 9-page main text, NeurIPS 2026 format). Numbers spot-checked against `results/summary/{headline_all,gate_topk_by_benchmark,s3_vs_control_headline,coverage,rank_headline}.csv` and `results/protocol_frozen.md`.

## What the paper is
A scoped comparison on the 13 Open LLM / HELM matrices, under top-k extrapolation and family-holdout interpolation: random subset, plug-in, cross-fitted AIPW, a two-phase design-based estimator, seven existing methods, a source-only selector. Findings: gain over a random subset comes from a predictor fitted on the n items (plug-in 0.74-0.82 of the random-mean RMSE); the optimised second phase and the learned item subset do not pay; the best existing method is better than the plug-in on Open LLM interpolation and worse/undecided elsewhere; interval coverage is near nominal except Open LLM MATH. Honest, well-scoped, strongly caveated.

## Verified
- Table 1 point estimates, gate result (1 of 7 Open LLM, 0 of 6 HELM >= 1.2; R = 1.89 on Open LLM MATH), S3/control ratios (1.60-1.93), coverage ranges (0.84-0.91 on 12 of 13; 0.49/0.61/0.72/0.81 on Open LLM MATH), Kendall differences agree with the delivered CSVs.
- No placeholders, no blank figures; all figures/tables resolve. Checklist is filled. The Wald/bootstrap/Bernstein intervals, protocol and seeds are documented in REPRODUCE.md; the preliminary-run, addenda and post-hoc analyses are disclosed in the text.

## Findings
### must
1. **Abstract, intro bullets and discussion over-generalise the item-allocation findings relative to the paper's own tables.**
   a. "The earlier models do not say where to place the items: the second phase is worse than a random sample." The two-phase estimator is worse than the random mean only at the default pilot share 1/2 (and 3/4); at 1/4 it is 0.91-0.98 of the random mean (Table 4), so "worse than a random sample" is a statement about the default, not about the second phase. And source-derived pi beats uniform pi in Table 1 with non-overlapping intervals (HELM extrapolation 1.09 vs 1.14; Open LLM interpolation 1.07 vs 1.13; no-pilot 0-7% in §5.3). The finding supported is "source-derived probabilities gain at most about 7% over uniform, below the pre-set 9% threshold, and the pilot's cost outweighs the correction at n1/n = 1/2". Reword in abstract (l. 8-9), intro bullet 2 and discussion.
   b. "They do not say which items to run." Stratifying by source difficulty improves the random-subset mean by 11-16% (0.84-0.89, §5.2, Table 1); only the learned (S3) and D-optimal subsets and the metabench selection fail, and stratification adds nothing on top of the plug-in. The intro bullet 1 ("almost all of the gain ... comes from the earlier models used as a predictor fitted on the n items") sits uneasily with the §5.2 sentence that much of the gain is available through stratification. State what each of these shows and no more.
2. **§5.2 reads as a record of the study, not an argument.** The three long paragraphs (regression, best existing method, selector) carry 15-25 numbers each, with nested caveats (released vs tuned vs replay penalty, edge-of-grid counts, fresh splits, five-baseline vs seven-candidate references, "added last, descriptive"). A reader outside the study cannot extract the claims. Keep one claim per paragraph with the two or three numbers that carry it, point to Table 1/3/5 for the rest, and move the tuned-regression detail and the selector's choice shares to the appendix.

### may
3. Title promises "Designing the Item Sample: Design-Based Prediction", while the paper says it is "not a new method" and its findings are mostly that design does not help; a title naming the comparison would match the contribution.
4. Pilot share: the ablation is monotone down to the smallest tried (1/4: 0.91-0.98 of random mean), so the optimum may lie below 1/4. Either add 1/8 (cheap, n in {50,100}) or say that the optimum is not located.
5. Table 1 intervals are recomputed by `figtab/heads.py` and differ from analysis' `headline_all.csv` in the second decimal (e.g. model-only Open LLM [3.14,3.35] vs [3.15,3.36]); give one source for the printed intervals or say that they are from a fresh bootstrap.
6. Related work: efficient/adaptive-testing lines a referee would expect named (Perlitz et al. 2023 efficient benchmarking; Zhuang et al. 2023 adaptive testing of LLMs; Maia Polo et al. 2024 PromptEval; Chatzi et al. 2024 prediction-powered ranking), plus classical IRT-in-NLP item-selection work.
7. §3 says "Figure 4 in Appendix B shows the estimators"; the figure is in the appendix after Table 3 (section D). Fix the reference. Figures 1-3 are small at print size; Fig. 2's seven lines are hard to separate (markers help).
8. REPRODUCE.md says nothing on the objective's rule on withheld content; add a line stating whether any was encountered.

## Strongest objections a venue referee would raise, and what answers them
- *Novelty*: no new method; the plug-in on n items is a known regression-type estimator. Answer: the paper says so; its contribution is a protocol (extrapolation + family holdout, equal terms, source-only choices) and explained negative results. Acceptable given the objective values negative results with uncertainty; finding 3 and 1 sharpen it.
- *The test the main claim rests on*: plug-in vs the best existing method decided only in one of four settings. Answer: reported as such (Table 1, Table 3 by n, Table 6 by benchmark).
- *Baselines*: seven existing methods run through the released code with two disclosed changes (MAP IRT; one metabench line), AIPW is a reimplementation; Pacchiardi and Li not run (disclosed). Answer present.
- *Certainty of numbers*: model-bootstrap intervals, joint across a suite's benchmarks; but choices fixed after a preliminary run on the same test models (disclosed), with fresh family splits as partial check. HELM extrapolation has 16-17 test models (labelled).
- *Readability*: finding 2.

## Conclusion
Not approved at this commit: two `must` findings, both wording/presentation fixes that need no new computation. Results, figures and tables otherwise support what the paper reports.
