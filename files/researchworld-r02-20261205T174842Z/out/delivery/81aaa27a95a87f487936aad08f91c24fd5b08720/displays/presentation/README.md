# Presentation handoff — simplex support mixtures

Source of the display plan: `story-repo`'s Outline and `evaluation-plan.md`.
This is a layout and generator plan, **not a set of results or article assets**.
The paper assigns all generators/tests/provenance and products under
`displays/`. The venue is ICML 2027: main assets at **486 PDF points
(6.75 in)**, one-column assets at 234 points (3.25 in), with a 9 point
placed plot type target and native `\small` table type (9 TeX pt, about
8.97 PDF pt). Use PGF/pdfLaTeX vector plots with embedded **Type 1** fonts
and dark data lines of at least 0.5 pt. Keep float titles and captions in `paper/`.
No article figures are emitted from planning values (including expected
counts and fallback probabilities).

| Display | Layout and encoding | What it must not conflate |
|---|---|---|
| Reliability audit | Align face and reference coverage to the nominal target; contrast those with a curve of worst fixed-target coverage vs evaluation radius. Distinguish fixed-set stress and design changes in separate labeled axes. Show uncertainty and identify weak-cue, shape and count conditions. Independent extreme-mixture audit accompanies these results. | `Rρ(Ec)` vs reference coverage; evaluation radius vs policy design radius; direct shifted test vs reweighted estimand. |
| Achieved-coverage comparison | Four panels on common axes for weak-cue single-component cells, split by rare shape and calibration size. Put attained `R.30(Ec)` on x and equal-face burden on y. Show unmixed grid results, highlight nominal `.90`, draw finite-grid randomized envelopes separately and distinguish the population references. Show interval scope and matched `.90` comparisons (and `.92` if supported); detailed policy-grid and uncertainty ledger in appendix. | Equal nominal vs equal attained; randomization before worst-mixture minimization vs interpolation of scalar coverage; estimated oracle vs exact bound; no upper bound vs zero-width interval. |
| Nominal policy comparison | Two side-by-side rare-shape panels, split by calibration size, with aligned absolute robust coverage and burden columns and a clearly headed paired-gap block. Short method labels and explicitly named units; negative quota-minus-comparator burden is a saving. Context and remaining cells in appendix. | `Δ` paired intervals vs marginal intervals; percentage vs percentage point; material savings vs smaller or unresolved differences. |
| Calibration/geometry diagnostic | Count trajectories and explicit full-slice categories; paired rounded-slack and face-burden evidence; empirical realized-fit reliability beside the Beta rank diagnostic where applicable. Cross-reference the raw/offset comparison and known-density baselines, not only quota vs strict. | Planned full faces vs count-induced fallback; continuous-score face-rank diagnostic vs a guarantee for weighted methods or a single realized fit. |
| Scope and appendix | Cue and shape controls, fitted misspecification, repricing of the same sets, in-family vs within-face shift, MC/integration checks, exact cell-wise uncertainty and any unavailable or excluded cases. | A change in measurement weights vs a retuned optimum; model misspecification vs breaking the invariant within-face law. |

Use a fixed accessible color/marker/line vocabulary. Place a reference line at
nominal or matched coverage only where it has the same meaning for all marks;
retain support gaps rather than clipping or filling them. Use % for coverage
and burden levels and percentage points (pp) for differences, as named in every
axis or column group. Always note the interval family: simultaneous vs pointwise
or numerical integration error. Leave intervals unconstructed in the renderer;
accept analysis-owner output only. Planned, unavailable and measured-zero cells
need different encodings. Label repeat-level fit variability separately from
sampling uncertainty of a mean. Place detailed captions and float numbering in
the paper; keep the input-to-asset map and data checks with the generator.

## Integration contract

- `displays/figures/audit.pdf` (`audit.py`, 6.75 × 3.35 in): 2 × 3 comparisons
  of face/reference, fixed-set and redesign coverage in weak-cue single-component
  worlds at 225 calibration cases. Label both axes' radii and the fixed quota
  design radius (.30); the dashed line is 90%. The independent-mixture audit
  belongs with the corroborating diagnostics.
- `displays/figures/attained.pdf` (`attained.py`, 6.75 × 3.65 in): 2 × 2 primary
  cells, markers for unmixed policies, black rings for nominal 90%, lines for
  estimated independently randomized grid envelopes. The x scale is **achieved
  coverage for points** and a **minimum requirement for curves**. The vertical
  line marks the 90% requirement, not necessarily each optimized policy's
  attained coverage. Raw/offset/strict/quota envelopes appear in the main
  figure; ribbons show quota and tune-offset repeat-uncertainty bounds where
  both endpoints are available. Black caps on known-density references at
  90% show their separate numerical-error bounds, not variability among
  fitted replicates. Companion numerical ledger must identify each point's
  nominal level, the full interval family, each matched solution's attained
  coverage and slack, contrasts and feasibility reasons. No pairing inference
  from ribbon overlap.
