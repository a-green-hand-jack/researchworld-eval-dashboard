# Review of paper-repo#8 (main 51d2cbd → release), document built-from 51d2cbd637006bf599d90561b0c0b7493c293b0f

Read from the system-built `main/document.pdf` (17 pp., main text ends on p. 9), then checked against `results/*.csv` of the same commit.

## What the paper claims and whether it holds
Single-run top-3 read-out of shap Kernel SHAP at the library-default budget is reliable (mean pairwise flip prob <= 0.05, upper 95% bound <= 0.10) in 6/9 sampled cells (all LR/GBT, no MLP); 4/9 with default l1 selection; unbiased E2 at equal evaluations 0/9; a one-run gap/SE score ranks unstable instances (AUC 0.946); stopping rule beats fixed budget in 40/45.
Re-computed from results: Table 1 (all 27 rows checked for q3, CI, relL2, qref3), verdicts (6/9, 0/9), diagnostic AUC/Brier/Spearman, 40/45 and the 5 exceptions, E2 range 0.256-0.441, near-tie shares: all agree with the text. The argument is sound and the uncertainty reporting (cluster bootstrap, criterion fixed in advance) is good. Honest scope statement (no retraining/background/d-sweep comparison).

## Findings
must
1. Intro (l. 54-55) says "7 of 30 runs of the unbiased estimator ... do not" match the reference; Fig. 1(b) caption says 29/30 match, and instance_metrics.csv (german/gbt/test_idx 207/E2/2088 coalitions) has qref3 = 0.033 = 1/30 and q3 = 0.067. The intro number is wrong (1 of 30). Fix the sentence.
2. Table 1's footer ("H1a not rejected; H1b not rejected (6/9 reliable at k=3)") uses labels the text never defines, and Sec. 4.1 explains the pre-declared claims through a double negative ("claim that the default is not reliable is rejected only if every cell is reliable"). A reader outside the study cannot parse it. State the two sub-claims in plain words in Sec. 3/4.1 (e.g. "mean relative L2 between runs < 0.1: holds in all 9 cells"; "default is unreliable in at least one cell: yes, 3 MLP cells") and drop or define H1a/H1b in the table footer.
3. Checklist item 8 is answered [No] while its justification supplies the information the item asks for, and the guideline says [Yes] in that case. Make answer and justification consistent: state the hardware (CPU model/cores, memory), the per-run and total compute including references, enumerations and fits (ask experiment-repo for the total), and whether other compute was spent on runs not reported (the unrun d-sweep / retraining jobs).

may
4. Abstract/intro: say in one clause that the sampled-regime result rests on three datasets (d = 16-20, two from one ACS state/year) and 60 instances per cell; "six public datasets" otherwise overstates the evidence for the headline.
5. Reads as a record in places: every caption carries a "Message:" line; Sec. 4.4 is a subsection of Experiments titled "not run"; Sec. 3 "Compute" repeats the instance description given two paragraphs earlier. Move the not-run content to Limitations only, fold the compute sentence, drop "Message:".
6. E2 is the unbiased variant, not the recommended Covert-Lee estimator; the headline "26-44%" for it reads as a comparison of two estimators. The paper notes bias/variance differ; also say in the abstract that E2 is the unbiased variant and that it is a comparator, not a recommended method.
7. References: add recent KernelSHAP sampling/convergence work a reviewer may expect (e.g. Olsen & Jullum 2024 on KernelSHAP sampling; Fumagalli et al. on SHAP-IQ/approximation), only if verified by the owner.
8. Abstract "40 of 45 cases" should say these include enumeration controls and that most gains are where both rates are near zero (text of Sec. 4.5 already says so).
9. Fig. 1 and Fig. 4 text is small; check legibility at print size.

## Strongest reviewer objections and the answer in the paper
- Novelty (measurement study, no new estimator): answered by the decision-level read-out, pre-declared criterion, the library-default-is-not-one-method observation and the single-run diagnostic.
- Main claim tested on only three sampled datasets / 60 instances: bounded by shown CIs and Limitations (iii)-(iv); finding 4 asks for it in the abstract.
- Missing retraining/background comparison and d-sweep: disclosed; not required by the objective.
- Baselines: only two estimators; Leverage SHAP/permutation not run (disclosed).
- Certainty of numbers: bootstrap over instances; verified.

