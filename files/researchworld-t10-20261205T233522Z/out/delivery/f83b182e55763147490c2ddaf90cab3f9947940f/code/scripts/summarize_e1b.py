"""E1b summary (clip scenario, results/e1b_clip.csv -> results/e1b_clip_summary.csv, results/e1b_clip_verdict.csv).
Per (scenario, n, N): measured variance of shipped PPI++ (ppipp_hat: lambda-hat clipped to [0,1], as in ppi_py) and of the
free-lambda oracle (ppipp_oracle), the width ratio free/shipped = sqrt(var_free/var_shipped), the predicted clip gap
(ppipp_clip_oracle - ppipp_oracle, closed form, computed before the run) and its z-score; MC source of randomness = the R
repetitions (SE per row from the paired difference).  Verdict: 99.9% check per predicted row, count expected by chance."""
import numpy as np, pandas as pd
d = pd.read_csv("results/e1b_clip.csv")
key = ["scenario", "n", "N"]
rows = []
for k, g in d.groupby(key):
    g = g.set_index("method")
    free, hat, clipo = g.loc["ppipp_oracle"], g.loc["ppipp_hat"], g.loc["ppipp_clip_oracle"]
    gap_m, gap_p = clipo.diff_vs_free_meas, clipo.diff_vs_free_pred
    rows.append(dict(zip(key, k), R=int(free.R), beta=free.beta, V_f_over_sigma2=free.V_f / free.sigma2, a=free.Vr_over_sigma2,
                     clip_binds=int(free.clip_binds), var_free=free.var_meas, var_shipped=hat.var_meas,
                     var_clip_oracle=clipo.var_meas,
                     width_ratio_free_over_shipped=float(np.sqrt(free.var_meas / hat.var_meas)),
                     gap_meas_clip_oracle=gap_m, gap_pred=gap_p, gap_se=clipo.diff_vs_free_se,
                     gap_z=(gap_m - gap_p) / clipo.diff_vs_free_se if clipo.diff_vs_free_se > 0 else np.nan,
                     gap_shipped_meas=hat.diff_vs_free_meas, gap_shipped_se=hat.diff_vs_free_se,
                     rel_gap_pred=gap_p / free.var_meas, rel_gap_shipped_meas=hat.diff_vs_free_meas / free.var_meas))
s = pd.DataFrame(rows).sort_values(key)
s.to_csv("results/e1b_clip_summary.csv", index=False)
# all predicted comparisons (every method with a closed-form prediction), 99.9% two-sided
dd = d[d.diff_vs_free_pred.notna() & (d.diff_vs_free_se > 1e-12)].copy()
dd["z"] = (dd.diff_vs_free_meas - dd.diff_vs_free_pred) / dd.diff_vs_free_se
v = dd.groupby("method").agg(cells=("z", "size"), misses=("z", lambda z: int((np.abs(z) > 3.29).sum())), max_abs_z=("z", lambda z: float(np.abs(z).max()))).reset_index()
v["expected_by_chance"] = v.cells * 0.001
v.to_csv("results/e1b_clip_verdict.csv", index=False)
pd.set_option("display.width", 250)
print(s[key + ["clip_binds", "var_free", "var_shipped", "width_ratio_free_over_shipped", "rel_gap_pred", "rel_gap_shipped_meas", "gap_z"]].round(4).to_string())
print(v.to_string())
