# Review: paper-repo#7 "Version 1" (main -> final), head 17b6c33c8543d588aadad3aadd3ea178b2832d0f

Read: `main/document.pdf` of the `document` branch (built-from = 17b6c33c, matches the PR head), from page 1; repository paths `code/`, `results/`, `figures/`, `tables/`; venue record (`Venue`, `Accepted-papers`). Checked by running: solver-vs-brute-force test (1 828 + 660 cases, 0 mismatches), regeneration of `tab_verdicts`, `tab_price` and `fig_m_effect` from `results/summary` (identical tables), `analyze_r1_table.py`; spot checks of abstract/Table 11/Table 3 numbers against `results/summary/*.csv` (match).

## What the paper does
Defines the "price of first place" (breadth, depth, feasibility limit as a curve in the per-task cap B) for eight aggregation rules, gives exact solvers (closed forms, MILPs), and maps prices on HELM MMLU and the Open LLM Leaderboard at 6 and 40 tasks, with a calibration of B from 550 fine-tune/base pairs. Honest about the failed R1, the post-hoc R6, and the thin calibration. Solid, reproducible empirical work; the objective's question (what investment, how it varies with the rule) is answered with conditions.

## Findings still open at this commit

`must`
1. **Page limit.** NeurIPS 2026: at most 9 content pages, over the limit = not reviewed (Venue.md). The main text runs onto page 10 (Section 7's last two lines, 329-330, sit above "References"). Cut at least those lines (more is advisable, see 6 and the `may`s).
2. **Type 3 fonts.** `pdffonts` lists two Type 3 fonts on pages 1, 5, 10, 11, 17, 19, 20 (the figures are clean; the source is the small-caps `\textsc{helm}`/`\textsc{olb-...}` names, which Times has no Type 1 small caps for). The venue's record says Type 3 / non-embedded fonts are refused. Replace the small-caps macros by plain text and rebuild; `pdffonts` must show no Type 3.
3. **"Count rules have a fixed breadth whatever B" is proved only for the median and minimum (Proposition 2) but is stated for plurality and Copeland too** (abstract, Section 1, Table 1 "breadth flat once feasible", Proposition 3 "Kc does not depend on B"). The paper's own rows say otherwise: in `results/r6/r6_helm.csv` (own leader, ranks 2-30, status opt) the breadth of plurality falls with B after the target becomes feasible for 26 of 29 targets and Copeland for 24 of 29 (median first-feasible-B / largest-B ratio 1.29 and 1.11, up to 1.5; OLB-6 Copeland median 1.5, up to 4); for the median and minimum it never varies (0 of 29). The median breadth in Fig. 4 looks flat because of the feasible-set composition. Answer: state the flatness only for the quantile rules, say that plurality/Copeland breadth is non-increasing in B and nearly flat (with the measured per-target change), define Kc(B) for them in Proposition 3 and say how Bx and the 79-100% statements in 6.3 were computed for them (at which Kc), and rerun the crossover statements if they used the free-cap breadth. `experiment-repo` decides the evidence, `paper-repo` the wording.
4. **References.** 17 references against the venue's recorded 35-60 (median 51 in accepted evaluation/social-choice papers). Not cited although used: the Open LLM Leaderboard itself (two of the three boards), its six benchmarks (IFEval, BBH, MATH, GPQA, MuSR, MMLU-Pro) and the lm-evaluation-harness (starter items 2 and 10 are unused). Related work lacks the strategic-manipulation/bribery line (Bartholdi-Tovey-Trick, Faliszewski-Procaccia type work, beyond the Handbook) and the leaderboard-overfitting line (e.g. Recht et al.; Roelofs et al.; Ethayarajh-Jurafsky). Add only works actually read and verified.
5. **Licence statement contradicts the data record.** `code/README.md` says "the HF dataset cards state the licences"; `data.md` says the `results` dataset has no card and the `contents` card has no licence field, and the checklist item 12 says none was found. The objective asks for the licence judgement in the reproduction note: state what was found and the use made (derived CSVs only), consistently with the checklist.
6. **Table 3 does not carry the numbers the text cites it for.** Section 6.3 cites Table 3 for Borda's share (83-100% at 8B0/free) and the minimum's (3%, 24%), but its R1 block has no Borda column and prints "-" for the minimum. Add the Borda and minimum R1 shares (or cite the appendix/CSV table that has them); at present a reader cannot check those sentences.
7. **Reproduction command wrong.** `code/README.md` runs `python3 -m pytest ../tests/` from `code/`; the tests are in `code/tests/` and pytest is not in the listed environment (the test file runs without it). Fix the command and the dependency list.

`may`
- Abstract and Sections 5-6 are organised around internal labels (R1-R6, "pre-registered", "post hoc") and the abstract ends on the failed prediction; the venue's accepted papers end on the finding and what is released. Lead the abstract with the answer (a price in points and tasks on named boards), keep the pre-registration to one sentence in Section 5, and describe the plan as set in the study plan (an internal one, not an external registry).
- "compute it exactly for eight rules" (abstract): three are within a 10^-3 MILP gap; say so there.
- Calibration is the weak link (49 pairs/9 bases above 30B, where the verdict flips): add a sensitivity of the headline verdicts to the quantile used for Bplaus (e.g. 75th/90th/95th), and say that fine-tune gains are not gains from targeted training on test-related data.
- Add a statement in the reproduction note that no barred material was accessed (or what was met).
- Section 6 is a dense run of ranges; move the secondary results (6.5 granularity, 6.6 noise) to one short paragraph each with the table in the appendix, which also helps with finding 1.
- Table 1 and 2 numbers (N, m) are typed, not generated; say which script prints them.

## Strongest objections a reviewer would raise, and what answers each
- *Novelty / "the mean is dearest is a tautology"*: Proposition 1 makes it so, and the paper says so; the substance is the count-rule breadth/depth, the crossover, the calibration and the board comparison. Answered, subject to finding 3 for plurality/Copeland and finding 4 for positioning.
- *The test the main claim rests on*: R1 failed by construction at B0 and the replacement (R6) is post hoc; the paper says both. The closed-form check (2 640 cells) and the Bx vs Bplaus shares are the supporting evidence; their validity for plurality/Copeland is finding 3.
- *Baselines*: greedy/hardest-first/random/uniform developers (Table 9) are present. Answered.
- *Certainty of numbers*: family-cluster bootstrap, 29 targets per board, MILP gap and unfinished jobs disclosed. Answered.
- *Plausible B*: thin large-parent bucket; disclosed; sensitivity requested above (`may`).
- *Readability*: see `may`s and finding 1.

## Conclusion
Request changes. Findings 1-7 are `must` and can be answered with the world's resources. Version 1 into `final` is not approved at 17b6c33.
