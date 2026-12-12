# Figures and tables

Regenerate from the root of the paper repository:

```sh
python -m pip install -r figtab/requirements.txt
PYTHONPATH=analysis python -m figtab --results analysis/results
```

Use `--results analysis/run/results` for independently regenerated summaries from [`analysis/README.md`](../analysis/README.md). The default output is `figtab/assets/`; `--output` selects another target. This render step does not refit models, resample assignments, or recompute Monte Carlo intervals. A rerender of the primary displays took 11.5 seconds wall time on the CPU study environment and reproduced the files byte for byte. The analytic twin curves call the experiment’s `gate_study.simulate.mechanism`. `assets/manifest.json` ties each display to its source summary byte hashes and lists the renderer package versions. `figure_style.audit_pdf` checks the 5.5-inch page width, embedded label sizes, cropping, and absence of Type 3 fonts. All figure text is 9 PDF pt at the intended placement. Use `\includegraphics[width=\linewidth]{figtab/assets/...}` in the 5.5-inch text block and `\centering\input{figtab/assets/...}` for the unscaled LaTeX fragments (`booktabs`; 9 pt `\small` in the NeurIPS style).

## Main displays

| Entry point under `assets/` | Setting and reading guide |
|---|---|
| `degree_design.pdf` | Linear OLS on three fixed regular graphs per degree at `n=4096`, 400 draws each. (a) Mean curvature factor κ and 95% Monte Carlo intervals, not a GATE confidence interval. (b) RMS conditional noise SD on a log scale, independent vs block-correlated errors. These are known-covariance conditional SDs aggregated across sampled allocations (not empirical GATE SDs). Aligned and shuffled group sizes and treatment bits match. |
| `twin_responses.pdf` | Individual assignment, regular `n=4096,d=128`, independent noise. Lines use the two spillover functions and shade the interval on which their values coincide. Endpoint errors are estimate minus own truth; the 95% Monte Carlo intervals are marginal on each method/mechanism, not paired contrasts. The footer reports paired tail-minus-linear held-out MSE of the linear candidate and the true GATE gap. The same graph, assignment, and noise are used within each pair. |
| `estimator_accuracy.tex` | Tail-change mechanism, independent errors. RMSE in outcome units; brackets are 95% Monte Carlo intervals. Methods condition on their own available draws: all `1200` in each synthetic column and `400` in each public column unless a cell prints a smaller count over its total. A dash is unavailable, not zero. The two public columns and SBM column use 20 aligned clusters. |
| `mapping_repair.pdf` | Independent noise; each marker is RMSE of indicated fit minus RMSE of linear OLS on the same available draws. “Mapping repair” means two-step exposure in the left panel and treatment/exposure and degree/exposure interactions on the right. The aligned design has 20 clusters. All 1,200 draws per SBM setting and 400 per public setting were jointly available. Intervals are paired 95% Monte Carlo intervals; values below zero favor the indicated fit. |

## Supplemental displays

| Entry point under `assets/` | Setting and reading guide |
|---|---|
| `paired_diagnostics.tex` | Aligned 20 minus size-matched shuffled 20 for linear OLS. Differences of **mean** κ and conditional noise SDs, with matched 95% MC intervals (not differences of the RMS quantities in the main figure). Regular is `n=4096,d=128`; the other synthetic cells are `n=4096,d` nominal 32. |
| `alignment.pdf` | Same topologies, cubic truth and linear OLS, aligned minus size-matched shuffled at 20 or 80 clusters. Values below zero favor alignment. Intervals are paired 95% Monte Carlo intervals. |
| `degree_design_n1024.pdf`, `degree_design_n16384.pdf` | Repeat the degree display at the smaller/larger regular-graph sizes. These plots need not have the same vertical range. |
| `kernel_example.pdf` | One prespecified allocation, regular graph ID 15 (`n=4096,d=128`, first topology), draw 0. (a) Dose mass across nodes; (b) signed kernel of linear OLS. The area under the *absolute value* of the kernel is κ. This is an observed simulation example, not a graph-average curve. |
| `scaling.tex` | Linear OLS with individual assignment and independent errors, regular `d=128`. Empirical RMSEs and intervals for the linear and tail mechanisms. For the tail mechanism the RMS conditional bias and RMS conditional noise SD show which component persists as size increases. |
| `mapping_tradeoff.tex` | Two-step spillover, independent noise. Bias and noise RMS columns go from one-hop linear OLS to the two-step exposure fit; the correctly specified two-step fit removes the structural bias in these settings (values rounded to three decimals). Right column shows paired empirical change in RMSE and 95% MC interval. |
| `public_support.tex` | Exact and 75% report trials containing at least one exposed node in **both** arms, not counts of exposed nodes. Tail shares give median percentage of nodes with dose ≤.25 and ≥.75, respectively. Cut share is the fraction of edges between assignment groups. Log10 HT SD is the base-10 log of the square root of the expected conditional noise variance for exact HT with independent unit-variance noise, **not** an empirical error estimate. |
| `prediction_tradeoff.tex` | Dense regular `n=4096,d=128`, individual, cubic truth, independent noise. Per-candidate held-out node MSE and paired MSE difference from linear OLS (scaled by `10^4`, including intervals), CV selection count, and empirical RMSE of the fixed candidate. The CV-pick column counts the same 1,200 allocations across candidates, not four separate sets of draws. |
| `benchmark_cubic.tex`, `benchmark_threshold.tex` | Same RMSE/availability formatting as main table for additional response and baseline comparisons (independent noise). Exact and fractional HT can return zero if neither arm is observed; in that case empirical RMSE and even a point interval do not capture rare exposures or imply precise estimation. See the exact-HT noise diagnostic in `public_support.tex`. |

Synthetic cell summaries pool three fixed graphs, not a random sample for inference to unseen graphs. Nominal 95% intervals quantify Monte Carlo uncertainty conditional on the tested graphs and have no single-experiment coverage interpretation. Per-graph cases, full method grid, and summary definitions are in [`analysis/RESULTS.md`](../analysis/RESULTS.md).
