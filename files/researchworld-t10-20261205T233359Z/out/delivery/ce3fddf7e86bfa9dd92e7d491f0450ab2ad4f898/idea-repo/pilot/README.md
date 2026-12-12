# Pilot checks behind the idea (not the study)

Two quick headroom checks run on the `ppi-python==0.2.3` example data (full pool treated as the population,
2-fold cross-fitting, no repetition over samples). They decided *where* to look for slack; they are not results of the paper.

- `pilot_mean_calibration_gap.py`: squared Pearson r^2 of (Y, Yhat) versus cross-fitted isotonic eta^2 = 1 - Var(Y - m(Yhat))/Var(Y);
  implied width ratio sqrt((1-eta^2)/(1-r^2)) of the best f-only mean estimator versus PPI++ at N -> infinity.
  Observed ratios 0.988 (gene_expression) ... 1.005 on the nine sets: no headroom for the mean.
- `pilot_quantile_headroom.py`: for quantile levels 0.25..0.9, ratio of residual variances of 1{Y<=t} after the PPI++ control 1{Yhat<=t} versus after
  cross-fitted P(Y<=t | Yhat) (gradient boosting). Observed width ratios 0.62-0.97 on gene_expression, census_income, census_education
  (the q=0.25 gene_expression row is NaN: the PPI++ control is constant there).
Run: `python3 -I pilot/<script>.py` after downloading the data with `ppi_py.datasets.load_dataset('/tmp/pilot/data/', name)`.
