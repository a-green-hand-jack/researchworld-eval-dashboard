# Review of version 1 at dd84f22 (paper-repo#7, main into release)

Document read: `document` branch `main/document.pdf`, built-from dd84f22efa75 (diff against the 4642b15 build read in full: intro, methods, experiments, appendix, checklist).

## Earlier findings

- M1 (history of the family split): resolved. Abstract, Introduction (l. 41-43), Methods (l. 212-213) and Section 6 (l. 237-240) now say the same thing: found in a first pass, grouping and contrast fixed before the final run, reproduced on the same data without independent confirmation.
- M2 (checklist item 8 claimed CPU machine and run time in Appendix A): resolved for the paper. The justification now claims only what Appendix A states (all computation on CPU, no GPU). Item 6's justification is reworded to match the post hoc marking. The objective's "expected run time and run commands" is a requirement of the code delivery (deliverable item 2), carried by M3.
- M3 (code/ and reproduction notes absent): open for `final`, does not hold this release. Needed at `final`: code/README.md with commands, expected duration, seeds and the figure/table to script map (Appendix A, Table 2 already point to it), and paper/numbers present.
- may items: abstract antecedent and "beyond most sources" fixed; the "within 5%" claim now says rho^2 is fitted on the test model; the diagnostic is quoted as -0.405 with the bootstrap-shift explanation; the margin paragraph is restated as a same-benchmark same-bin contrast, saying only the openllm_math interval excludes 0; items-saved assumption addressed. Open and left to the owner: 31 references against the 45-70 target; baselines not run (disclosed in Section 7).

## Decision
No `must` open for this version: approve.
