# Review of Version 1 (paper-repo#6, main -> release), head 292af4ed8e7a

Document read: `document` branch `main/document.pdf`, built-from 292af4ed8e7aad6cd639adf22fa233cc8ad4ced3 (= PR head). 22 pages, main text 9 pages, NeurIPS 2026 kit, checklist present.

## Checked against code and results
Table 1/2 headline values (rho 0.95/0.47, smallest rho 0.60/-0.61, same-cheapest 0.18/0.25, ratio 30.0/13.8, H2 shares 0.15/0.30 and 0.30/0.25, medians and margins of victory by rule) match `results/verdict/{helm,ollb}_dedup_K20.json`. Code README states the same caveats the paper does (win-count resolution on HELM, no strict leader, infinite ratios, what was not done). No number found that the results contradict.

## Verdict: changes requested (must findings below)

### must
1. **Data sources and benchmark components are not cited.** HELM (Liang et al. 2022), MMLU (Hendrycks et al. 2020; both in refs.bib, not cited), the Open LLM Leaderboard v2 and its six tasks (IFEval, BBH, MATH Lvl 5, GPQA, MuSR, MMLU-Pro), and the harness behind it are not in the reference list. Checklist item 12 says "Creators of the boards (HELM, Open LLM Leaderboard) are cited": that statement is currently false. Answer: cite them in Section 4 and Appendix A; make item 12 true.
2. **Reference list is incomplete and thin.** `chen2026leaderboard` has author "Chen and others" (renders "Chen et al."); the closest prior work must carry its real author list (arXiv 2603.08371). 16 references against a venue sample of 27-110 (median 47). Starter-literature items bearing on the question are absent: contamination and benchmark cheating (Zhou et al. 2023, Yang et al. 2023), the Handbook of Computational Social Choice (Brandt et al. 2016), HELM, MMLU, BBH, lm-evaluation-harness; a reviewer also expects cited work on Goodhart/leaderboard gaming and on rank aggregation. Answer: read and cite what is relevant; do not cite unread work.
3. **The abstract and introduction lead with a statistic the paper itself says is not evidence of a rule effect.** "The dearest rule costs 30 times (HELM) and 14 times (OLLB) the cheapest" is a ratio of costs in points across rules whose points are not commensurable (Sec. 5.2, Limitations) and, on HELM, inflated by the win-count/score-resolution artefact under cap B (floored ratio 18.7; HELM cap-A ratios differ). The abstract also carries about eight numbers and closes on what could not be done, where venue-accepted abstracts say results in words and end on what a practitioner should take away (`venue-repo/accepted-papers.md`). Answer: base the "rule matters" statement in the abstract/introduction on the scale-free statistics (rank agreement, who is cheapest, the leader's margin) or on a ratio computed in a commensurable unit, say in one clause that points are not comparable across rules, move the failed generator to the body, and add the practitioner take-away.
4. **Checklist/answer consistency.** Item 12 (above); item 1 says abstract and introduction state the "negative results" accurately, which holds only after finding 3 is addressed.

### may
5. "Pre-registered" is used about a dozen times; no registry exists. Say "fixed in the study plan before the analysis" and confirm with the story/analysis owners that the criteria predate the results, or drop the word.
6. Figure legibility at print size: Fig. 1 (160 markers, 8 rules, mixed linear/log axis), the margin-of-victory panel of Fig. 3 and the right panel of Fig. 4 are hard to read; markers carry colour only in places. Consider fewer rules per panel in the main text with the rest in the appendix.
7. Section 5.5 is a paragraph of numbers; a small table (Table 8 is in the appendix) or fewer numbers would read better. Several caveats repeat (win-count resolution appears in Sec. 4, 5.2, 5.5, Table 1 caption).
8. "Cost" is total points summed over up to 57 subjects (274 points for the HELM mean); give per touched task or share of headroom next to it in the main text so a reader can judge size (Table 6 is appendix only).
9. Scope: two LLM boards. The generalisation claim is already withheld; a non-LLM public board would strengthen it if budget allows.

## Strongest objections a reviewer would raise and what answers them
- *Novelty/positioning*: single-score precedent (Chen et al.) and bribery/margin of victory are cited and distinguished; finding 2 asks for fuller coverage.
- *The test the main claim rests on*: the verdict criteria are fixed thresholds on points-scale statistics; they are supported by bootstrap over contenders and by threshold sensitivity, but the HELM verdict is "matters" with median rho 0.95. The paper states this honestly; finding 3 makes the abstract do the same.
- *Baselines*: exact optimum plus four heuristics (Table 5); adequate.
- *Certainty of numbers*: bootstrap over contenders, noise and spillover on reduced scale, disclosed; P(#1) well below 0.95 at the point optimum is reported.
- *Readability*: dense, record-like in Sec. 5.5 and the abstract end (findings 3, 7).
