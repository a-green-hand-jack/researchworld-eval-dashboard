# Display handoff — frozen analysis snapshot

Analysis `0dc9e1aa34df4132b934966147369b594c658142`; configuration SHA256 `f95203a005b094a93a7aaf8dcc7acabeb3acbcc26946f288d6f9f145ffb8cf21`; display snapshot `sha256:189c84ba0cae2d8122c9ef8a083743ec1540adf370a7cbc1695403f4d466197e`. These are complete outer-study results, not the pilot. Display-specific cell/point maps bind the full-precision rows and identify exact source keys. `caption-facts.json` binds count and support facts. Render values, endpoint notes and captions should not be inferred from rounded cells alone.

## Inclusion map and captions for report

| Literal include/input path | Suggested label or use | Geometry |
|---|---|---|
| `figures/main-workflows.tex` | `tab:workflows`; levels | Center at native 9–10 pt, not scaled |
| `figures/main-primary-effects.tex` | Second tabular under same `tab:workflows`, with a paragraph break; or cite the paired estimates with their exact bounds in the text | Center at native 9–10 pt |
| `figures/practical-tradeoff.pdf` | `fig:practical` | Art 396 × 183 bp, include at full `\linewidth` |
| `figures/matched-mechanism.pdf` | `fig:mechanism`, including embedded panel (c) | Art 396 × 232 bp, include at full `\linewidth` |
| `figures/matched-loss-components.tex` | Tabular equivalent of Fig. 2(c), for accessible lookup, not necessary as a separate float | Ledger `matched-loss-components-cells.json` applies to both |
| `figures/publisher-scores.tex`, `figures/publisher-rank.tex` | `tab:publisher-scores`, `tab:publisher-rank` | One native-size tabular per float |
| `figures/openllm-row-scores.tex`, `figures/openllm-row-rank.tex` | `tab:openllm-row-scores`, `tab:openllm-row-rank` | One native-size tabular per float |
| `figures/helm-row-scores.tex`, `figures/helm-row-rank.tex` | `tab:helm-row-scores`, `tab:helm-row-rank` | One native-size tabular per float; macro subgroups shown before all six tasks |
| `figures/rank-gap.tex` | `tab:rank-gap` | Native-size tabular |
| `figures/publisher-sensitivity.tex` | `tab:publisher-sensitivity` | Native-size tabular |
| `figures/matched-controls.tex` | `tab:matched-controls` | Native-size tabular; readable at 9 pt |

**Table 1.** *Workflow comparison at 50 distinct items per target model, with held-out publishers.* Macro values across seven OpenLLM benchmarks, 2,775 benchmark/model rows and 35 eligible benchmark/fold cells. All rank metrics are defined in every cell-replay for these workflows. Score losses pool target rows within benchmark; ranks average the eligible within-fold losses or correlations within benchmark. Benchmarks count equally. Bias is signed error. The paired AIPW-equation-minus-honest differences use 1,439 complete replay bundles; two 97.5% marginal CIs give the Bonferroni 95% joint statement. The honest workflow has higher MAE and higher pair loss than AIPW equation; the macro pair-loss difference is within the registered ±1 pp band. g-pIRT is also stronger on both loss levels; weighted binary anchors' lower pair loss comes with markedly worse MAE. No separate winner badge on marginal scores.

**Fig. 1.** *Score and rank gains from the honest workflow relative to AIPW equation.* Positive values mean lower loss for the honest workflow; negative values favor AIPW equation. Circles mark the estimates and capped segments immediately below them mark pointwise 95% paired confidence intervals (1,439 complete replay bundles at 50 items; 128 at 20 or 100). Solid line: no change; dotted lines: +0.5 score pp for worthwhile MAE gain and ±1 pair-loss pp for material ranking change. Task rows use 50 items. Every 50-item task favors AIPW by point estimate; MuSR has materially worse pair loss, although the equal-task macro rank effect remains within the predeclared band. Cite the appendix reweighting and rank support tables, not a claim about future publishers.

**Fig. 2.** *Identical-panel contrasts at 50 items on the publisher holdout.* (a,b) Correction only is reuse-half minus honest (same two fitted predictors, different residuals); fitting rule is reuse-all minus reuse-half (both reuse residuals, but change fitting/aggregation); net is reuse-all minus honest. Lower means less loss for reuse in these comparisons. Circles mark estimates, capped segments the pointwise 95% paired confidence intervals from 1,439 independent bundles of the same 35 benchmark/fold cells. Tuned folds used adaptive weight 0.5 in 29/35 and weight 1 in 6/35, none used zero; the adaptive sensitivity forces weight 1 with source-selected penalty. (c) MSE, replay variance and estimated squared design bias on these panels; these are absolute levels, not interval limits. Swapping correction at fixed predictions accounts for most of the matched MSE gap; the reduction in squared bias is smaller than the variance increase. Do not attribute the unmatched Fig. 1 gap to this controlled component.

