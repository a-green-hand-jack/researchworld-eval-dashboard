"""Aggregate results/sim/*.parquet into per-cell summary tables (results/tables/cells.csv, claims.csv, slopes.csv)."""
import sys, glob, os, re, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
SIM = sys.argv[1] if len(sys.argv) > 1 else "/work/results/sim"; TAB = sys.argv[2] if len(sys.argv) > 2 else "/work/results/tables"
os.makedirs(TAB, exist_ok=True)
METHODS = ["NAIVE", "SPLIT", "CF5", "OB", "MTV", "MTG", "EB"]
rows = []; claims = []
for f in sorted(glob.glob(f"{SIM}/*.parquet")):
    m = re.match(r"([A-Z]+)(\d+)_n(\d+)\.parquet", os.path.basename(f)); kind, param, n = m.group(1), int(m.group(2)), int(m.group(3))
    d = pd.read_parquet(f); R = len(d); se = lambda x: float(np.std(x, ddof=1) / np.sqrt(len(x)))
    gap = d.R - d.th
    base = dict(kind=kind, param=param, n=n, reps=R, gap=gap.mean(), gap_se=se(gap), R_mean=d.R.mean(), th_mean=d.th.mean(), regret=(d.th_best - d.th).mean(),
                th_c0=d.th_c0.mean(), nvis=d.nvis.mean(),
                gain_hat=(d.R - d.acc_c0).mean(), gain_true=(d.th - d.th_c0).mean(), gain_over=((d.R - d.acc_c0) - (d.th - d.th_c0)).mean(),
                gain_over_se=se((d.R - d.acc_c0) - (d.th - d.th_c0)), gain_cover_neg=((d.th - d.th_c0) <= 0).mean())
    for me in METHODS:
        if f"est_{me}" not in d or d[f"est_{me}"].isna().all(): continue
        ok = d[f"est_{me}"].notna(); dd = d[ok]
        cov = ((dd[f"lo_{me}"] <= dd[f"tgt_{me}"]) & (dd[f"tgt_{me}"] <= dd[f"hi_{me}"])).astype(float)
        err = dd[f"est_{me}"] - dd[f"tgt_{me}"]
        rows.append(dict(base, method=me, nrep=int(ok.sum()), cov=cov.mean(), cov_se=se(cov), width=(dd[f"hi_{me}"] - dd[f"lo_{me}"]).mean(),
                         bias=err.mean(), bias_se=se(err), rmse=float(np.sqrt((err ** 2).mean())), ship=dd[f"ship_{me}"].mean(),
                         ship_diff_vs_naive=(dd[f"ship_{me}"] - dd["ship_NAIVE"]).mean(), ship_diff_se=se(dd[f"ship_{me}"] - dd["ship_NAIVE"])))
    for me in ["NAIVE", "SPLIT", "MTV", "MTG"]:
        cl = d[f"claim_{me}"].astype(float); fc = (d[f"claim_{me}"] & (d.th <= d.th_b)).astype(float)
        claims.append(dict(kind=kind, param=param, n=n, method=me, reps=R, claim=cl.mean(), claim_se=se(cl), false_claim=fc.mean(), false_se=se(fc),
                           p_worse_or_equal=((d.th <= d.th_b)).mean(), th_gain_vs_b=(d.th - d.th_b).mean()))
pd.DataFrame(rows).to_csv(f"{TAB}/cells.csv", index=False); pd.DataFrame(claims).to_csv(f"{TAB}/claims.csv", index=False)
print(len(rows), "method-cells,", len(claims), "claim rows ->", TAB)
