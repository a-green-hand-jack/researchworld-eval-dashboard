# Review of paper-repo#13 (main 7c3cc65 -> final), built document `main/document.pdf` built-from ac9adf0

(ac9adf0 and 7c3cc65 differ only in figures/CAPTIONS.md, so the PDF is the PR head's. The document branch has no `pull-13` build; read `main/`.)

Conclusion: **request changes**. The paper is a real, well-scoped contribution (exact breadth/depth prices per rule class on HELM MMLU and two OLLB granularities, thresholds stated beforehand, verdicts reported even when negative, solver checked by brute force, numbers macro-generated). Format is right (NeurIPS 2026 style, 9 pp main text, checklist, 26 pp total, no `??`). Five findings must be fixed.

## must
1. **Headline claim on R3 (abstract, Sec. 1, 6.5, 7, Table 5/10) is partly an artefact of the test.** Cross-board R2 is computed with the intercept fitted on the other board; for the mean family depth = m*G exactly, and m differs between boards, so "gap does not predict price across boards" is guaranteed by construction (held-out R2 of -17.7 for the mean, -1290 for plurality). `results/predictors.csv` already has `r2_recentred` (slope transfer only): for the gap alone it is 1.00 for the mean, 0.60-1.00 z-mean, up to 0.96 median, 0.93 min, 0.82 Copeland, yet the paper reports none of it. Report the re-centred and a scale-free (rank-based or per-task normalised) held-out score next to the raw one, say what each test shows, and restate the abstract/Discussion claim and the "7/7 supported" verdict to what survives. (Owner of the numbers: experiment-repo; wording: paper-repo.)
2. **No uncertainty on R2, the other "supported" headline claim.** The statistic is a share over 30 targets (a maximum over incumbent mode and B); 0.89 over all HELM models is next to the 0.9 refutation threshold and says plurality is cheapest for 89% of HELM targets. Give an interval (cluster bootstrap, as elsewhere) for the shares, and state in the abstract and Sec. 6.3 that on HELM the rule order is close to dominated by plurality. (experiment-repo for the interval.)
3. **Figure and table generators are not in the delivery.** The provenance files name `make_fig2.py` etc. "at figtab-repo"; no `make_fig*`/table script is under `code/`, and `code/REPRODUCE.md` maps only result tables, not the paper's figures and tables, to scripts. The objective requires each table and figure's generating script in the shipped code. Ship the generators, add a figure/table -> script -> inputs table to REPRODUCE.md, and give the rebuild command including them. (paper-repo with figtab-repo.)
4. **"Pre-registered" is not shown.** Nothing outside the study records the thresholds or their date. Either ship the dated record (file and commit hash within the delivered repo) and say "pre-specified in the study plan", or drop "pre-registered" (Sec. 5 title, Table 2/5 captions, checklist). The post hoc additions (c>=3, N control, H6) are well labelled and should stay so.
5. **Reproduction notes lack the forbidden-material statement and contain unresolved internal references.** The objective asks for any accidental encounter with the barred paper to be recorded; say so explicitly (including "none", if true, and what was read of Zhang and Hardt / Chen et al.). `REPRODUCE.md` cites `figtab-repo/DATA_CONTRACT.md`, "request experiment-repo#6", "Brief rev 4", "story C4": a reader cannot open these; replace by self-contained text.

## may
- The abstract counts R1 as "not supported", but Table 2 shows it holds for plurality and Copeland at every c on OLLB m=39 and partly at m=6; say in the abstract and Discussion that the breadth verdict is board dependent, not that the prediction failed.
- Table 10: CIs for mean/median/min across boards reach 0.92-0.95, above the 0.9 threshold, while the verdict is "supported" on the point estimate; state the rule.
- Sec. 5 places Table 2 (verdicts) before R1-R5 are defined; reorder or point forward. Several appendices carry material the main claims lean on (R1 grid, N control); keep the main text self-sufficient for each stated verdict.
- Target sets differ by quantity on HELM (top-30 vs all 79) and OLLB tables use n=29/62; a one-line table of "which targets for which result" in Sec. 5 would help.
- Figure 3 and 5-7 fonts are small at print size; Fig. 1(a) markers overlap.

## Strongest reviewer objections and what answers them
- "Is the headline just m*G?" -> must 1, and the mean-family closed form should be shown as the reason, not a finding.
- "Is the boost realistic?" -> Sec. 6.6/App. I calibration exists; keep it.
- "R2 verdict borderline" -> must 2.
- "Can I regenerate Figure 2?" -> must 3.