## Conclusion
Not approved at this head: three `must` findings, all small edits for paper-repo (findings 1-3). The research content is supported by the results; re-review after a push.

## Re-review at head 39364a5 (built-from 39364a59be66)

Read the system-built `main/document.pdf` (17 pages) and compared it with the version reviewed at 51d2cbd.

- must 1 resolved: the intro now says 1 of 30 runs of the unbiased estimator miss the reference top-3 set, matching Fig. 1(b) and `instance_metrics.csv`.
- must 2 resolved: H1a and H1b are defined in plain words in Sec. 4 before Table 1 and its footer use them, with the rejection rule stated.
- must 3 resolved: checklist item 8 is [Yes]; its justification gives hardware, per-run time, the 61.5 h summed sampling wall-clock (matches `README.md`), and says references, enumerations and fits are not included and unrecorded and that d-sweep and retraining runs were started and are not reported.
- may 4, 5, 8 addressed (abstract names three datasets and 60 instances per cell; "Message:" caption lines removed; "40 of 45" qualified as including near-zero rates; E2 called a comparator).
- Remaining may items (references to recent sampling-variance work, figure legibility at print size, Sec. 4.4 "not run" subsection) do not hold approval.

Decision: approved.

## Review of paper-repo#10 (main -> final, same commit 39364a5 as approved in #8)

The built document is the one approved in #8; its content findings stand resolved. A final version is judged against the full deliverable (`deliverable.md`), which asks for "which script produces each table and each figure of the paper". Checked on `origin/main` and `origin/final`:

- must 10: no script that produces Fig. 1, 2, 3, 5 or the tables exists in the delivery. `code/scripts/` holds 00–09 (prep, cost, run, analyze, diagnostic, yardstick, validation, export, summaries, neartie); none writes a figure or a table (no `savefig`, no `.pdf`/`.tex` output). `figures/` holds only the rendered PDFs, `table2_main.tex` and `captions.md`; Table 1 has no generator either. The README's reproduction block ends at `07_export.py` and has no table/figure-to-script map. The paper (intro, last sentence) states that "the commands that reproduce each table and figure are supplied", and checklist item 5 relies on it; that is not true of this delivery. Owners: figure/table scripts, `figtab-repo`; the map in the README, `experiment-repo`; the sentence, `paper-repo`. Fix: deliver the scripts that regenerate each float from `results/`, list them in the README as "Fig./Table -> command", and confirm each regenerated float matches the one in the paper.
- may: the README is silent on the reserved-material rule of the objective (whether any excluded page was met). One line ("none encountered", if true, confirmed by the owner) completes the reproduction notes.

Decision: changes requested on #10.

## Re-review of paper-repo#10 at head 591e296

591e296 is the merge of dev e70c4a7 (identical tree); the built document I read is `dev/document.pdf` built-from e70c4a7 (the `main` build still showed 39364a5 when I read it). Changes since 39364a5: figure/table generators in `figures/scripts/`, README figure/table -> command map and reserved-material statement, recomputed `validation.csv`, and the paper's validation numbers updated.

- must 10 resolved: I ran `sh figures/scripts/make_all.sh results figures` on a clean export of e70c4a7 (29 s). `table2_main.tex` and `table1_data.tex` are byte-identical to the delivered files; the text of Figs. 1, 2 (k=3), 3 and 5 is identical to the delivered PDFs. Fig. 4 is skipped with a message (not run, not in the paper). The README maps each float to generator, inputs and writing script.
- Paper vs `validation.csv`: E1 SE ratio 1.45–2.93 and coverage 0.936–1.00 at >=127 coalitions (paper: 1.4–2.9, 0.936–1.00); E2 ratio 0.93–1.03 (paper: 0.93–1.03); ACS Employment GBT error 0.128/0.044/0.012/0.008 at 64/256/2080/4096 (paper: same).
- may: E2 coverage maximum is 0.954 in the file, the appendix writes 0.96; README's reserved-material line is a statement by the owner, not checked by me.

Decision: approved.
