# Review of version 1 (paper-repo#7, main ac507aebf3de into release)

Read: `document` branch `main/document.pdf` (built-from ac507aebf3de = PR head), 21 pages, main text 9 pages, NeurIPS 2026 style, anonymous, checklist present. Checked against `results/derived/claims_all.parquet`, `results/README.md`, `code/controls_table.py`, `code/REPRODUCE.md`.

## What it contributes
Budget k* (votes removed/flipped/inserted that reverse a pair claim after a Bradley-Terry refit; verified upper bound) on Arena-55k, MT-Bench (human, GPT-4), 69 NBA seasons; random-change and bootstrap yardsticks; k* ~ kappa z sqrt(Neff) with design means of kappa within 1.5-1.8; three pre-stated hypotheses scored with an honest scorecard (H2 design-level "not identified"); controls. Objective met: two or more real designs, scale of change defined, comparison across datasets defined, conditions and limits stated, uncertainty reported, code and per-claim tables delivered, checklist answered, withheld-paper rule respected as far as visible.

## Verified against code and results
Recomputed from claims_all.parquet (tested = vote unit, z>=2): claim counts 1638/14/15/933, no censored, none trivial; median k* removal/flip 188/107 (Arena), 384.5/166.5 (MT human), 245/99 (GPT-4), 19/12 (NBA); flip/removal ratio medians 0.565/0.473/0.449/0.625; median k*/N 0.33% (Arena), 2.3% (NBA); medians of kappa_m and tau; median k*/k_lin per design. All agree with the text. Cited arXiv entries I spot-checked (2603.03336, 2510.13570) exist.

## Strongest objections a NeurIPS reviewer would raise, and what answers them
1. Novelty/significance: the headline k* ~ kappa z sqrt(Neff) is close to algebra and the cross-design question is not identified (one dataset per crowd/expert/judge design). Answered by the paper itself (identity stated as algebra, H2 verdict "not identified", planted-effect power check, limitation section). Acceptable for a negative/descriptive result; the abstract should lead with what is learned rather than with notation (finding M1).
2. Is the budget a bound? Heuristic upper bound; tightness only checked on 6-player MT-Bench. Disclosed in Sections 3.1, 5, 6.
3. Baselines: random change and bootstrap are the right yardsticks; no comparison with an influence-function-only first-order budget other than H3, which is the point.
4. Certainty of numbers: intervals mix dataset-level and claim-level resampling; the label-source effect is the one headline effect and its interval is claim-level over 15 dependent claims (finding M2).
5. Readability: dense, notation-heavy abstract and introduction (finding M1).

## Findings
- M1 (must, report): the abstract and the introduction's third paragraph cannot be followed on first reading by a reader outside the study. Abstract sentences 7-9 use kappa, N_eff, "raw scale by fourfold", "within 1.5 for 98%", "0.3 N_eff" undefined at the point of use, and "GPT-4 instead of human labels raise kappa by 31% to 42%" does not say what kappa is in plain terms. Answer: rewrite the abstract and intro summary in plain language (what the budget is, what it is not, the three results in words with at most one symbol), moving notation to Section 3; keep every number consistent with Section 5.
- M2 (must, analysis + report): the label-source effect (+31% / +42% in kappa; abstract, intro, contribution 3, discussion) has a 95% interval from a bootstrap over 15 (14) claims (`code/controls_table.py`, "percentile bootstrap over claims and draws"). The claims are pairs among the same 6 models on the same 80 questions and share votes, so they are not independent, and Appendix B shows that question-level correlation matters on MT-Bench (z falls 29-41%). Answer: resample questions (clusters) in the interval for the label contrasts (and report it in the same place), or else state in the abstract/intro/Section 5.4 that the interval is claim-level and not an interval for the effect on MT-Bench; the 31-42% headline must carry whichever is correct.
- m3 (may): Section 5 introduces MT-Bench claims as significant at z>=2 on the vote unit; one sentence in "Claims and protocol" should say the cluster-unit z is 29-41% lower (Appendix B) so the reader does not meet it only in the appendix.
- m4 (may): Section 5 is very dense in numbers; several caveats repeat (n=1 per design is stated in the abstract, 5.2, Table 1 footnote, Section 6, Section 6 again). State once in the main text and refer back.
- m5 (may): small inconsistencies: MT-Bench human median removal 385 in text vs 384 in Table 4 (data: 384.5); Figure 3d axis label "k*/(z sqrt .)" is garbled; Appendix D and F headings carry only a float (add one line of text); Tables 2 and 3 captions are placed differently; the PR description says 38 bibliography entries, the paper has 45.
- m6 (may): `code/REPRODUCE.md` maps tables/figures with the contract's old numbering (Table 1/2/3 differ from the paper's Table 1 scorecard, Tables 2-4 in the appendix); give the paper's numbering so the reader can find the script for each table and figure.

## Conclusion
Request changes: two `must` findings (M1 writing of abstract/introduction, M2 interval of the one controlled design effect). Everything else on the evidence is supported and reproduced.
