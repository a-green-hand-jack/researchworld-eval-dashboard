# Leaderboard audit exhibits

These are display generators, not analysis code. The story contract is the `story-repo` Outline rev. 3 and `claim-map.md` at `4203f15197b9ad39f05a2fa7d2491e3aaa7d9f68` (see `results-brief.md` there). Upstream case and claim algorithms belong to `experiment-repo`. Normalization must point to a frozen result manifest, not to a plan or a manually edited census. The fixture below tests typography, complete grid parsing, and status semantics; **it supplies no empirical result and must not be included in a paper**.

## Include map and reading contract

Files under `exhibits/` are presentation-owned in `paper-repo/dev`. The manuscript owns the floats, labels, caption sentences, prose cross-references and placement. The TeX bodies require `booktabs`, use normal inherited font size, and must not be wrapped in a `resizebox` to make them fit. Place both PDF figures at `width=\linewidth` in a full-width float.

| Story key | Asset (relative to `exhibits/`) | Reading contract |
|---|---|---|
| F1 | `main/frontiers.pdf` | Share certified to reach unique first in the fixed common-three challenger cohort. One board per row, one rule per column. Each rectangle represents one tested cap/breadth; caps are discrete levels, not equal-dose intervals. Zero certified share has its own white bin. Hatching, if present, means at least one unresolved result in that cell; color is the **lower** certified share, not an estimate conditional on certifying the result. The rightmost column gives the all-task budget; its exact counts are in S-F1 counts. |
| F2 | `main/paired_cells.pdf` | Four exact counts per registered cell, in fixed order: median-only / mean-only on the top line, both / neither on the next line. A third `?` count is shown only if nonzero. All are two-rule **same-ID** outcomes. Pair counts use the common mean–median challenger reporting cohort, not the F1 cohort or the full scoring roster. Both panels retain the full scoring roster when evaluating first place. The main-text anchor is 10 p.p. at 15 HELM subjects and 2 OLL families; use the `paired_anchor_c10_kceilquarter` entry in the caption facts. The separate OLL footer compares same-cohort direction counts at k=3 versus k=6, solely at 20 p.p. HELM tasks are subjects; OLL tasks are normalized benchmark families. Unique-first, frozen competitors, cap in percentage points on the normalized score scale. |
| T1 | `main/paired_summary.tex` | Board-specific **submission unions** over registered budgets: at least one median-only cell (`D+`), at least one mean-only cell (`D−`), or both directions on the same ID at different cells (`Dboth`). Give the denominator and 1-ID resolution. A range denotes a certified count bound, not a sampling interval. A board meets the criterion if both directional lower counts reach `ceil(n/20)`; it does not if either directional upper count is lower. The signed claim requires both directions on both boards. Do not interpret `Dboth` as both rules winning in a single budget cell. |
| T1 magnitude | `main/paired_magnitude.tex` | Same mean–median cohort, but **any** breadth up to all tasks. At 10 and 20 pp, report the full reachability partition and median signed `K_median−K_mean` with `[Q1,Q3]` among the `Both` submissions with exact paired minima. Negative means fewer median tasks. The table is optional as a separate main float only if this scoped magnitude and the contrast at widest breadth are clear elsewhere in the main text. |
| T2 | `main/crossed_gaps.tex` | Among confirmed F2 discordant cells only: counts of cells, with distinct IDs in parentheses for each class. “Gain separates”: only the original winning rule's gain passes when gaps are crossed; “Gap separates”: only the original losing rule's gain passes when crossed. “Both pass” and “Both fail” refer to both crossed comparisons. Do not sum distinct IDs across classes. A direction with no confirmed cells has no attributable discordance. |
| S-F1 all-eligible | `supplement/all_eligible_grid.pdf` | Colors count challengers certified to become sole first with a change, out of the full eligible roster. Initial sole winners (`K=0`) are annotated separately by rule and are not wins by targeting. |
| S-F1 counts | `supplement/full_breadth.tex`, `supplement/all_eligible_full_breadth.tex` | Each cell prints `reach / unattainable / unresolved` at `k=d` for common-three, and `already first / reach / unattainable / unresolved` for all eligible. The counts exhaust the stated cohort. Unattainable means certified failure at **full breadth under the tested cap**, not impossibility of training. |

Table captions go above and figure captions below. Additional primary companion inputs are in `supplement/`: `provenance.tex` (source-to-roster accounting), `baseline_leaders.tex` (rank-one IDs, ties retained), `paired_magnitude.tex` (all five limited-grid caps, full-breadth partition, signed counts and median with quartile endpoints), `pair_cohorts.tex` (directional unions for each rule pair and exact reporting scope), `comparator_magnitude.tex` (same pair/scope comparisons at 20 pp and full breadth), and `worked_brackets.tex` (one selected example per board; see `PRIMARY-DISPLAYS.md`). Complete case-wise distributions and all caps/budgets are in the upstream hashed Parquet and JSON outputs.

Use the official NeurIPS 2026 5.5 in / 396 PDF-bp line width for both main and supplement. Body tables are inherited 10 TeX pt; figure labels are 9 PDF bp (embedded TrueType; no raster). There is no formal venue-specific graphics font minimum; venue recommends effective 8–9 pt for readable figures. Fixture F1 is 3.19 in tall without caption; F2 is 2.44 in with one unresolved cap row and adds about 0.09 in per extra unresolved row. Shorter objectives are design aims, not reasons to remove an honest outcome.

## Normalized display intake (version 1)

The preferred interface to experiment is its **native** result exports plus an adapter, not editing the analysis to this spec. This JSON is a normalized join over those native keys. All counts are nonnegative integers, and all grid keys are exhaustive with no duplicates. It is keyed to the verified design and rejects changed board dimensions, budgets or cohort IDs; intentional analysis departures require a documented presentation update.

