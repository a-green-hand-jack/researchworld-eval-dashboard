# Figure and table reproduction

The generators render the locked experiment outputs. They do not run or fit
models, replace missing runs, or compute uncertainty bounds. In particular,
no calibration cases enter the confirmation exhibits. Use the source tables
and native run traces described in `experiments/SCHEMA.md`; load Git LFS data
before regenerating the assets. The case table supplies trace inclusion and
recorded events. `Evidence` checks individual cases against published group
counts and ties paired summaries to the named locked arms and blocks.

The scripts use CPython 3.11.2, NumPy 2.4.6, and Matplotlib 3.11.2. The optional
PDF check uses PyMuPDF 1.28.2. These are the versions in the study environment.
The delivered assets use `experiments/evidence/confirmation/tables/` and
`experiments/locked.json` from the complete audited confirmation export
(analysis source revision `10ff634f2a3c2e09a2e3e502f9c5828f476f6a24`,
integrated in manuscript commit `b252db0ce403888a1f5e7cec8ec4cb95b68ed395`).
The measured post-lock hybrid interaction is from the audited supplementary
export (`c970a510cdb2`, integrated in `aed4d0246050`). Do not substitute the
calibration directory.
Trajectories default to the compressed checkpoint export. Pass `--raw` to
read the native run directory (or unpacked replay archive containing one
directory per run) instead. For the working presentation repository the module
prefix is `presentation`; the manuscript bundle installs the same files
under `figures/code` and uses `figures.code` from its repository root.

```sh
python -m figures.code.render --config experiments/locked.json \
    --analysis experiments/evidence/confirmation/tables --output figures
python -m figures.code.appendix --config experiments/locked.json \
    --analysis experiments/evidence/confirmation/tables --output figures
```

The two commands took about 15 seconds combined here for the complete
1,024-run export, without training. The balanced extension did not trigger,
so there are no H′ assets. Displayed values are rounded only after reading the
analysis tables; for exact values or decisions use the source CSVs.

## Main exhibits

| Asset | Generator | Exact evidence and meaning |
|:--|:--|:--|
| `ordinary-clocks.pdf` | `render.primary_p1` | P1. A/B from `cases.csv` (`summarize_case`, `clocks`) and `groups.csv` (`group_rows`): empirical cumulative onset fraction on each clock at every ordinary width, with legends `observed/complete`. Confirmation must occur by the cutoff; a blank crossing contributes to the denominator but not the numerator. C from `contrasts.csv`/`pairs.csv` (`pair_clocks`, `compare`, `family_ci`): paired low−high fit and held-out advances, and fit advance minus held-out advance, all in thousands of updates. Includes the number of paired blocks with neither held-out crossing. |
| `hybrid-clocks.pdf` | `render.primary_p2` | P2. A is the trained hybrid sustained-fit manipulation check on identical permuted train labels in the two arms; counts from the same case/group functions as P1. B is its paired restricted fit advance and one-coordinate bootstrap interval. C is the paired clean frozen-extra contrast at fixed adaptive core with both clock numerators among the paired blocks. Comparison data are `P2_permuted` and `P2_frozen` in `contrasts.csv` and `pairs.csv`. |
| `scope.tex` | `render.scope_table` | `contrasts.csv` (`compare`, `family_ci`), ordinary and frozen-extra rows in each regime. Pairs = complete/planned; held events = number of observed held-out crossings in the low arm / high arm, both on complete pairs. Estimates and intervals in updates at the common horizon. |
| `incidence.tex` | `render.incidence_table` | `incidence_contrasts.csv` (`compare`, `exact_binomial`). For each event, four counts partition all complete pairs. Diff. is the observed event risk at higher minus lower width in percentage points, with the analysis's conservative pointwise 95% interval. These are finite-horizon recorded events, not eventual rates. Delayed requires both verified events in order with a lag of at least 500 updates. |

Clock labels abbreviate **verified onset**, i.e. the first of the three
consecutive checkpoints at or above threshold, subject to confirmation by the
cutoff. These are not verifying-checkpoint times. The primary observation
cutoff is 12,000 optimizer updates and uses the 95%, three-checkpoint endpoint.
Time on the crossing/diagnostic time-series panels is symlog (linear through
100 updates, log above; plotted zero is initialization) to resolve early fits
without hiding late or missing events. The cumulative event curves are not
survival-model rate extrapolations. Positive paired advances mean earlier
recorded restricted clocks in the right arm. Horizontal dot/bars are the
published paired mean/interval; empty diamonds show the locked margins, and
the dotted line marks zero. The clean P1/P2 base intervals draw from the joint
six-coordinate family when confirmed by the source. The gate tests only
permutation fit; it does not measure clean held-out generalization. Rounded
numbers in tables are for display, not decisions.

## Additional evidence

