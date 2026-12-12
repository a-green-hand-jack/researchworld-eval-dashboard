# Reproduce the finite-network GATE experiments

All estimated outcomes are synthetic. The public files supply only undirected topology; no real platform intervention, outcomes, or user attributes are used. `validation/LOCK.md` and `plans/confirm.json` record the pre-confirmation estimand, design, margins, independent units, sample sizes, and seed namespaces. Development `validation/pilot.json` is for sizing and QA, not scientific evidence. See `RESULTS.md` for the checked claim handoff and runtime receipt when delivered.

## Setup and public inputs

Tested on Linux x86-64, Python 3.11.2, CPU, with the exact versions in `requirements.txt`. From the delivery root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r analysis/requirements.txt
export PYTHONPATH="$PWD/analysis"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
git lfs pull  # if a Git checkout uses LFS placeholders; release assets must contain payloads
python -m gate_experiment.fixtures
python -m gate_experiment.inference
```

`run --download` fetches both original topology files when absent. Offline, supply exactly the files below in `--data`. Full SHA-256 pins and URLs are enforced by `graphs.get_inputs`; mismatches hard-fail before use. The archives themselves are not redistributed. `get_inputs` requires TLS and no accounts.

| Alias | Download | SHA-256 | Attribution |
|---|---|---|---|
| Stanford3 | [Network Repository Stanford3](https://networkrepository.com/socfb-Stanford3.php), [archive](https://nrvis.com/download/data/socfb/socfb-Stanford3.zip) | `b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d` | Traud, Mucha & Porter (2012); Rossi & Ahmed (2015). Network Repository [policy](https://networkrepository.com/policy.php) states CC BY-SA applies to its data. |
| SNAP | [SNAP ego-Facebook](https://snap.stanford.edu/data/ego-Facebook.html), [edge file](https://snap.stanford.edu/data/facebook_combined.txt.gz) | `125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7` | McAuley & Leskovec (2012). SNAP's dataset page did not specify a license. |

The Stanford3 loader opens `socfb-Stanford3.mtx` (11,586 rows/columns, 568,309 triangular entries); the SNAP loader uses all distinct node IDs present in the 88,234-row edge list (4,039). Both paths binarize/symmetrize, remove self-loops and collapse duplicate edges, then filter zero-degree nodes (retention and hashes in the artifact manifest). Stable ID order resolves all degree ties. Graph-aligned public partitions use NetworkX Louvain with pinned RNG, then BFS chunks of size at most 64 within each community (highest-degree still-unvisited root, tie by node ID; visit adjacent IDs in increasing order). Clustering uses no outcome or assignment. The shuffled arm permutes the labels over nodes while keeping each label's size and sharing its Bernoulli coin with the aligned arm.

## Analysis-only replay (offline; no public inputs)

```sh
python -m gate_experiment.summarize \
  --ledger analysis/results/confirm --out work/rebuilt-summary
python -m gate_experiment.verify \
  --ledger analysis/results/confirm --summary work/rebuilt-summary \
  --pilot-plan analysis/plans/pilot.json --work work/check
```

The verifier checks every consolidated payload's hash, exact frozen key grid, shared wave identifiers, target arithmetic, fallback/HT/overlap invariants and independently recomputes both primary families. When passed `--data work/graphs`, it also rebuilds pinned graphs and re-simulates one replay from every graph × design stratum, selected by a dedicated seeded audit stream, checking all exported fields. Audit code intentionally does not treat repeated graph nodes as independent. Confirmation replay uncertainty is not full estimator inference from a single A/B experiment. No coverage claim is made.

## Full replay (single-thread workers, parallel across graphs)

```sh
python -m gate_experiment.run --plan analysis/plans/confirm.json \
  --data work/graphs --out work/raw-confirm --workers 8 --download
python -m gate_experiment.collect --plan analysis/plans/confirm.json \
  --raw work/raw-confirm --dest work/confirm
python -m gate_experiment.summarize --ledger work/confirm --out work/summary
python -m gate_experiment.verify --ledger work/confirm --summary work/summary \
  --pilot-plan analysis/plans/pilot.json --data work/graphs --work work/check
