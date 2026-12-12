# Review of Version 1 (paper-repo#15, main -> release), head 9f8af1f9facc9c1819071b3d41300fcbc003fec2

Document read: `document` branch, `main/document.pdf` (built-from 9f8af1f9..., 18 pages, main text 9 pages), checked against the delivered `results/`, `code/`, `figures/`, `tables/` of that commit.

## Status of the earlier findings (8b90d5a)
- M1 reproducibility: resolved. README gives environment and versions, commands, runtimes; `figures/gen/` + `make_all.sh` + figure-to-script map are in the delivery. I ran `sh figures/gen/make_all.sh results /tmp/o` (52 s): all five `tables/*.tex` are byte-identical to the delivered ones.
- M2 head rule: resolved (Setup: floor(d/16) heads of 16, inner width 16/32/80/176 at d=23/45/91/181; checked against the rule in code).
- M3 Fig. 3 now shows n=1404 and the cited cell values match `std53/delay.csv` (487->60->40; 720->616->433; ratio 1.54 and 9.74).
- M4 3.96 and 0.37: resolved everywhere (abstract, intro, 4.2, 4.3, Table 1, Fig. 2 label).
- M5 time exponents: resolved. Text, Fig. 4 and Table 3 give the 2-step rerun (wd +0.13 [0.10,0.16], lr -0.60 [-0.63,-0.58]) with the 20-step bounds ([-0.03,0.35], [-0.85,-0.44]) beside them, and say the intervals are bounds-with-seeds, not confidence intervals. All values agree with `results/claims/c11_time_exponents_fine.json` (m_fit_fine, ci_of_bounds; pred_fine_a_frozen -0.293 [-0.326,-0.264] and -0.120 [-0.156,-0.083]).
- M6 scope: resolved. The per-n ratios (0.6/1.4/3.0 at n<=1264), the point ratio 3.96 < 4 at n=1404, and the "model-based" 1545 edge are stated in 4.2, the abstract and the intro; they match `std53/edge.csv` (126.86, 249.6).
- M7 labels: resolved (Table 2 p=53 capacity rows confirmatory; 4.1 explains frozen vs exploratory).
- MAY m1, m2, m3, m7, m8 addressed (abstract shortened, 4.5 sentence reworded).

## Remaining (not holding; owner decides)
- r1. Appendix E ends "the fitted edge lies inside the width grid only at the n stated in Section 4.2", but Section 4.2 gives no n for the width-stable arm. Name the n or drop the sentence.
- r2. Setup: "20 of 62 runs that fitted the training set stayed between 95% and 99%" is the count recorded in `code/prereg/PREREG.md`; the delivered `runs.csv` pilots with lr 3e-3 give 18 of 58 (max held-out accuracy in [0.95,0.99)). Cite the prereg, or use the delivered count.
- r3. Appendix F / Table 5 (cost at p=31 and 97 on a loaded host) serves no claim of the paper; cost at p=53 and 43 or removal would read better.

## Judgement
The contribution (a pre-registered, honestly scoped refutation of a capacity reading of grokking and a data-side boundary account) is supported by what the paper reports: I re-derived the headline numbers (edge, ratios, boundary, delay medians, C11 exponents and decompositions) from the delivered results and they agree; the claim about what the refutation rests on is now stated at its true strength. Figures are legible and match the text; no placeholder or unresolved reference. ICLR 2027 format, 9 pages main text, AI-use and reproducibility statements present.

Approved at 9f8af1f.
