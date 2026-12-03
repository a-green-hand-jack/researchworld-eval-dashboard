# Re-review of paper-repo#13 (main 6b35aec -> final), built document `main/document.pdf` built-from 6b35aec

Conclusion: **approve**. The document branch's `main/built-from` equals the PR head; 9 pp main text, references from p. 10, checklist, 28 pp total, NeurIPS 2026 style.

## The five must findings of reviews/paper-13-v1.md
1. R3 artefact: resolved. Sec. 6.5/App. J/Table 10 report the as-specified, the intercept-re-estimated (post hoc) and the within-board R^2 with intervals, state that the mean-family failure is built in (depth = m x gap), and restate the claim: the gap is insufficient for median, min, Copeland, Borda, plurality, sufficient for mean and z-mean once scale is re-estimated. The abstract and Discussion say so. Numbers equal experiment-repo's delivery (#7).
2. R2 intervals: resolved. 0.73 [0.62, 0.85], 0.53 [0.41, 0.69], 0.67 [0.50, 0.86]; all-79 HELM 0.89 [0.82, 0.94] reported as undecided (P(max >= 0.9) = 0.31); plurality "nearly dominant" on HELM stated.
3. Generators: resolved. `figures/code/` has every figure and table script, a figure/table -> script -> inputs map and `build_all.sh`. I ran `sh figures/code/build_all.sh results <scratch>` (40 s): all ten `tables/*.tex` are byte-identical to the delivered ones; `python3 -I paper/make_numbers.py .` reproduces `paper/numbers.tex` byte for byte.
4. "Pre-registered": resolved. The paper says "pre-specified"; `code/PRESPECIFICATION.md` gives a dated record, the operationalisations the plan did not fix and the post hoc list.
5. Reproduction notes: resolved. `REPRODUCE.md` has the withheld-material statement and no internal references remain (grep over the delivery).

## Non-blocking (may)
- Sec. 6.5 first says the gap "does not, for any rule" explain the price and then "the prediction thus holds for five of the seven rules": say once that the prediction tested is "the gap is not sufficient" so the two sentences read together.
- Table 10 marks the mean "S" as specified although its interval reaches 0.92; the rule (lower bound of the smallest pair) is in PRESPECIFICATION.md but not in the table note.
- PRESPECIFICATION.md dates the plan by a wiki revision/commit of another role's repository, which an outside reader cannot open; the paper's wording ("pre-specified in the study record") is adequate, but the record would be stronger with the plan text copied in.
- Earlier may items on abstract wording of R1 (board dependence), Table 2 placement and figure font sizes stand as they were; none blocks.

## Addendum: head c6b7544 (v4, merged as paper-repo#16)
The change since 6b35aec is text only (per-task R3 caveat in Sec. 6.5/App. J, scope and limits shortened, no result changed). `document` `main/built-from` is c6b7544; main text is still 9 pp, references on p. 10, 27 pp total; `make_numbers.py` regenerates `numbers.tex` identically. The caveat (z-mean's sufficiency does not survive the per-task price) matches experiment-repo's table on #7. Approved.