```

Remove `--download` for offline operation with pinned inputs. At the lock, the forecast was 2.16 CPU hours including a 30% reserve; wall time depends on workers and machine (graph-level tasks, so large public graphs can be the last to finish). Each graph's shard has frozen replay IDs, hashes, schema checks and an atomic promotion receipt. Repeat a command to reuse verified shards or use `--graphs NAME ...` to rerun selected graphs; compatible shards are not repeated. A killed worker may leave `active.lease`; only remove it after confirming the owning process or scheduler job ended, then retry the same plan. Hidden/stale attempt paths are not aggregated. Thread limits are fixed in the CLI. The bundled raw ledger does not include per-replay node vectors; those inputs and every score can be regenerated from the source/phase/seed replay key.

To reproduce the sizing run, substitute `plans/pilot.json` and separate paths `work/raw-pilot`, `work/pilot` (do not use confirmation outcomes for sizing), then `python -m gate_experiment.pilot --pilot-ledger work/pilot --pilot-out work/pilot-recomputed.json`. Durations and resource usage items will vary across runs; the supplied lock references the original planning receipt rather than requiring timing values to be identical.

## Code map / exact definitions

- `graphs.py`: pinned graph construction, clean node roster, cluster labels, fixed top-degree half, degree bins, independent seed streams. `design.py`: draws one node/cluster assignment, exact log-probability binomial/complement-symmetric weighted-binomial convolution conditional on own label for fractional exposure, tail activation and overlap, and analytic bounds. Fractional treatment exposure requires `Z_i=1` and `k_i>=ceil(3d_i/4)`; control requires `Z_i=0` and `k_i<=d_i-ceil(3d_i/4)`. Flipping every assignment interchanges these two events, so they have equal marginal probabilities; they do not exhaust all assignments. Full exposure includes own assignment and all neighboring labels; HT divides signed event weights by n even when there is no event. Exact weight logs are stored in graph summaries; observed contributions, including rare draws, are scored untrimmed. q=.75 normalization targets the global contrast as an estimator, but the threshold exposure means need not equal endpoint means. q=1 Hájek is separate.
- `estimators.fixed_fits`: thin-SVD endpoint OLS (retain singular values greater than `1e-12*s_max`; require relative contrast span residual ≤ `1e-8`), raw means, full HT, Hájek q=1 and .75. The noninteracted cubic and interacted degree-3 LS-Prop are distinct unpenalized fits. The fixed two-step fit uses `[1,Z,2P²Z−1]`; degree-aware uses `[1,Z,s,q*s]`. Unsupported fixed regression uses native affine then native raw, otherwise zero sentinel; unsupported normalizations use raw then zero sentinel. A zero-event HT estimate is zero and *native*. Validation controls have the same admissible graph/wave inputs, but are prespecified to help interpret a known simulated mechanism; do not treat their availability as proof of general deployment performance.
- `estimators.PredictionCV`: within-wave deterministic 5-fold node prediction CV over 16 `(basis, alpha)` candidates, pooled held-fold MSE, first declared candidate wins numerical exact ties. Includes ridge affine, interacted degree-three LS-Prop basis, interacted polynomial + two-step and degree features, and genuine roughness-penalized cubic regression splines (`e,e²,e³,(e-k)_+³`, knots k=1/6,…,5/6; own treatment and its spline interactions; with/without two-step/degree). Penalty uses exact integrated squared second derivative for each spline block plus `.001` ridge within that block, standard ridge on other non-intercept features, and zero intercept penalty; objective `mean((Y−Xβ)^2)+alpha β'Pβ`. After selection refit on all nodes in the one wave. This is a restricted, reproducible competitor rather than the exact GAM/ReFeX-LASSO implementation of prior work. Node folds score sampled-design prediction and are not independent graph experiments or validation at the counterfactual endpoints. Every trial logs the full menu of CV MSEs and the selected candidate, not just the winner.
- `simulation.scenarios/replay/score_fixed`: generate a single observed wave per mechanism and contrast known simulation means at the two global assignments in the scorer only. Independent standard normal noise reused across mechanisms and within graph across designs; correlated stress uses independent ξ,η with residual `√.5 ξ+√.5 D^(−1/2)Aη` and unit marginal variance. Summarize `b_z=w'μ(z)−τ`, `w'Σw`, and `b_z²+w'Σw` only for outcome-independent linear inference rules. `curvature` retains GATE exactly 1; native nested ratio uses all cases with estimable, full-rank affine and cubic. Non-native cases are kept in operational risk with the actual fallback. On public native pooled affine cases, signed degree-bin sums of `w_i s_i/2`, population shares, squared endpoint weights and signed per-bin pooling-bias contributions are distinct fields.
- `inference.py` and `summarize.py`: equal fixed-graph weights; distinct replay IDs independent within graph, paired same-graph designs and methods; no across-graph density pairing. `.975` simultaneous families use Bonferroni marginal intervals; density uses stratified Satterthwaite t, overlap uses weighted Hoeffding (pointwise alternatives for descriptive panels). Risk excludes actual-node inferential CI claims; no wins selected by confirmation. `verify.independent_primary` checks the claimed family point estimates and intervals from source ledger sums, not from graph table averages found by discovery.

## Result schema for figures, paper and review

`results/confirm` is a portable artifact with one `manifest.json` pinning all scientific payloads, graph hashes, node/edge counts, timings and complete shard receipts. Rows in `ledger/<graph>/*.parquet` are keyed by `graph, design, replay` plus `dgp, method` (`loss`), `dgp` (`cv`), `pair` (`tail`), or `g, sigma` (`curve`). `support` is one row per assignment/design. `wave_sha256` identifies the exact Z, Y and CV-fold IDs shared by all methods for each scenario. `replay` denotes an assignment/noise block within a fixed graph; same numeric IDs across different graphs do not denote pairing.

