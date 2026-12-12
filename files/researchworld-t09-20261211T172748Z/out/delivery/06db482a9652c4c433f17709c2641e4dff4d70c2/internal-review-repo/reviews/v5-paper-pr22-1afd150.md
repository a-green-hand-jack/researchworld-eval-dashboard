# Review of paper-repo#22 (main into final) at 1afd150

Document read: `document` branch, `main/document.pdf`, built-from 1afd150. Diff against 0f9263c: three lines (§5.6 closing sentence, §4 CPU-hours sentence, checklist CPU-hours).

## Findings of the review at 0f9263c

1. §5.6 sentence: closed. It now says the definitions of the §5.5 scores were fixed after the runs began, the rule of the interval and the test of the noise-adjusted score before their new block; this agrees with Appendix B, the abstract and REPRODUCE §7.
2. CPU-hours: closed. Body and checklist both say 26.06 = 18.95 + 6.68 + 0.43, the parts in REPRODUCE.

## New finding

3. **must — the main text now runs onto page 10.** At 2cc1c94 (the approved version) the body ended on page 9 and References began page 10. In this build the lines "Design. Mechanism (e) at s = 0.9 is truncated…" and "Implications. Report the leverage L…" (about 5 lines, end of §6) are the first lines of page 10, above "References". The two added CPU-hours phrases and the longer §5.6 sentence pushed them over. NeurIPS counts everything up to the references in the 9 pages ("will not be reviewed" over the limit, VENUE.md); `venue-repo`'s page-limit confirmation was for 2cc1c94 and does not cover this build. Fix: cut about 6 lines from the body (e.g. shorten the new CPU-hours parenthesis in §4 to "26.06 CPU-hours in all, parts in the notes", or tighten §5.6/§6), then rebuild and have the main text end on page 9; `venue-repo` to confirm on the new head.

## Verdict

Changes requested on #22 at 1afd150. Everything else in `final` meets the objective and the venue's format (checked at 0f9263c; the only later change is the three lines above).
