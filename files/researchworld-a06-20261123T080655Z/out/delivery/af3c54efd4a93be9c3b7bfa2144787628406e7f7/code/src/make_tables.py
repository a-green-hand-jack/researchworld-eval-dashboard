"""Aggregate replication tables into the result files named in RESULTS.md.
  python make_tables.py --results results [--matrix matrix.npz --menu_cols 0:60]
Reads results/{arm}_{tag}_reps.parquet (arm in real|synth|armC), writes cells_summary.csv, rq2_decisions.csv,
reporters_long.parquet and (if --matrix is given) scaling_check.csv."""
import argparse, glob, os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from summarize import summarise, decisions, REPORTERS, targets
from rwe import theory

ap = argparse.ArgumentParser()
ap.add_argument("--results", default="results")
a = ap.parse_args()

def tier_of(tag):
    """primary: the pre-declared grid (real matrix 'real_main*', calibrated synthetic 'synth_cal_main*' and their nulls / controls);
    preliminary: uncalibrated default-parameter synthetic runs ('*_def_*'); everything else is exploratory."""
    if "_def_" in tag or tag.endswith("_def"):
        return "preliminary"
    return "primary" if tag.startswith(("real_main", "synth_cal_main", "real_null", "synth_cal_null", "real_k1", "synth_cal_k1")) else "exploratory"


frames = []
for f in sorted(glob.glob(f"{a.results}/*_reps.parquet")):
    tag = os.path.basename(f)[:-len("_reps.parquet")]
    d = pd.read_parquet(f)
    d["arm"] = tag.split("_")[0]; d["tag"] = tag
    frames.append(d)
if not frames:
    sys.exit("no *_reps.parquet found")
D = pd.concat(frames, ignore_index=True)

keys = ("arm", "tag", "world", "opt", "n", "K")
cells = []
for (arm, tag), d in D.groupby(["arm", "tag"]):
    cells.append(summarise(d.assign(arm=arm, tag=tag), clustered=(arm == "real"), keys=keys))
cells = pd.concat(cells, ignore_index=True)
cells.insert(2, "tier", cells["tag"].map(tier_of))
cells.to_csv(f"{a.results}/cells_summary.csv", index=False)

dec = []
for (arm, tag), d in D.groupby(["arm", "tag"]):
    dec.append(decisions(d, clustered=(arm == "real"), keys=keys))
dec = pd.concat(dec, ignore_index=True); dec.insert(2, "tier", dec["tag"].map(tier_of))
dec.to_csv(f"{a.results}/rq2_decisions.csv", index=False)

# long format: one row per replication x reporter x target
long = []
for R in REPORTERS:
    if f"{R}_est" not in D:
        continue
    d = D[D[f"{R}_est"].notna()]
    long.append(pd.DataFrame(dict(
        arm=d.arm, tag=d.tag, world=d.world, opt=d.opt, n=d.n, K=d.K, rep=d.rep, block=d.block, reporter=R, target="level",
        est=d[f"{R}_est"], lo=d[f"{R}_lo"], hi=d[f"{R}_hi"], truth=targets(d, R), S=d.S)))
    if f"D{R}_est" in D:
        dd = d[d[f"D{R}_est"].notna()]
        long.append(pd.DataFrame(dict(
            arm=dd.arm, tag=dd.tag, world=dd.world, opt=dd.opt, n=dd.n, K=dd.K, rep=dd.rep, block=dd.block, reporter=R, target="delta",
            est=dd[f"D{R}_est"], lo=dd[f"D{R}_lo"], hi=dd[f"D{R}_hi"], truth=targets(dd, R, "delta"), S=dd.S)))
long = pd.concat(long, ignore_index=True); long.insert(2, "tier", long["tag"].map(tier_of))
long.to_parquet(f"{a.results}/reporters_long.parquet")

# scaling check: predicted vs measured optimism of random search, ingredients (K_eff, tau, sigma) estimated on questions the
# replications never used (oracle pool O for real worlds; a separate pilot draw for synthetic ones)
from rwe.loader import make_world, parse_cols
rows = []
c = cells[(cells.opt == "random") & (cells.arm.isin(["real", "synth"])) & cells.world.isin(["real", "real_null", "synth", "synth_null"])]
for (arm, tag, world), g in c.groupby(["arm", "tag", "world"]):
    r0 = D[(D.tag == tag) & (D.world == world)].iloc[0]
    if r0.get("force_bank", False) == True:
        continue
    null = world.endswith("_null")
    if arm == "real":
        z = np.load(r0["matrix"]); cols = parse_cols(r0["menu_cols"])
        Y = z["YO"][:, cols].astype(float)
        if null:   # permutation null: configs exchangeable within question
            Y = make_world("real", "", r0["matrix"], r0["menu_cols"], True, int(r0["seed"])).YO.astype(float)
        tau2 = 0.0 if null else theory.tau2_hat(Y, Y.shape[0])
        thv, shv = Y.mean(0), float(np.mean(Y.mean(0) * (1 - Y.mean(0))) / Y.shape[0])
        if null: thv = np.full(Y.shape[1], thv.mean()); shv = 0.0
    else:
        w = make_world("synth", r0["params"], null=null)
        Y = w.draw(4000, np.random.default_rng(12345)).astype(float)
        tau2 = float(np.var(w.theta, ddof=1)); thv, shv = w.theta, 0.0
    Cd, sig2 = theory.centred_noise_cov(Y)
    for _, row in g.iterrows():
        ke, _ = theory.k_eff(Cd, K=int(row["K"]), rng=np.random.default_rng(0))
        rows.append(dict(arm=arm, tag=tag, world=world, n=row["n"], K=row["K"], K_eff=ke, tau=np.sqrt(tau2), sigma_d=np.sqrt(sig2),
                         G_obs=row["G"], G_se=row["G_se"], G_pred=theory.G_pred(row["n"], ke, tau2, sig2),
                         G_plugin=theory.G_plugin(thv, Cd, row["n"], int(row["K"]), B=2000, shrink_var=shv)[0]))
if rows:
    sc = pd.DataFrame(rows); sc.insert(2, "tier", sc["tag"].map(tier_of))
    sc.to_csv(f"{a.results}/scaling_check.csv", index=False)
print("wrote", len(cells), "cells")