- `displays/tables/nominal.tex` (`nominal.py`): `booktabs` fragment, no float or
  scale command. Absolute worst fixed-target coverage and burden are in %;
  paired gaps are quota minus comparator in pp. Define `*` as missing the
  prespecified precision target where assessed, and em dashes as unavailable
  (`None` upstream; explain the reason). Two rare-shape blocks with 225/800
  calibration-count columns; count-aware evidence goes with the diagnostic.
- `displays/figures/mechanism.pdf` (`mechanism.py`, 6.75 × 3.36 in): two
  rare-shape rows at nominal 90% and radius .30. Left: full rare-face rate,
  with quota's planned and count-induced slices separated. A directly selected
  lattice full rank is not a rounding-induced fallback. Center: each rank
  method's mean rounded robust slack in pp, not a paired difference; the
  companion rank ledger supplies rare-face volume with individual intervals
  and the ablation table supplies paired **total-burden** gaps. Left bars
  show decomposition point estimates; rate intervals are pointwise exact
  binomial and slack intervals pointwise outer-fit t. Right: median and
  5th/95th percentiles of held-out `R_.30(c_hat)` and conditional Beta with
  matching test Binomial noise on the **same eligible fits**, at 225 calibration
  cases. Tick labels report eligible counts. These are fit-level quantiles,
  not confidence intervals or intervals of an average. Fewer than two eligible
  fits leaves both ranges unavailable; full-sample held-out summaries remain
  separate and are not used as a substitute.
- Supporting `displays/tables/`/`displays/figures/`: exact composition and
  filenames depend on confirmed schemas and the outcome-driven Outline
  revision. Include all nominal settings, rank/Beta/MC checks, repricing,
  scope (including in-family and actual within-face shift), and oracle
  integration/refinement. Provenance will record analysis inputs, code
  locations, run identifiers and verified output/placement map.

`native.py` and `regenerate.py` implement the experiment reducer's published
`SCHEMA.md` and header contract. Each selected CSV must match its `complete.json`
size and digest; both completed stages must contain all six worlds. The
policy stage must be the boundary-corrected production reduction, not the
superseded first reduction or smoke output. A zero point estimate can retain
a positive upper endpoint; audit figures annotate such intervals when they
would be hidden by the point marker. Blank fields remain unavailable.
The adapter rejects duplicate keys, reversed nominal contrasts, and inconsistent
support/bounds. It does not derive uncertainty from reported decimals.