**Supporting task–budget tables.** Use separate captions naming score MAE or within-fold truth-unequal pair loss and the appropriate cohort (publisher-held-out OpenLLM / metadata-deduplicated row-held-out OpenLLM / within-benchmark HELM row holdout). Columns give absolute losses and the signed paired difference, AIPW equation minus honest, with a 95% paired replay interval. Report 128 replay bundles outside the 50-item publisher comparison, and both development-reused and unpiloted HELM macro rows, not an untouched HELM confirmation. Full per-method levels, with all protected arms, are in `reproduce/results/metrics.csv`; exact query fractions, excursions, and failures are in the geometry, settings, rank-support and attempt ledgers.

**Rank-gap table.** *Pair loss by true score gap under publisher holdout at 50 items.* Counts are truth-unequal pairs per replay bundle and contributing benchmark/fold cells; these pairs are not independent observations. Truth ties (839 pairs per bundle) are excluded symmetrically. Gains and their 95% confidence intervals use 1,439 paired replay bundles. Both methods have high near-tie loss even though their difference in that bin is nearly zero. Near and far normalize on their own support within each fold before macro averaging. Contrast the two effects descriptively; they do not add up to the overall effect or assign its contributions.

**Publisher sensitivity.** *Reweighting fixed-roster prediction comparisons, not refitting.* Columns are AIPW-equation-minus-honest MAE and pair loss and reuse-all-minus-honest MSE on matched panels. Exp-weight percentiles summarize 2,000 composition perturbations (not confidence intervals); deleting largest removes Qwen (13.02% row weight, all 35 rank cells still eligible); inverse occupancy weights do not assign rank pairs equal aggregate publisher weight. The sign persists. Source fits and original panel outcomes are fixed.

**Controls.** *Auxiliary comparisons under publisher holdout at 50 items.* Loss of the first named method minus the second; positive favors the second. 95% paired confidence intervals over 1,439 complete replay bundles. Matched uniform vs stratified selection holds features and settings fixed; retuned comparison instead tunes separately within each design. Both use the same estimator form. The one-direction and two-vs-four-way comparisons are on identical queried unions. Fixed difference and stratified mean have identical ranks by the shared offset, not by having independently passed an equivalence test. Default four-way split, not the forced-adaptive probe.

**Bounded-score sensitivity for adjacent prose.** The additional `readouts.clipped_mae` in `caption-facts.json` is the locked `clip_mae` contrast, not the primary analysis or a new exhibit. Clipping both workflows before scoring yields −0.3184 score pp (95% paired CI [−0.3237, −0.3131]), essentially the same comparison as ordinary MAE; it tests neither clipped ranks nor unbiasedness after clipping.

## Recipe, checks, and proof status

From delivery root (requires hydrated LFS result tables and Matplotlib 3.11.2, Python with csv/json/hashlib):

```sh
python3 figures/build_exhibits.py \
  --results reproduce/results --lock reproduce/design/confirmation.json \
  --manifest reproduce/RESULT_REVISION.json \
  --analysis-revision 0dc9e1aa34df4132b934966147369b594c658142 \
  --out /path/to/empty/display-staging
```

`figures/build_exhibits.py` maps every exhibit to `analyze.py::report` and, for composition, `publisher.py::publisher_reweights`; analysis recipe is `reproduce/scripts/build_analysis.sh WORKER_OUTPUT PINNED_INPUT_DIR EXPORT_DIRECTORY`. Reader verifies input hashes against the manifest and pins every output file in `exhibit-receipt.json`. PDF panels (a,b) consume the checked `*-points.csv`; panel (c) consumes the same rows as `matched-loss-components-cells.json`. No figure or table estimates an unexported scientific quantity.

- Two clean output directories generated from hydrated delivery-root inputs matched byte for byte. All 20 practical and 12 mechanism forest marks pass `check_panel_data.py` with no findings. Decomposition map separately checks MSE equals variance + corrected squared bias; negative values are not clamped.
- Independent arithmetic on `primary_bundle_contrasts.npz` reproduced 95% means and endpoints for primary MAE and pair loss, tuned correction/fitting/net MSE, and forced-adaptive net rank loss. Derived table support checks all 35 cells and the within-panel 1,439 unit counts. Exact values are in keyed ledgers, not informal notes.
- Read both standalone vector figures at native column width and checked labels, signs, whiskers (separated vertically from dots so narrow intervals remain visible), the final two axes and the decomposition. Both PDFs embed CID TrueType. This is not placed-proof approval.
- Flow checker does not apply: no canonical graph, render, or text graph included. Method prose/notation carries the access flow; Figure 2 is matched empirical evidence, not a schematic. The placed-proof inventory check awaits the system `document` PDF containing the exhibits and actual caption placement. Do not use the pre-result smoke proof for this check.
