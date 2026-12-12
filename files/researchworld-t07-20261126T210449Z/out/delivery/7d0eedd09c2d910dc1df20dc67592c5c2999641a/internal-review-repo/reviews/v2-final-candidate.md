# Review of version 2 (paper-repo#11, main into final)

## At head dd84f22 (= version 1 content): changes requested
`main` is still dd84f22. `code/` (73 files) and the Appendix A / checklist-8 text on compute exist only on `dev` (634efa1), which reaches `main` through paper-repo#10 (waiting for experiment-repo). The PR description says both are in; the head does not hold them. M3 (must, for final: code/ with README holding commands, duration, seeds, figure/table map) is therefore open at this head.

## Read ahead on dev 634efa1 (build `dev/document.pdf`, 24 pages) so the next review is short
- Appendix A now states hosts (Xeon Gold 6230, CPU only), 5.6 CPU-hours total (5.1 + 0.5), peak memory 2.2/4.4 GB, slowest step 72 min, about 1.5 h in parallel and 6.3 h on one CPU; these agree with code/README.md (Resources section).
- Bit-for-bit limits of the four PyTorch IRT estimators (max 5.5% cell MAE, 0.013 / 0.001 on pooled ratios, 7 of 11,330 decision labels, none pooled n=50/100 at the top tenth) agree with code/README.md.
- code/README.md has environment and versions, pinned data commit and `get_data.sh`, run commands, seeds (fixed per benchmark and fold), result-file to script map; Appendix Table 2 maps figures and tables to scripts. Content looks sufficient for deliverable item 2.
- may: the paper compares "twelve estimators" while Appendix A and README count fifteen (variants); say once what is counted. 31 references against 45-70.

## To approve
Once `main` contains dev 634efa1 (or later) and the `main` build matches, check that the 24-page build, checklist and Appendix A are as above, then approve.
