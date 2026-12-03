"""Review items 1 and 5-6 (idea-repo#7, review 4): how much of the bias collapse (F7, e4) is the degree summary rather than p and the shape.
python3 scripts/analyze_r4b.py  -> results/summary/r4_collapse.csv
Partial R^2 of the harmonic-mean degree given p (and shape): bias_norm ~ p-category [+ cubic in log d_hm]; also within a fixed p the slope of
bias_norm on log d_hm and the exact quadratic-h prediction -a (1-2p)(1-1/d) is not tested here (e2 / F2 carry the projection-formula check)."""
import numpy as np
import pandas as pd

s = pd.read_csv("results/summary/e4.csv")
s = s[(s.est == "REG-L") & s["out.shape"].notna()].copy()
s["ld"] = np.log(s.d_hm)
s["fam"] = s["graph.kind"]


def r2(X, y):
    X = np.column_stack([np.ones(len(y))] + X)
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    return 1 - ((y - X @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum()


rows = []
for shp, d in s.groupby("out.shape"):
    for sub, dd in [("all graphs", d), ("synthetic (ER, SBM, BA, WS)", d[d.fam.isin(["er", "sbm", "ba", "ws"])]), ("real (Stanford3, ego-Facebook)", d[~d.fam.isin(["er", "sbm", "ba", "ws"])])]:
        if len(dd) < 12:
            continue
        y = dd.bias_norm.values
        P = [(dd["design.p"] == v).astype(float).values for v in sorted(dd["design.p"].unique())[1:]]
        ld = dd.ld.values - dd.ld.mean()
        r_p = r2(P, y)
        r_pd = r2(P + [ld, ld ** 2, ld ** 3], y)
        r_d = r2([ld, ld ** 2, ld ** 3], y)
        r_p_ld = r2(P + [ld], y)
        # within p: mean slope of bias_norm on log d_hm
        sl = []
        for p, dp in dd.groupby("design.p"):
            if dp.ld.nunique() > 3:
                sl.append(np.polyfit(dp.ld, dp.bias_norm, 1)[0])
        rows.append(dict(shape=shp, subset=sub, n_cells=len(dd), r2_p_only=r_p, r2_logdhm_only=r_d, r2_p_plus_logdhm=r_p_ld, r2_p_plus_cubic_logdhm=r_pd,
                         partial_r2_dhm_given_p=(r_pd - r_p) / (1 - r_p), slope_bias_per_logd_p0p1=sl[0] if sl else np.nan,
                         slope_bias_per_logd_p0p25=sl[1] if len(sl) > 1 else np.nan, slope_bias_per_logd_p0p5=sl[2] if len(sl) > 2 else np.nan,
                         sd_bias_norm=y.std(), sd_bias_norm_within_p=np.sqrt(np.mean([dp.bias_norm.var() for _, dp in dd.groupby("design.p")]))))
t = pd.DataFrame(rows)
t.to_csv("results/summary/r4_collapse.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 30)
print(t.round(3).T.to_string())