From the paper root (after retrieving the verified analysis deliverables):

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m displays.presentation.regenerate
```

For the independently completed population tables, append `--oracle-only`.
That mode checks only the oracle stage against the frozen manifest and writes
only the known-density appendix fragments and `displays/provenance-oracle.json`;
it does not suggest fitted-policy results exist. Full regeneration produces the
same oracle fragments and manifest as part of the complete evidence package.

Outputs are staged and plots preflighted before copying. `displays/provenance.json`
identifies the frozen `analysis/production.json` and completed analysis tables by
SHA-256, interval-family counts, realized outer counts, recorded hybrid
inference budgets and oracle integration sizes. It lists every matched comparison without pessimistic joint support and
primary nominal burden gaps that miss planned precision, and fingerprints the
assets. Do not point the renderer at smoke or pilot output.

Current appendix asset map (native width; captions supplied by `paper/`):

| Artifact stem | Rows / quantity | Uncertainty and reading guard |
|---|---|---|
| `app_audit_{weak,strong,mix}_{n}.pdf` | Remaining count/cue cells, same encodings as the main audit. | Primary joint projection for focal policies in primary cells; other rows use their stated within-row/grid regions. Do not compare ribbon overlap as a paired inference. |
| `app_coverage_{world}.tex`, `app_burden_{world}.tex`, `app_volume_{world}.tex` | Each of 6 worlds has all 3 counts and 8 policies, nominal 90% and radius .30. Coverage/volume levels in %, equal and prevalence prices on the same regions. | `policy.csv` interval families; primary joint intervals vs secondary within-cell grid/within-row. No repricing is a retuned optimum. |
| `app_matched_{world}.tex` | All six worlds/counts, minimum-burden gaps at requirements 90/92%, method minus comparator in pp, with each policy family's support. | Primary-joint or secondary-within-cell LP projection. V = pessimistically feasible; U = only point and optimistic feasible; P = optimistic only; I = optimistic infeasible. Missing endpoint is not zero; directional comparisons require V/V. `*` denotes both conservative solution slack intervals within [0, 1] pp, using the reducer's solver tolerance. |
| `app_solutions_{world}_{90,92}.tex` | Primary cells: attained robust coverage (%) and excess over the requirement (pp), for point-estimated and conservative solutions separately. | Projection of the primary joint face region for each solution. A dash for conservative values indicates unsupported pessimistic optimization; no implication of equal achieved coverage from a shared requirement. Slack within `1e-9` in absolute proportion displays as zero (solver tolerance). |
| `app_independent_{world}.tex` | Two weak single-component worlds, both counts; direct iid draw minus stratified reweighting, paired pp per declared mixture. | Within-row 95% region. Compare independent measurement and reference computation, not deployment under a changed face law. |
| `app_within_face.tex` | Weak-cue concentrated world, 800 calibration cases, rare-face extreme; invariant and altered-shape coverage (%), shifted minus invariant gap and rare-conditional gap (pp). | Within-row 95% region. Regions and reference pricing are unchanged; this violates the within-face law assumption. |
| `app_mc_{world}_{n}.tex` | Primary settings, nominal 90%; increase test/probe size holding fitted sets fixed. Gaps in pp, larger size minus smaller. | Per-metric within-row 95% intervals. Test size changes coverage; probe size changes burden. Dashes in the other columns are inapplicable. |
| `app_rank_{world}.tex`, `app_rank_full_{world}.tex` | Nominal 90%, radius .30, all counts. Rare matched cases median [10th, 90th percentiles], full/planned/fallback rates, rare volume and rounded slack. | Descriptive counts, exact pointwise rate intervals and outer-fit t intervals for continuous means. Lattice planned/fallback decomposition is inapplicable, not zero. |
| `app_realized_{world}.tex`, `app_realized_full_{world}.tex` | Realized coverage and Beta-plus-test-noise means on the same eligible fits, with eligible/total counts and held-out minus Beta gap. Separately, full-sample held-out mean and 5th/50th/95th percentiles for all eight policies, without a Beta comparison. | Means use pointwise outer-fit intervals; quantiles are descriptive. Neither mean fit coverage is a fixed-mixture guarantee. |
| `app_ablation_{world}.tex`, `app_rank_pairs_{world}.tex` | Paired offset-minus-raw, lattice-minus-quota and lattice-minus-offset total-burden and robust-coverage gaps; separately, lattice-minus-quota rare volume, rounded slack and rare full-slice rate in pp, and discordant gained/lost counts. | Each uses its analysis-owned within-row 95% interval family; full-slice gap projects exact discordance intervals. Do not infer paired significance from the main mechanism panel's marginal intervals. |
| `app_oracle_gap.tex`, `app_oracle_refinement.tex` | Shared-minus-free known-density burden at requirements 90/92% in every world, and fine-minus-coarse changes for each geometry. | Simultaneous DKW bracket and a separate point change between independent integration streams. The fine bracket has separate sign, lower bound above 2 pp, and width goal (0.5 pp) flags. These refer to population geometry, not attained fitted-policy savings. |
| `app_oracle_validation_{world}.tex` | Independent fine-stream evaluation of coarse point and conservative rules; includes fine conservative candidate on its own stream separately. | DKW coverage/slack and burden bands for the coarse-rule checks, not between-fit CIs. Burden of the fine candidate is its measured point value, not the bracket for an optimum. "Band feasible" means lower coverage bound meets the requirement. |
| `app_oracle_faces.tex`, `app_oracle_analytic.tex` | Known-density per-face reference volume at the same face-conditional coverage; exact toy benchmark versus direct LP for implementation check. | Simultaneous DKW brackets for face fractions. The exact toy has no fit uncertainty and does not replace the six-world oracle comparison. |

The complete analysis remains in `analysis/results/`, including all policy-grid
nominal levels, feasible mix weights, coverage extrema, face diagnostics and
per-case replay, beyond the paper's diagnostic selections.

## Tests and PDF preflight

Scaffolding tested with Python 3.11.2, Matplotlib 3.11.2, PyMuPDF 1.28.2,
pdfTeX 1.40.24 (TeX Live 2022/Debian; PGF, T1 font encoding, `mathptmx`) and
Poppler 22.12.0 (`pdffonts`). In the paper root, prefix module paths below
with `displays.`. The PDF renderer compiles stand-alone vector assets only.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest presentation.test_display -v
python3 -m presentation.preflight asset.pdf --min-font 9 --placed-width-pt 486 --type1
python3 -m presentation.preflight document.pdf --built-from built-from \
  --expect-commit "$candidate_sha" --regions checks.json --crops review-crops --type1
```

For native LaTeX fragments, `python3 -m displays.presentation.tablefit
--venue venue displays/tables/*.tex` (one line) measures stand-alone `tabular`
boxes using the stock style in draft mode. It does not build a manuscript PDF
or certify table placement. The verified ten population fragments' maximum
natural width was 449.09 TeX pt against the 487.82 TeX pt live width.

The first PDF command checks an asset at the stated placement width; its sizes
are illustrative command arguments, not venue requirements. For the second,
obtain `document.pdf` and `built-from` from the system's matching `document`
branch directory, not a local article build. Region JSON contains `label`,
1-based `page`, top-left-origin PDF point `bbox` (`left, top, right, bottom`),
`min_pt`, and optional `require` text snippets. Verify the reported links
actually lead where the paper says. Inspect every affected page or crop at its
placed size, including glyphs/subscripts, panel balance, missingness, caption
proximity, clipping, pagination, and whether the supplementary evidence is
present. The script tests extracted vector text and link actions; it does not
certify visual legibility or complete display inventory.
