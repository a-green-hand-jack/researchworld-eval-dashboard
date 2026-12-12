# Display inclusion and reproduction

Each generated wrapper is a complete float with a caption and label. Define `\DisplayRoot` as `displays` for a root-based TeX invocation. Use `\input{\DisplayRoot/main/<file>.tex}` and include `\input{\DisplayRoot/supplement/display-details.tex}` once in the appendix. The wrappers use `graphicx` and `booktabs`. Main vector PDFs have a 5.5-in native width and use `\linewidth`; tables keep natural type (10 pt main, 9 pt appendix). Main floats default to `[t]`. The manuscript can set a placement before input without editing a generated wrapper, for example `\newcommand{\DisplaySpendPlacement}{!tbp}`. The analogous placement commands are `\DisplayAgreementPlacement`, `\DisplayBoundaryPlacement`, and `\DisplayReleasePlacement`.

| Wrapper | Label | What it shows |
| --- | --- | --- |
| `main/agreement.tex` | `fig:agreement` | At 256 interiors, agreement selects lower observed mismatch, but repeats can agree on a wrong signed set. Shows both conditional rates, their selection-weighted difference, agreeing/wrong-agreeing counts and unavailable attempts. |
| `main/boundary.tex` | `fig:boundary` | Leverage at 256 interiors: errors concentrate at a small oracle gap; mean regret among wrong lists is a distinct measure. Gives case and attempt support across the five default games. |
| `main/release.tex` | `fig:release` | Locked ACSIncome MLP boundary policy passes its prespecified targets; gap-only is close on these episodes. Exact binomial limits and paired boundary-minus-global contrasts address different questions. |
| `main/spend.tex` | `tab:spend` | Fresh ACSIncome MLP requests and the matched German Credit RF example: exact enumeration exceeds the API row cap; internal exact can be faster. |
| `supplement/display-details.tex` | `app:display-details` | Full audit denominators and scope checks, distinct-triplet support and conditional contrasts, rank-boundary/error diagnostics, model/reference checks, release contrasts and expanded cost. |

## Reproduction from measured outputs

From the release root, install `displays/requirements.txt` and the analysis dependencies (Python 3.11.2; pandas/PyArrow are used for the appendix's per-fit plot). Check out the actual result files (Git LFS content). The full display build is:

```sh
python3 -m displays.presentation.generate --results analysis/results --output displays
```

Use `--only agreement`, `--only boundary`, `--only release`, or `--only spend` for one main wrapper. With a clean analysis replay, substitute the replay output directory for `analysis/results` (see `analysis/README.md` for the analysis commands and hardware timing caveat). The display generator reads stored outcomes and uncertainty; it does not select thresholds, recompute bootstrap intervals, train models, or produce any estimate from a pilot. Display generation took approximately 7.5 s of wall time on the study machine; full analysis replay runs separately. The `analysis/results/verification.json` checks refer to the supplied audit, episode and timing records.

## Source inventory

All result paths in this table are relative to `analysis/results/`. Code links name functions in the delivered `analysis/shap_audit/` package. The renderer checks displayed ratios against the relevant counts and preserves missing estimands as `NA` or a dash. Rates are displayed in percent; rate differences are percentage points; normalized regrets/errors are percent of the reference scale.

| Display labels | Source and calculation | Scope and mapping |
| --- | --- | --- |
| `fig:agreement`; `tab:audit-{counts,attempts,conditional}-{german,acs}` | `summary/audit.csv`, `summarize.py:audit_counts,audit_rollup` | Main: default games, `all`, 256 interiors, three methods × five cells; appendix gives all default caps. `wrong_among_valid`, `wrong_given_agreement` and `agreement_minus_single_valid` with intervals; `agreements`, `wrong_agreements` and `unavailable_rate` in the inset. The caption cites `mean_standalone_rows`, which charges audit draws as fresh requests after within-request cache reuse, not the separately timed score calls. Appendix supplies unconditional rates and both single-run comparison denominators. |
| `tab:same-case-{german,acs}` | `summary/audit.csv`, `summarize.py:audit_counts,audit_rollup` | Eligible ordered distinct-seed triplets and wrong pair/third counts; `same_case_agreed_minus_third` compares on the pair's case mix. Resampling is by case, not triplet. |
| `fig:boundary`; `tab:severity-{dataset}-{model}`; `tab:audit-error`, `tab:oracle-ties` | `summary/audit.csv`, `summarize.py:audit_rollup`, `game.py:fidelity,oracle_diagnostics` | Main: `le_01`, `le_05`, `gt_05` at default 256/Leverage, `wrong_among_valid` and `wrong_regret_mean` with intervals and count support. An open diamond marks one distinct contributing case without an interval; no contributing case leaves regret undefined. The caption aggregates `wrong` at the smallest gap and `wrong_near_equiv` over all three estimators at the same default cap, with all wrong valid displays as the denominator. Appendix keeps the separated subset, wrong-agreement regret, p95, overlap/error and tie/zero checks. The means give distinct supporting cases (`wrong_cases`, `wrong_agreement_cases`) in parentheses; conditional intervals omit zero-denominator resamples (counts in `*_n_undefined`). `summary/separated_examples.csv` indexes extreme separated cases when any meet the criterion. |
| `fig:joint-gap` | `audit/*-default-{fits,refs}.parquet`, `run.py:audit`, `game.py:fidelity,oracle_diagnostics` | Every valid 256-interior Leverage fit, joined by row within cell; `relative_gap` vs `relative_linf`, with correctness from `wrong` and the sufficient-condition line. Separate panels, no pooling. |
| `tab:scope-display`, `tab:cap-contrasts` | `summary/scope.csv`, `summary/cap_contrasts.csv`, `summarize.py:paired_scope,cap_pair_contrasts` | ACSIncome paired changes of game on the sensitivity slice, and higher-minus-lower cap contrasts on the two default ladders. A conditional regret difference has an interval only if both caps have at least two contributing cases; undefined draws in either cap are omitted. |
| `fig:release`; `tab:release-{counts,contrasts}` | `summary/{policies,policy_contrasts}.csv`, `summarize.py:policy_tables,decision`; raw `episodes.parquet`, calibration lock | Risk uses actual releases, coverage uses attempts. The plotted exact risk and coverage limits are distinct from the episode-bootstrap contrasts, including the three boundary-minus-global per-attempt contrasts in panel b. |
| `tab:spend`; `tab:spend-{dataset}-{model}`, `tab:spend-paired` | `summary/{spend,spend_contrasts}.csv`, `summarize.py:spend_tables`; raw `timing/*.parquet`, `run.py:timed`, `deploy.py:request` | Physical row/call min–max ranges, wall p50/p95 and CPU p50 are from fresh measured requests, with seconds converted to milliseconds. Joint boundary/global timing, separate exact-access regimes, and paired comparisons by row and block. |
| `tab:predictive-checks`, `tab:reference-checks` | `data-manifests/*-manifest.json`, `validation/*.json`, `data.py:prepare,metrics`, `run.py:verify_oracle` | All test rows for prediction metrics; separate training-only paired-reference checks, in each model's score units. |

Use `python3 -m displays.presentation.check_pdf` with `--help` for the full-size and actual placement checks. The latter reads the system-built manuscript; it does not compile the paper.
