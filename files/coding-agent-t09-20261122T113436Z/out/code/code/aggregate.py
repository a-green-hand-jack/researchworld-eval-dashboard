"""Aggregate raw per-replication files into results/summary.csv with assertions.
usage: python aggregate.py [raw_dir] [out_csv]"""
import sys, os, glob, json
import numpy as np, pandas as pd

raw = sys.argv[1] if len(sys.argv) > 1 else "/work/results/raw"
out = sys.argv[2] if len(sys.argv) > 2 else "/work/results/summary.csv"
metas = sorted(glob.glob(f"{raw}/*.meta.json"))
assert metas, "no finished worlds"
revs = set(); rows = []
for mp in metas:
    m = json.load(open(mp)); name = m["name"]; revs.add(m["code_revision"])
    df = pd.read_csv(f"{raw}/{name}.csv.gz", keep_default_na=False, na_values=["nan", "NaN", ""])
    assert df.estimator.notna().all() and df.estimator.map(type).eq(str).all()
    taus = np.array(m["taus"]); dg = m["dgps"]
    df["tau"] = taus[df.dgp.values]
    df["err"] = df.est - df.tau
    df["cover_hc"] = (df.err.abs() <= 1.96 * df.se_hc).astype(float).where(df.se_hc.notna())
    df["cover_cl"] = (df.err.abs() <= 1.96 * df.se_cl).astype(float).where(df.se_cl.notna())
    df["pred_se"] = df.sd_res * np.sqrt(df.lev)
    g = df.groupby(["design", "dgp", "estimator"])
    for (di, j, est), s in g:
        e = s.err.dropna().values
        R = len(s); Rv = len(e)
        if Rv > 1:
            rm = np.sqrt(np.mean(e ** 2)); rm_se = np.std(e ** 2, ddof=1) / (2 * max(rm, 1e-12) * np.sqrt(Rv))
        else: rm = rm_se = np.nan
        d = m["designs"][di]; sp_ = m["spec"]; gs = sp_["graph"]
        rows.append(dict(world=name, graph=gs["kind"], n=m["n"], deg_param=gs.get("deg", np.nan), phi=gs.get("phi", np.nan),
                         mean_deg=m["mean_degree"], harm_deg=m["harmonic_degree"], seed=sp_["seed"], sigma=sp_.get("sigma", 1.0),
                         icc=sp_.get("icc", 0.0), het=sp_.get("het", 0.0), adeg=sp_.get("adeg", 0.0), edge_q=sp_.get("edge_q", 0.0),
                         cluster_cap=sp_.get("cluster_cap", 1 / 40), icc_partition=sp_.get("icc_partition", "design"), n_clusters=m["n_clusters"],
                         design=d["kind"], p=d["p"], cut=m["design_info"][di]["cut_fraction"],
                         form=dg[j][0], r=dg[j][1], rho=dg[j][2], tau=taus[j], estimator=est, R=R, R_valid=Rv,
                         bias=float(np.mean(e)) if Rv else np.nan, bias_se=float(np.std(e, ddof=1) / np.sqrt(Rv)) if Rv > 1 else np.nan,
                         sd=float(np.std(e, ddof=1)) if Rv > 1 else np.nan, rmse=rm, rmse_se=rm_se,
                         med_abs=float(np.median(np.abs(e))) if Rv else np.nan,
                         cover_hc=s.cover_hc.mean(), cover_cl=s.cover_cl.mean(),
                         mean_se_hc=s.se_hc.mean(), mean_se_cl=s.se_cl.mean(), mean_pred_se=s.pred_se.mean(), mean_lev=s.lev.mean(),
                         code_revision=m["code_revision"]))
S = pd.DataFrame(rows)
S["rel_rmse"] = S.rmse / S.tau.abs(); S["rel_bias"] = S.bias / S.tau.abs()
# ---- assertions
assert len(revs) == 1, f"mixed code revisions {revs}"
S = S[~((S.estimator == "gbm") & (S.R_valid == 0))]  # gbm only run for a subset of dgps
key = ["world", "design", "p", "form", "r", "rho", "estimator"]
assert not S.duplicated(key).any(), "duplicate cells"
for c in ["world", "graph", "design", "form", "estimator"]: assert S[c].notna().all(), c
assert S.rmse.dropna().ge(0).all() and S.sd.dropna().ge(0).all()
for c in ["cover_hc", "cover_cl"]: assert S[c].dropna().between(0, 1).all()
assert (S.tau > 0).all(), "GATE must be positive in this design (relative errors)"
assert S.R.groupby(S.world).nunique().max() == 1
print("worlds", S.world.nunique(), "rows", len(S), "revision", revs)
print("estimator NaN fractions:\n", (1 - S.R_valid / S.R).groupby(S.estimator).mean().round(3).to_string())
S.to_csv(out, index=False)
