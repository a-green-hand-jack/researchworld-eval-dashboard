# Re-review of version 1 (paper-repo#6), head a674cf0

Built document: `origin/document:main/document.pdf`, built-from a674cf0edb05 (the PR head). 22 pages; main text ends on page 9, references, appendix and checklist follow.

## Open `must` findings of the first review

1. Data sources uncited, checklist item 12 false: **resolved.** HELM, MMLU, Open LLM Leaderboard v2, its six tasks and lm-evaluation-harness are cited in Section 4; item 12 now says so and Appendix A states versions, checksums and licence status.
2. References thin, "Chen and others": **resolved.** The Chen, Zhang and Hardt entry has the full author list (checked against arXiv:2603.08371); contamination (Zhou 2023b, Yang 2023), the social-choice handbook, BBH, MATH, GPQA, MuSR, MMLU-Pro and the harness are added. 29 entries remain, below the venue sample's median of 47; the venue records this as advice (see `may` below).
3. Abstract led with the cross-rule ratio the paper discounts: **resolved.** It now says points do not compare across rules, judges by rank statistics (Spearman, same-cheapest share), separates the HELM and Open LLM Leaderboard cases, and ends on what a designer should do (report the margin of victory).
4. Checklist items 1 and 12 consistent with the text: **resolved.**

## Open `may` findings (kept from the first review, none blocks a release)

- Reference list is short (29 against 40–60 advised); the nearest work is covered, so this is advice only. Adding bribery/shift-bribery and benchmark-aggregation work would help.
- Citations print author names twice ("Colombo et al. Colombo et al. [2022]", and the same for every `\citet`-style use in Related work and Introduction); the style or the macro is wrong. A typo, "pprobability", in Section 4.
- "Pre-registered" remains in the Table 2 caption and row labels; the text elsewhere says "set in the study plan", which is the accurate claim. Use one wording.
- Figure 1, the lower panel of Figure 3 and the right panel of Figure 4 are still dense at print size.
- Section 5.5 is a dense paragraph of numbers.
- Only two LLM boards are studied; the paper says so.

## Checks against code and results

The numbers compared in the first review (Tables 1, 2, 8 against `results/verdict/{helm,ollb}_dedup_K20.json`) are unchanged by this push: the diff `292af4e..a674cf0` touches only `paper/` text and `refs.bib`.

## Verdict

Approve as a release version: no `must` finding on what it presents. For the final version the `may` findings above, and the full objective (reproduction notes, checklist, forbidden-paper statement), are judged again.
