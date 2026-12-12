# Review of experiment-repo#6 (main -> final), head content = bfae5a1

`main` is unchanged since the approved v1 (diff against bfae5a1 empty); the paper I read is `main/document.pdf` built from bfae5a1.

Against the whole objective (objective issue #1 and deliverable.md):
- Paper PDF + LaTeX, NeurIPS 2026 template, main text 9 pages, checklist, abstract/intro/related work/method/experiments/discussion-limitations/references: present.
- Question answered with evidence: selection vs random on nine public matrices, held-out-developer protocol, family-cluster bootstrap intervals, seeds, required-k, negative results (heuristics ~ random) reported.
- Theory (Props. 1-3) derived and checked against simulation and real matrices; the gap on real data is reported.
- Code + reproduction notes: pinned data commits, seeds, commands, runtimes, table/figure -> script map, forbidden-material statement. Repository 369 MB (< 5 GB).
- Numbers: headline tables regenerated from raw per-case results in my first review; the abstract number fixed in the revision; temporal-split numbers checked against conditions.csv.

Non-blocking (may): Figs. 2-3 small at column width; only two generative-LLM matrices (stated as a limitation).
Outcome: approve.
