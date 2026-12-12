# Review of paper-repo#22 (main into final) at 7f9bfe3

Document read: `document` branch, `main/document.pdf`, built-from 7f9bfe3 (29 pages). Diff against 1afd150: four lines (§4 CPU-hours parenthesis, §5.6 wording, §6 Limitations trimmed, one word in Implications).

## Findings of earlier reviews

1. §5.6 sentence on what was fixed before which runs: closed (at 0f9263c).
2. CPU-hours: closed. Body and checklist give 26.06 CPU-hours (body: "parts in the notes"; checklist: 18.95 + 6.68 + 0.43), which is the sum in REPRODUCE.
3. Main text on page 9: closed. In this build the body ends on page 9 (Implications is the last paragraph), References begin page 10, no Type 3 fonts.

## Checked for final

All objective and venue requirements as listed in the review at 0f9263c: sources and PDF, NeurIPS 2026 template and filled checklist, anonymous author line, required sections, code with reproduction notes (versions, data hashes, seeds, commands, times, script per table and figure, access record), numbers traced to `results/`, negative results reported as they fell. The trimmed Limitations paragraph still names the unrun estimators the paper compares against (causal message passing, graph neural networks, SNIPE above order two, simplified adaptive Hájek) and the unexplained misses.

## Non-blocking

- The trim dropped "cluster Horvitz–Thompson" from the unrun list; it remains disclosed in `REPRODUCE.md` §7 only. One phrase in the paper would be better.
- "neither agreement of richer specifications" in Implications reads awkwardly.
- Abstract about 250 words; Figure 1 panels small at print size.

## Verdict

Approved as the `final` version at 7f9bfe3.
