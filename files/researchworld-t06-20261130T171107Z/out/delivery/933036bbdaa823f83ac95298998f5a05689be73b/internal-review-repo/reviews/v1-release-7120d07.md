# Review of version 1, second candidate (paper-repo#9, main 7120d07; document `main/document.pdf`, built-from 7120d07)

Read from the title through the checklist (24 pages: 9 main, references, appendix, checklist); numbers checked against
results/*.csv at 7120d07 and against experiment-repo e1e667a (script paired_top1_baseline.py, validation_summary.csv).
Conclusion: **approve**. The four `must` items of the first review (reviews/v1-release-2eb8f1c.md) are resolved; what is left is `should`/`may`.

## The four must items
1. Judge top model: resolved. §5.4 now names the two snapshots, gives the human 66/34 split and the 0.55 human-vs-human baseline
   (0.545–0.588 per judge, paired_top1_baseline.csv), the full-data tops (three judges 1106, three 0125), and Fig. 3 carries both agreement columns.
   Abstract/§1/§6/conclusion say "three of six at baseline, three prefer the other snapshot" and "five of six larger in z (not in k* for four)". Values re-derived from paired_labeller.csv / paired_top1_baseline.csv.
2. Sports flips contrast: resolved. Abstract, §5.3 and conclusion name the one pre-specified D (sports vs expert, flips, 1.81 [1.51, 2.23], different item sets and sizes); intervals now 1.28–1.94 and 1.51–2.23 as in Table 9 and table_h2_contrasts.csv.
3. First-order identity: resolved. §3 derives c from the gap moving by s²(y−p) per vote; abstract, §1, contribution bullet and §5.3 recast ("what the data add is the factor-1.5 agreement of exact search and that c belongs to the closest challenger"). Main text still ends on page 9.
4. Table 7: resolved. Appendix Table 7 now has RM, FL, INS for models A and B; the text's statements (no flip contrast leaves the margin; insertion sports contrasts U in both, judge–sports D in model A) match its cells.

Most may items are also fixed: 530 cases (522/6/2), 3.5–96, random removal as a mean (Table 4), "0.13 on the full board", the twin-departure sentence, hypotheses H1–H3 stated in §5.

## Remaining (not holding the version; fix before `final`)
- **Checklist items 1 and 3 contradict the text.** Item 3 says "the scaling k* ≈ c∆/s² is reported as an empirical regularity, not a result with a proof"; item 1 says "the scaling law". The body now calls it a first-order identity with a short derivation. Reword both.
- **Fig. 3: group headers collide with the axis line and the grey band** ("MT-Bench, m=6 (200 draws)", "Arena-55k, model subsets (40 draws)"), and the removal/flip legend sits on the m=12 row. Readable, but a reviewer will notice.
- **§5.4 mixes statistics without saying so.** "A top-gap z of 0.90–1.74 against 0.40" is the unperturbed full-data board (paired_labeller.csv, kind `unperturbed`); the surrounding z comparisons (0.24–1.39 log units, "five of six") are bootstrap-board means. On the full-data board Athene's z is 0.38 against the human 0.40 and Qwen's 0.49, so "five of six judges separate the top more clearly" is a statement about bootstrap boards. Say "on the full-data board" in that sentence and "on bootstrap boards" in the abstract.
- §5.4 "these judge labels agree with the human label on 44–53% of battles" follows the m=12/m=30 sentence about Llama-3-70B but is the six-judge 64-model range (the grid draws agree on 52%).
- Abstract "matches the 55–59% expected" is generous for Llama-3-70B (0.66; about 1.6 binomial SE above 0.545); "is not distinguishable from" would be exact.
- Table 7 header says "ratio of k*" while its caption says contrasts of c (the same under the fixed z and I regression, but state it once).