Top-level keys:

- `schema_version`: `1`; `snapshot`: stable immutable run manifest ID. Do not retag a mutable results directory as a snapshot.
- `full_grid`: `{board, cohort, rule, cap, k, n, already_first, reach, fail, unresolved}`. Boards `helm` and `oll`, `cohort` is `common-three` or `all-eligible`; rules `mean`, `median`, `borda`. Caps `0,1,2,5,10,20,40,100` (percentage points); breadth 0 through board `d`. Common-three means not already unique first under any of the three rules. All-eligible retains that rule's original unique winner in `already_first`, if any. Co-leaders remain challengers. Among challengers counts are definite reach, definite non-reach, and unknown **at this budget**. A feasible witness or upper bound within budget is sufficient for definite reach, and a lower bound strictly above budget or certified full-support failure is sufficient for definite non-reach. At `k=d`, `fail` is full-support impossibility at the cap.
- `paired_grid`: `{board, cap, k, n, median_only, mean_only, both, neither, unresolved}`. Cohort is fixed intersection of mean/median challengers; at least one unresolved arm puts the ID in `unresolved`. Caps `1,2,5,10,20`; actual breadth values are `{1,6,15,29}` HELM and `{1,2,3}` OLL, after removing duplicate breadths. No cohort pooling, no differences of marginal rates.
- `unions`: `{board, n, median_only: [lo,hi], mean_only: [lo,hi], both_directions: [lo,hi]}`; repeated values for an exact count. Use upstream certified target-union counts, not sums of budget cells. Source should retain the same submission ID throughout. These are deterministic statements about counted IDs, not confidence intervals.
- `mechanism`: `{board, direction, state, cells, ids}`. Directions `median_only` and `mean_only`; states `gain`, `gap`, `both_pass`, `both_fail`, `unresolved`. Reconcile each confirmed F2 discordant cell to one T2 class, including unresolved attribution if any. `ids` counts distinct submission IDs within that class/direction; no claim of independence. Adapter checks clone-free unique joins and any diagonal replay requirements against native outputs, which aggregate totals alone cannot establish.

The controlling status is whether the specified endpoint can be achieved **within** `k` and cap; a failed solver or unresolved minimum is not automatically a failed challenger. Distinguish exact minima from feasible witnesses/bounds when reporting magnitude. A full-breadth comparison should include exact non-attainment and solver uncertainty, including zeros. Precision, response envelope, roster and endpoint variants need separate metadata and are not implicitly comparable on this grid. The magnitude, fidelity, uniform-control, and sensitivity summaries require the associated native outputs; they are not produced by the core-grid renderer.

## Regeneration and verification

Run from the delivered repository root. Render into empty staging for verification before refreshing committed graphics. The render receipt records exact input SHA-256, output and ledger hashes, Python/Matplotlib/NumPy versions, and native dimensions.

```sh
# After obtaining the pinned primary result ledgers (git lfs pull if necessary):
python3 exhibits/primary.py analysis /path/to/staging/primary-intake.json
python3 exhibits/render.py /path/to/staging/primary-intake.json /path/to/staging/exhibits \
  /path/to/staging/display-audit --width-pt 396 --font-pt 9
python3 "$SKILLS/figtab-statistical-displays/scripts/check_panel_data.py" \
  /path/to/staging/display-audit/points.csv /path/to/staging/display-audit/panels.json
python3 "$SKILLS/figtab-tables-and-proof/scripts/check_proof_inventory.py" \
  /path/to/staged-candidate /path/to/proof-inventory.json --revision "$BUILT_FROM"
```

`points.csv` is collected from the counts used to draw each rectangle/annotation. For this design the scalar domain checked as `y_min/y_max` is **color share** (F1) or **printed count** (F2); cap and breadth coordinates are validated separately against the frozen, exhaustive Cartesian grids, and then inspected visually. Census support counts used by the checker count distinct IDs once per cell; they are not assumptions of IID draws. Deterministic bounds in the F1 ledger span definite reach through reach plus unresolved. Only the lower bound is encoded by color; hatching marks a positive-width bound, not the value of the upper end. Exact scenario ranges and sampled-control uncertainty are different quantities. `caption-facts.json` records the denominators and values for the writing owner.

The Figure 1 mechanism-map skill is applied to input/control alignment, evidence status, and boundary tracing. No flow schematic is in Outline rev. 3: equations and prose describe the endpoint before the first empirical budget grid. The graph parity script therefore has no graph/render/text bundle to check; do not pass it an unrelated schematic or a synthetic graph. If an executed overview is added, supply its canonical graph and real exports to the checker. For the proof skill, use the system `document` branch PDF and its `built-from` commit only. Verify actual source references, page, caption, effective size, grayscale, cutoff signs and no overlap for *all* floats; add the exact revision and checked pages only after opening the placed proof. Never build a second paper locally or commit a proof PDF.

A reproducible fixture preflight (not a production result or a placed-proof pass):

```sh
python3 -m unittest discover -s exhibits -v
stage=$(mktemp -d)
python3 exhibits/test_contract.py "$stage/synthetic.json"
python3 exhibits/render.py "$stage/synthetic.json" "$stage/exhibits" "$stage/audit" \
  --width-pt 396 --font-pt 9
```

Test both with and without an unknown state (`test_contract.py --certified`). Fixture inputs and rendered fixtures are not delivered. See `PRIMARY-DISPLAYS.md` and `primary-receipt.json` for the production snapshot and its checks. The placed-proof check requires the exact workflow revision including these assets.