`results/summary` uses panel keys `dispersed_08`, `dispersed_16`, `dispersed_32`, `dispersed_48`, `assortative_08`, `assortative_48`, `stanford3`, `snap`. `scope=panel` averages fixed graph strata equally; `scope=graph` retains each stratum. Some panel and graph keys coincide on public data, so select the scope explicitly. `cohort=all` includes all offered replays and prescribed fallback; `common_native` requires raw, affine, cubic, LS-Prop, CV, full HT and fractional Hájek to be native; q=1 normalization and validation controls do not determine this mask. `pair_native` is method vs affine native intersection. Empty masks have zero denominators and no estimates. Nonempty common-native graphs are weighted equally, not by how often they succeed. A conditionally eligible replay has not become a separate policy evaluation.

| Table source (`.csv`) | Content |
|---|---|
| `density_primary` | Protected `.975` intervals, **A minus B** sign given by method columns; integrated and realized paired differences, margin and decision. |
| `density_calibration` | Signed realized squared error minus noise-integrated loss, paired within each replay for each fixed fit (`kind=single_method`) and for the oriented primary method difference (`kind=oriented_contrast`). Pointwise `.95` diagnostic intervals, not a new decision. |
| `design_interaction` | For `assortative_48`, cubic truth, all cases, the integrated `(affine−cubic)_aligned−(affine−cubic)_shuffled` interaction using all four terms within graph/replay, and its pointwise `.95` interval. Positive means alignment increases cubic's relative advantage, not that cubic wins. |
| `accuracy` | Operational/common-native RMSE, bias, SD, interval fields, absolute tails, HT floor logs, rank and native/fallback counts; expected MSE split into conditional squared bias and noise for fixed weights. `bias_estimate` is realized signed bias; `mean_conditional_bias` is integrated over noise at each assignment. For `method=full_ht`, interval fields are audit-only diagnostics (see below). |
| `method_contrasts`, `design_contrasts` | A minus B difference of squared loss, RMSE (delta MC interval), and integrated loss (fixed-weight arms only), with same-wave/same-design pairing or separate independent topology strata. |
| `threshold`, `curvature` | `ratio_estimate` = native `sqrt(mean(B)/mean(A))` with `ratio_n` denominator, and all-case affine−cubic grid with absolute integrated risks and realized comparisons. |
| `support`, `support_contrasts`, `degree_bins`, `covariance_stress` | Exposure summaries, paired alignment differences, exact IPW rarity, threshold/fallback diagnostics, signed and squared-weight shares, and true covariance vs iid attribution with the same assignment. |
| `overlap`, `overlap_contrasts` | Exact conditional overlap averaged over replays, MC intervals, activation counts, Gaussian shift distance in raw rows, and *separate* deterministic union/Jensen floor. Pair keys: pooled, own-arm gated, top-degree half (`high`), equal-gap uniform (`uniform`). `risk_floor_*` and `rmse_floor_*` derive from sampled overlap and gap, not from any fitted method. |
| `cv_selection` | Chosen candidate and penalty counts, and mean sampled-exposure CV MSE. |

For methods other than full HT, the reported intervals quantify Monte Carlo precision on the fixed panels, not uncertainty over public graph samples, experimental subjects, or assignment designs outside the roster. Absolute error tail shares group any ties at the empirical percentile cutoff.

**Full HT (`method=full_ht`, including any contrast involving it).** Treat the point summaries of realized loss, error and integrated loss as summaries of these replays. Do not report the preserved nominal interval fields (e.g. `rmse_lo/hi`, `bias_*`, `mse_*`, and `integrated_mse_*` limits, or corresponding contrast limits) as inferential brackets for repeated-experiment performance. The formula-based endpoints and Monte Carlo SEs are retained only to audit the original calculation. Rare, enormous weights can go unsampled even when every replay has some full exposure, so neither a narrow bracket nor a zero-event draw validates a repeated-risk ranking. This reporting rule applies to all HT rows, including common-/pair-native and stress subsets. Native HT status says the estimator returned its defined value; it does not require full-exposure events. A common-native restriction is not a rare-event correction.

`accuracy.analytic_iid_ht_noise_mse_floor_log10` is instead a deterministic lower bound on repeated-experiment **MSE** under independent unit-variance errors and the full assignment law, in base-10 log squared-outcome units. It is stored only for all-case iid outcomes, not common-native or correlated-noise rows. For the public cubic-truth comparisons, all six nominal full-HT RMSE upper limits are below even the square root of that analytic MSE floor. Compare in log units to avoid overflow. Neither the iid floor nor nominal brackets supply a stress-specific estimate of HT repeated risk.

**Stanford3 concentrated shift.** `overlap.csv`, `scope=panel, panel=stanford3, design=node, pair=high`, field `union_floor` is `0.99997609196977122`. This is the deterministic no-activation lower bound `max(0,1−expected_active)`, not `no_activation_estimate` or a replay interval limit. It sums exact marginal tail probabilities over the 5,793 shifted nodes of the 11,586 retained; it assumes the specified independent fair node assignment, not independence across nodes' exposures. It lower-bounds mean overlap for this pair because no activation makes the two laws coincide. The separate replay denominator is `no_activation_n=overlap_n=2048` with `no_activation_count=2048` observed. The equal-gap contrast with the uniform shift still uses paired observed-data overlaps, not a difference of analytic bounds.