| Asset | Generator | Exact evidence and meaning |
|:--|:--|:--|
| `delayed-by-width.tex` | `render.delayed_by_width` | `groups.csv` (`group_rows`, `exact_binomial`): ordinary-width delayed counts among complete runs with exact pointwise 95% binomial intervals. Contrasts across widths are not independent across rows. |
| `outcomes-primary.tex` | `render.outcomes_table` | `groups.csv`, `group_rows`: all complete primary runs by their verified-event categories; later drops listed as fit/held after the first confirmed streak. Complete/planned distinguishes valid noncrossings from incomplete calculations. |
| `paired-blocks.pdf` | `render.individual_blocks` | `pairs.csv` and `contrasts.csv`: all complete paired blocks from the two clean contrasts as small open dots (only vertically jittered). Same means, intervals and locked margins as main forest panels. |
| `traces-ordinary.pdf`, `traces-frozen.pdf`, `traces-permute.pdf` | `render.trajectories` | `checkpoints.csv.gz` (`checkpoints`, `train_case`) or native `trace.npz`, cut at the primary H using `cases.csv` to select complete runs. Plot all blocks (thin lines) and block means (bold lines) of accuracy and unregularized cross-entropy in nats per example (`loss_rows`); no seeded example is selected. In permuted arms the training targets are permuted but held-out targets are clean. |
| `permutation-gates.tex` | `render.permutation_table` | `contrasts.csv`, `compare`: same fitting lever at each modulus/density, with paired low/high verified fit counts and separate fit-only 95% intervals. Gate is the field in the published analysis. |
| `hybrid-controls.tex` | `render.hybrid_tables` | `cases.csv` for parameter counts/completion and `groups.csv` (`group_rows`) for observed block mean endpoint train/held test accuracy. Includes actual achieved permutation fit at the cutoff and frozen-only AdamW head performance. |
| `bank-init.tex`, `frozen-reference.tex` | `render.hybrid_tables` | `init_and_reference.csv` (`train_case`, `ridge_from_features`, `kernel_reference`) on complete primary runs at H. Initialization RMS entries are uncentered and averaged over blocks; rank is a range when it varies. Accuracy entries are per-block KRR count divided by the stratum size then averaged across blocks. Finite features and infinite-Gaussian kernel references are not AdamW and not a full NTK. |
| `freeze-toggle.tex` | `render.hybrid_tables` | `toggle32`, `toggle512` in `contrasts.csv` (`compare`, `family_ci`), paired frozen-minus-adaptive restricted clocks at fixed extra width. Positive advances favor adaptable extras. Intervals are separate descriptive families. |
| `hybrid-interaction.tex` | `appendix.hybrid_interaction` | Paired four-cell analysis (`hybrid_interaction.csv`, `hybrid_interaction_pairs.csv`, `hybrid_interaction`). In updates, the 512-vs-32 width advance when extras can adapt minus that when they are frozen, at fixed core and H. The 95% intervals are descriptive and simultaneous across the two clocks. The all-four-observed column distinguishes capped outcomes among complete block quartets; the table is not a replacement for either locked contrast. |
| `hybrid-readouts.pdf` | `appendix.mechanism_figure` | `diagnostics.csv` (`diagnostics`), matched steps and common complete P2 primary blocks. A/B show mean full-model, core-only (trained logits), and train-only core ridge-refit held-out accuracy. C shows the mean per-run core sum-aligned interaction energy fraction as a percentage. Bands, where supplied for the same cohort, come from `diagnostic_arm_summaries.csv` (`diagnostic_arm_summaries`) and are pointwise 95% bootstrap intervals, not simultaneous confidence regions. Core logits are a test-time removal of extras, not an alternate training trajectory. |
| `hybrid-readout-gaps.tex` | `appendix.readout_comparison` | `diagnostic_arm_summaries.csv` (`diagnostic_arm_summaries`): core-only minus full and core-refit minus full for the wide frozen hybrid, in percentage points at updates 500/1,000/2,000, with descriptive pointwise 95% bootstrap intervals on within-run gaps. |
| `hybrid-early-diagnostics.tex` | `appendix.early_mechanism` | `diagnostic_contrasts.csv` (`diagnostics`, `family_ci`), the `early` window (250/500/1,000/2,000 updates), measured in each block then paired. High-minus-low differences, pointwise descriptive intervals, and complete matched-window denominators. These can differ from the number of complete whole-horizon traces in case of later run failures. |
| `endpoints.tex`, `modifier-effects.tex` | `appendix.endpoint_sensitivity`, `appendix.modifiers` | `contrasts.csv`: secondary thresholds/persistence using the common horizon; `modifier_contrasts.csv` (`matched_modifiers`, `family_ci`): gain/decay interaction as the modified minus standard width effect in matching blocks, not a direct change in clock times or an independent test of laziness. |
| `scope-changes.tex` | `appendix.scope_changes` | `scope_changes.csv` (`scope_changes`): common-H range checks, displaying each scope estimate minus its corresponding main estimate (updates); independently resampled settings preserve within-setting pairing. Intervals are descriptive simultaneous within each three-coordinate comparison. |
| `rare-clock-bounds.tex` | `appendix.rare_clock_bounds` | `incidence_contrasts.csv` (`compare`) for contrasts with neither arm crossing for a clock in any complete pair. The one-sided 95% bound for ever recording a crossing within H in either arm multiplied by H yields a bound on the **absolute population mean restricted advance**, not on the other clock, differential or any eventual advance. |
| `transpose-accuracy.tex` | `appendix.transpose_accuracy` | `groups.csv` and `cases.csv` at the primary H: mean endpoint held-out accuracy for each transpose-exposure stratum over blocks with at least one such pair. This is stratification, not a swap-grouped training manipulation. |
| `*-H24000.*`, when present | `render` extension branch | Same source functions and criteria at the balanced extension horizon. Generation is gated by `extension_trigger.json`, not by the sign of a contrast. These displays supplement, not replace, the primary H analysis. |

All figures are vector PDFs with embedded type, exported and placed at
5.5 in / 396 PDF pt (`\includegraphics[width=\linewidth]{figures/...}` in
ordinary text-width floats). Editable table fragments begin in `\small`
(9 TeX pt) and should be centered, not rescaled. The paper owns the captions
and labels. The display floor is a project convention (8 TeX pt plotted,
9 TeX pt tables), not an official numeric ICLR rule. For a standalone check:

```sh
python figures/code/audit_fonts.py figures/ordinary-clocks.pdf --floor-tex-pt 8 \
    --require-text 'Held-out crossing'
```

For the actual rendered document use `--page` and `--rect X0 Y0 X1 Y1` on the
placed region of the build corresponding to the source revision, then
visually inspect labels, captions, table alignment and neighboring floats.
