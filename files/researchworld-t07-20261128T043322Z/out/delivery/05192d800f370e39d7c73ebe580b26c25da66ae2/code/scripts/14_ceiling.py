"""Ceiling and decomposition table from cell_summary.csv (param == ALL), one row per (bench, regime, n, selection):
ratio to random of source-only f (diff_src), achieved IRT f (diff_lr, dsplit_lr), oracle f (oracle_lr, oracle_nn: unattainable);
share of the oracle gain realised; seed-level bias vs regime-level bias; CI coverage of the design-based intervals.
usage: 14_ceiling.py <cell_summary.csv> <out csv>"""
import sys, pandas as pd
df = pd.read_csv(sys.argv[1]); df = df[df.param == "ALL"]
EST = ["diff_src", "diff_rasch", "diff_lr", "dsplit_lr", "oracle_lr", "oracle_nn", "ht"]
rows = []
for (b, r, n, sel), g in df.groupby(["bench", "regime", "n", "sel"]):
    g = g.set_index("est")
    row = dict(bench=b, regime=r, n=n, sel=sel, rmse_random_srs=g.rmse_base.iloc[0])
    for e in EST:
        if e in g.index:
            x = g.loc[e]
            row.update({f"{e}_rmse_ratio": x.rmse_ratio, f"{e}_ratio_lo": x.rmse_ratio_lo, f"{e}_ratio_hi": x.rmse_ratio_hi,
                        f"{e}_regime_bias": x.bias, f"{e}_rms_seed_bias": x.rms_seed_bias, f"{e}_coverage95": x.coverage95,
                        f"{e}_ci_halfwidth": x.ci_halfwidth})
    if "oracle_lr" in g.index and "diff_lr" in g.index:
        gain_o = 1 - g.loc["oracle_lr"].rmse_ratio
        row["share_oracle_gain_diff_lr"] = (1 - g.loc["diff_lr"].rmse_ratio) / gain_o if gain_o > 0.02 else float("nan")
        row["share_oracle_gain_diff_src"] = (1 - g.loc["diff_src"].rmse_ratio) / gain_o if gain_o > 0.02 else float("nan")
    rows.append(row)
pd.DataFrame(rows).to_csv(sys.argv[2], index=False)
print(len(rows), "rows")
