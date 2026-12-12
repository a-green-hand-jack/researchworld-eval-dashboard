"""Leakage factor (C3, exploratory): 72-config menu (60 main + 12 twins whose demonstrations come from the bank P inside W)
searched with P forced into every search set (real_leak72_bank) vs the same menu without P forced in (real_leak72_nobank) and
the 60-config menu with P forced in (real_leak60_bank). Per (n, K): share of replications that select a twin, optimism against
the rest of W (G_rest), reported gain over c0, and coverage of the naive and hold-out/EB reporters.
  python leak_report.py --results results --out results/leak_summary.csv"""
import argparse, os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from summarize import _se
from scipy.stats import norm

ap = argparse.ArgumentParser(); ap.add_argument("--results", default="results"); ap.add_argument("--out", default="results/leak_summary.csv")
a = ap.parse_args()
rows = []
for tag in ("real_leak72_bank", "real_leak72_nobank", "real_leak60_bank"):
    d = pd.read_parquet(f"{a.results}/{tag}_reps.parquet")
    d["twin"] = (d.cfg >= 60).astype(float)
    for (n, K), g in d.groupby(["n", "K"]):
        cl = g[["perm", "block", "nblk"]]
        gr = g.S - g.theta_rest
        off = float((g.theta_rest - g.theta).mean())
        r = dict(tag=tag, n=n, K=K, reps=len(g), twin_share=g.twin.mean(), twin_share_se=_se(g.twin.values, cl),
                 G_rest=gr.mean(), G_rest_se=_se(gr, cl), S=g.S.mean(), theta_rest=g.theta_rest.mean())
        d_rep, d_fr = g.S - g.S_c0, g.theta_rest - g.theta_rest_c0
        r["Delta_rep"], r["Delta_rep_se"] = d_rep.mean(), _se(d_rep, cl)
        r["Delta_fresh"], r["Delta_fresh_se"] = d_fr.mean(), _se(d_fr, cl)
        gt = g[g.twin == 1]
        r["G_rest_if_twin"] = (gt.S - gt.theta_rest).mean() if len(gt) else np.nan
        r["G_rest_if_main"] = (g[g.twin == 0].S - g[g.twin == 0].theta_rest).mean()
        for R in ("R0", "R1", "R3b"):
            if f"{R}_est" in g and g[f"{R}_est"].notna().any():
                tg = g["theta_R1cfg"] if R == "R1" else g["theta"]
                se_ = np.maximum(g.theta_se.values, 1e-9)
                pc = norm.cdf((g[f"{R}_hi"].values - tg.values - off) / se_) - norm.cdf((g[f"{R}_lo"].values - tg.values - off) / se_)
                r[f"{R}_cov_adj_shift"], r[f"{R}_cov_adj_shift_se"] = pc.mean(), _se(pc, cl)
        rows.append(r)
pd.DataFrame(rows).to_csv(a.out, index=False)
print(f"wrote {a.out} {len(rows)} rows")
