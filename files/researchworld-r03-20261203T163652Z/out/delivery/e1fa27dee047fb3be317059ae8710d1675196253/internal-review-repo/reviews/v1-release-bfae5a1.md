# Review of experiment-repo#4 at bfae5a1 (v1 release candidate, revision)

Read from `document` branch `main/document.pdf` (built-from bfae5a1), 23 pages, 9 main.

Earlier musts (9835be3):
1. Abstract "about 20-28%": now "21-26% ... mean over eight matrices", matches Table 2 (21/26 means). Resolved.
2. Fig. 3: panel (c) now shows random/family and, for Open LLM LB, temporal/family ratios; MTEB-dense marked "no run"; labels/legend no longer clip. Temporal numbers in text (0.71 random, 0.67 emp. greedy at k=3) match results/tables/conditions.csv. Resolved.
3. Fig. 1: ticks are integers, titles unclipped. Resolved.

Strongest reviewer objections and answers in the paper:
- Selection benefit only vs random, small LLM sample: stated as limitation (Sec. 7, 7 of 9 matrices are MTEB); claims scoped to those matrices.
- Model-based greedy vs k-medoids: paper states significant on only 3-5 of 8 matrices.
- Theory vs real: paper states 16-65% gap, theory is shape not level.
- Single seed on dense/OLL: disclosed.

Remaining may (non-blocking): Figs. 2-3 small at column width; only two LLM matrices.
Outcome: approve.
