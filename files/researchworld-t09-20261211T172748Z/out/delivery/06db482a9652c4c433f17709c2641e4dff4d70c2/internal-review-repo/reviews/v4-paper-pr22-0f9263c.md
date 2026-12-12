# Review of paper-repo#22 (main into final) at 0f9263c

Document read: `document` branch, `main/document.pdf`, built-from 0f9263c. Diff against the approved 2cc1c94: one sentence in §5.6 (`results.tex`). Nothing else changed, so the findings of the v1 review (all closed at 2cc1c94) stand. Checked for `final`: the whole objective (deliverable.md), the reproduction notes, anonymity, the checklist against the archive.

## Verified for final

- Deliverables: PDF and LaTeX sources (`paper/`, NeurIPS 2026 template, "Anonymous Author(s)"), checklist filled, body ends on page 9, references and appendix after; all required sections present.
- Code and reproduction notes (`REPRODUCE.md`): pinned versions, data sources with hashes and the access dates, seeds, commands with run times, a script-to-table map and a figure/table generator list; the access record (§8) states the published study was not searched for or read.
- No URLs, repository names or identifying text in the paper sources; the checklist points to the "anonymised supplementary archive".
- Negative results (diagnostic not supported, HC0 coverage 74%, P6 covers only by width, P7 inconclusive) are reported as they fell.

## Findings

1. **must — the new §5.6 closing sentence is wrong for the P7 test.** It now ends "three attempts, not a search; only the rule of the interval was fixed before its runs". Appendix B ("Two tests set after the main results") says both the interval and the S_adj test had their pass rules fixed before the confirmatory block; the abstract says "its two tests were set before a new block of runs"; `REPRODUCE.md` §7 records the S_adj coefficients as frozen (`p7_frozen_coefficients_recorded.csv`, committed before the block was run). The sentence therefore contradicts the paper's own appendix and abstract. What was not fixed beforehand is the scores of §5.5 (S, the curvature score: defined after the runs began, as the Hypotheses paragraph says, and S_adj after the failure). Suggested wording: "…three attempts, not a search; the scores of Section 5.5 were defined after the runs began, the rule of the interval and the test of the noise-adjusted score before their new block."
2. **must — CPU-hours disagree inside the paper and with the notes.** §4 (design.tex) says "25.65 CPU-hours in all"; the checklist says "18.95 CPU-hours in all (380 runs)"; `REPRODUCE.md` and `results/cpu_hours.csv` give 18.95 for the 380 runs, 6.68 for the SNIPE replay (sum 25.63, not 25.65) and 0.43 for the ER replicates (neither in `cpu_hours.csv`). Give one figure with its parts (for example "18.95 CPU-hours for the 380 main runs, plus 6.68 for the SNIPE replay and 0.43 for the ER replicates") in the body and the checklist, or state the total as the sum of the delivered parts; 25.65 appears in no delivered table.

## Non-blocking (unchanged from v1 review)

- Abstract about 250 words and dense; Figure 1 panels small at print size.

## Verdict

Changes requested on #22 at 0f9263c. Both findings are one-sentence fixes; the rest of `final` meets the objective and the venue's format. A push after review withdraws no verdict of mine, but approval is of the exact commit, so re-offer the changed head.
