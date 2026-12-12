# Display design and evidence contract

This is an implementation plan, not a report of results. It follows the story
wiki's `Outline` (P1–P3, lock revision `51e41ac8c544da556091614b688e09a96a1d5a53`).
The final inventory will give the exact upstream result paths and functions,
generator command, output asset, and include width for each display; it will
account for plan changes and uncompleted work. The delivery owns only
`figures/`, with editable LaTeX fragments and no outer figure/table environment;
the manuscript owns captions, cross-references, and float placement.

| Exhibit | What the reader checks | Source inputs needed |
|---|---|---|
| Ordinary width (P1) | Compare the two clocks, not just a gap. Display empirical observed crossings by update for train and held-out, and make the paired designated contrast visible: fit advance, held-out advance, and their difference, against zero and the two locked margins. End-of-horizon numerators and denominators identify which clocks remain unobserved. | Certified event times and flags, width/parameter and horizon metadata, complete paired contrasts and the analysis owner's joint intervals, inclusion and failure counts. |
| Fixed-core intervention (P2) | Show the trained hybrid permutation-fit check (achieved absolute training fit, certified counts and paired timing advantage) alongside clean clock effects; identify the low/high **nonzero** frozen extras, constant core, and fixed-width adaptation toggle. Show clean effects even if the fitting lever is unvalidated, but do not treat them as a mechanism test with a validated lever. | Matched permutation and clean results, the predeclared manipulation criterion, clean contrasts and interval endpoints, control results and bank-scale checks. |
| Scope table | Locate each prime/split protocol, block count, horizon, outcome and censoring distinctions, and restricted effect estimates with intervals where assessed. Show whether measurements bound scope or remain imprecise. | Locked and executed settings, analysis-cohort counts/uncertainty, and failures distinguished from valid non-events. |
| Mechanism / diagnostic supplement (P3) | If measured, align train-only probes, structure and full/branch performance at matching updates. The stronger suppression account also requires aligned optimized loss/residual, core data gradients/updates and probe progress. Transpose exposure, fit-loss curves and sensitivity analyses should remain inspectable without a selected-seed narrative. | Keyed trajectories and paired summaries, training/readout definitions, uncertainty scope, control references. |

**Encoding.** Accuracies and losses get separate axes. For a given analysis
cohort, each crossing plot divides the cumulative count of *certified* events
by the full analyzed denominator, never the number of successes. No crossing
by the cap is not a timestamp at the cap on that plot. A verified event exactly
at the cap, if the protocol permits it, is counted. The actual lock dates
streaks at their **first** qualifying checkpoint and verifies the next two
qualifying checkpoints by H. The latest detectable onset at H=12,000 is
11,900. Do not label these times as confirming checkpoints. Failure and
exclusion counts are separate from administrative non-crossings. Plot the
finite-horizon paired effect estimates and supplied intervals, where
identifiable, using a common axis and explicit low-minus-high sign. When both
held-out clocks are unobserved, the restricted advance is zero mechanically;
do not present it as evidence of equal real times or as observed grokking. Show individual blocks where useful;
small hollow points show blocks, solid points and bars the estimate and interval,
and open diamonds mark locked thresholds. Do not infer paired differences by
subtracting group intervals or guess missing values from another panel.

**Delivery checks.** Match source and display at the level of all data series,
intervals, denominators and control labels. Export vector PDF at native placement
width (no bbox crop) and use editable LaTeX for tables. Encode series redundantly
with marks or line styles as well as color. Check the system-built document at
its actual include widths (`presentation/audit_fonts.py`, followed by visual
inspection of labels, captions, table alignment, references and adjacent pages).
Record displayed settings and any departure from the lock next to the result or
in its caption/methods link. The main-text assets are placed at the full
ICLR 2027 one-column width (5.5 in / 396 PDF pt), confirmed in `paper-repo` #4.
Per `venue-repo` #4, the project target (not an official cutoff) is 8 TeX pt
minimum placed plot type, 9–10 pt preferred, and 9–10 pt editable table text.
Export main figures at 5.5 in with default lettering at least 9 PDF pt; do not
resize tables. Distinguish PDF-point export dimensions from TeX-point type.

**Preparatory software.** No study outputs are rendered by the plotting
primitives alone. `presentation/traces.py` normalizes raw `train_case` counts
and loss sums by the matching stratum denominators and preserves availability;
no event flags or inclusion are inferred from raw traces. `panels.py` provides
main clock and appendix trajectory encodings. `evidence.py` selects locked
rows and checks censor counts and left-minus-right paired signs against the
complete cases, while using (not recomputing) the analysis intervals. The
entrypoint is `python -m presentation.render --config PATH/locked.json
--analysis PATH/summary --raw PATH/runs --output PATH/figures`. It has no
calibration-to-confirmation or mock fallback. The adapter was checked against
the measured calibration traces in experiment-repo (not published as output
assets), and the calibration-only text audit recovered 9.03 TeX pt at native
5.5 in width. `MPLBACKEND=Agg python -m unittest discover -s tests` tests clock
and pairing semantics, interval coordinates, per-stratum normalization, vector
text extraction and font scaling in isolation.
