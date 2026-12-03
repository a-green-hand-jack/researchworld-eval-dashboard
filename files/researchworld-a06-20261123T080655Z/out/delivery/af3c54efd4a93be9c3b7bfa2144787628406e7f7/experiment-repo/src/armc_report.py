"""Apply the reporters to the Arm C logs (armc.py output) and write `armc_{proposer}_reps.parquet` in the schema of
`run_grid.py` (opt = 'armc', n = n_s search questions, K = T candidates, world = proposer)."""
import argparse, glob, os, sys, numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rwe import reporters as R
from rwe.replicate import normal_ci

ap = argparse.ArgumentParser()
ap.add_argument("--dir", required=True); ap.add_argument("--matrix", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args()
YO0 = np.load(a.matrix)["YO"][:, 0]          # c0 on the oracle pool (same questions as the first N of the oracle used live)
rows = []
for f in sorted(glob.glob(f"{a.dir}/*_r*.npz")):
    z = np.load(f, allow_pickle=True)
    Y, sel, yo, ns, prop = z["Y"].astype(float), int(z["sel"]), z["yo"], int(z["ns"]), str(z["proposer"])
    r = int(os.path.basename(f).split("_r")[1][:3])
    rng = np.random.default_rng(5000 + r)
    Ys, Yh = Y[:, :], None
    Ys, Yh = Y[:ns], Y[ns:]
    n, T = Ys.shape
    th = yo.mean(); th0 = YO0[:len(yo)].mean()
    row = dict(arm="armc", world=prop, opt="armc", n=n, K=T, rep=r, block=r, cfg=sel, theta=th, theta_se=np.sqrt(th * (1 - th) / len(yo)),
               S=Ys[:, sel].mean(), S_c0=Ys[:, 0].mean(), theta_c0=th0, theta_best=np.nan, theta_mean=np.nan,
               theta_R1cfg=th, delta_R1cfg=th - th0, delta=th - th0)
    d = Ys[:, sel] - Ys[:, 0]
    sd = d.std(ddof=1)
    row["p_vs_c0"] = float(stats.norm.sf(d.mean() / (sd / np.sqrt(n)))) if (sel != 0 and sd > 0) else 1.0
    est = {"R0": R.r0_naive(Ys, sel)}
    m = Yh.shape[0]
    yh = Yh[:, sel]; lo, hi = R.wilson(yh.sum(), m); est["R1"] = (yh.mean(), lo, hi)
    est["R3a"] = R.r3a_oob(Ys, sel, rng); est["R3b"] = R.eb_shrink(Ys, sel); est["R3c"] = R.r3c_conditional(Ys, sel)
    est["R3ch"] = R.r3c_conditional(Ys, sel, hybrid_beta=0.01, rng=rng, B=500); est["R3d"] = R.r3d_simultaneous(Ys, sel, rng, B=500)
    for k, (e, lo, hi) in est.items():
        row[k + "_est"], row[k + "_lo"], row[k + "_hi"] = float(e), float(lo), float(hi)
    Yd = Ys - Ys[:, [0]]
    dest = {"R0": normal_ci(Yd[:, sel]) if sel != 0 else (0., 0., 0.),
            "R1": normal_ci(Yh[:, sel] - Yh[:, 0]) if sel != 0 else (0., 0., 0.),
            "R3a": R.r3a_oob(Yd, sel, rng, binary=False), "R3b": R.eb_shrink(Yd, sel), "R3c": R.r3c_conditional(Yd, sel)}
    for k, (e, lo, hi) in dest.items():
        row["D" + k + "_est"], row["D" + k + "_lo"], row["D" + k + "_hi"] = float(e), float(lo), float(hi)
    rows.append(row)
df = pd.DataFrame(rows)
for prop, g in df.groupby("world"):
    g.assign(seed=0).to_parquet(f"{a.out}/armc_{prop}_reps.parquet")
    print(prop, len(g))
