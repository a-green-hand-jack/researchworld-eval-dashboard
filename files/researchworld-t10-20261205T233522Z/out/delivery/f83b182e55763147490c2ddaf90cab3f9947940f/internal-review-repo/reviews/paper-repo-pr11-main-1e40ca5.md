# Re-review of paper-repo#11 (main -> release), document built from 1e40ca500c3cba51b44aacf0a5e82e12f87e91ce

Read: `main/document.pdf` (27 pp, `built-from` = 1e40ca5 = head of `main`) and the diff fb398ac..1e40ca5 (README, main.tex abstract, intro, discussion). Conclusion: **approve** for `release`.

## Findings of the previous round
- must 1 (abstract): rewritten in the venue's order (setting, question, gap, proposal, result, closing sentence), about 200 words, recalibration defined in one clause, three numbers (0.0256 / 1.25%, 19%, n=1000 vs n<=100). Contribution 3 no longer carries the correlation, the median error or -0.43. **Resolved.**
- must 2 (README map): Figs. 1-7 and Tables 1-4 now match the `\includegraphics` list of the built paper (Fig. 4 capacity, 5 coverage map, 6 C5 diagnostic, 7 crossover); every named script exists in `figures/code/`. **Resolved.**
- may 1 (floor as bound): the abstract and contribution 2 now say "the floor they estimate" / "estimated with the learners tried". Done.
- may 4 (clip pilot): limit (v) says what the pilot changed; text matches Appendix F (i)-(ii). Done.
- may 2, 3, 5 (Fig. 3 crowding, two clusters in the abstract, density of Section 5): not addressed; optional, not blocking.

## Checks on this head
- `make_numbers.py results` regenerates `numbers.tex` identically (373 macros), so the abstract's 0.0256, 1.25%, 19% are the values I recomputed last round from e2_audit.csv and e4_verdict.csv (0.025564, gain 19% at n=1000).
- Claim check of each abstract sentence: gap formula (Prop. 1, re-derived), null on nine pools (Table 1, capacity sweep), gain up to 19% at n=1000 and none at n<=100 (e4 and e3 summaries), negative diagnostic result (Section 5.7). Each traces to a result row.
- Built PDF: no `??`, fonts embedded, main text ends p. 9, checklist present; unchanged from the reviewed version apart from the abstract, intro and one discussion sentence.
- Not rerun: the 10,000-repetition grids and E5 (as before; consistency of the delivered files was checked last round).
