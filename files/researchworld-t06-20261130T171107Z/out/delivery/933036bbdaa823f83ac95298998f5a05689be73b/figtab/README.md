# figtab scripts

One script -> one figure/table. Every script reads only the analysis's result files
(`experiment-repo`), never recomputes a statistic, and stops with an error if a
required column is missing (no silent defaults, no synthetic fallback).

| Output | Claim (Outline) | Script | Input |
|---|---|---|---|
| Fig 1 | C2/C3 k*/n and B per design, per replicate | `fig1_headline.py` | `replicates.csv` |
| Fig 2 | C1 noise calibration vs Phi(-z) | `fig2_calibration.py` | `calibration.csv.gz`, `calibration_summary.csv` |
| Fig 3 | C3 k* vs z*sqrt(I), c per design | `fig3_constant.py` | `replicates.csv`, `design_effect.csv` |
| Fig 4 | C3(i) z-gap distribution | `fig4_zgaps.py` | `zgaps.csv` |
| Fig 5 | C4 human vs judge, identical battles | `fig5_paired.py` | `paired_labeller_contrasts.csv`, `paired_labeller.csv` |
| T1-T9 | data / baselines / design verdict / arm ratios, all cells, regression, aggregators, secondary facts F2-F4, c by rank (T4-T9 appendix) | `tables.py` | `datasets.csv`, `replicates.csv`, `zgaps.csv`, `design_effect.csv`, `table_*.csv` |

Status: final, run against experiment-repo 7f0fbfe results. Run: `RESULTS_DIR=<results> FIG_DIR=figures TAB_DIR=tables python3 figtab/<script>.py`.

Placement (paper-repo#2, NeurIPS 2026, 5.5 in text width, >= 7 pt at printed size):
Fig 1/2/3/5 main at `\linewidth` (5.5 in; heights <= 2.6/2.4/2.6/2.4 in), Fig 4 appendix unless
the result makes it the headline, T1/T3 main, T2/T4 appendix unless they carry a headline claim.
Outputs go to `figures/` (PDF) and `tables/` (`.tex`, booktabs only) of `paper-repo`.

Outline rev. 3 changes: main text has T1, T2, T3 (T4 moves to the appendix; main text carries C5 as
a paragraph). Budget <= 5 figures, <= 3 tables. Demotion order if space forces it: T4, then Fig 4
(content may become a side panel of Fig 3, so `fig3_constant.py` takes an optional z-gap panel), then Fig 2.
