"""H1 (Gaussian plug-in) and H2 (non-additivity) summaries from $WORK/inst/*.parquet, $WORK/nonadd/*.json, results/operating_points.csv.
-> results/h1_plugin.csv (cell x estimator x budget), results/h1_bins.csv, results/h2_instance.csv, results/h2_cells.csv, results/h2_model_nonadd.csv
Decision rules are DESIGN.md §3 (H1: MAE<=0.05; H2: bootstrap CI over cells excludes 0 and |rho|>=0.5)."""
import os, sys, glob, json
import numpy as np, pandas as pd
from scipy.stats import spearmanr, rankdata

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.path.join(os.path.dirname(__file__), "..", "results")
REPS = {"ks": 50, "ks_cl": 100, "perm": 100}   # repeats the reliability column is measured on for H1
rng = np.random.default_rng(2024)


def noise_floor(g, R, nsim=200):
    s = rng.binomial(R, np.clip(g, 0, 1)[None, :].repeat(nsim, 0))
    return float(np.abs((s + 1) / (R + 2) - g[None, :]).mean())


def partial_spearman(x, y, z):
    rx, ry, rz = (rankdata(a) for a in (x, y, z))
    def res(a, b):
        A = np.c_[np.ones_like(b), b]; return a - A @ np.linalg.lstsq(A, a, rcond=None)[0]
    return float(np.corrcoef(res(rx, rz), res(ry, rz))[0, 1])


def main():
    df = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{WORK}/inst/*.parquet"))], ignore_index=True)
    ok = df.n_pairs > 0
    rows, bins = [], []
    for (ds, m, e, b), g in df[ok & (df.instance_set == "population")].groupby(["dataset", "model", "estimator_code", "budget"]):
        col = "r_top1_h1" if e == "ks" else "r_top1"
        r = g[col].values; gm = g.g_mv_top1.values; gp = g.g_pw_top1.values
        mae = np.abs(r - gm).mean(); maep = np.abs(r - gp).mean()
        fl = noise_floor(gm, REPS[e])
        d = r - gm
        rows.append((ds, m, e, b, len(g), mae, maep, fl, mae - fl, float(d.mean()), bool(mae <= 0.05), bool(maep <= 0.05)))
    h1 = pd.DataFrame(rows, columns=["dataset", "model", "estimator_code", "budget", "n_instances", "mae_mv", "mae_pw", "noise_floor_mv",
                                     "mae_mv_minus_floor", "mean_signed_resid_mv", "holds_mv", "holds_pw"])
    h1.to_csv(f"{OUT}/h1_plugin.csv", index=False)
    x = df[ok & (df.instance_set == "population")].copy()
    x["r"] = np.where(x.estimator_code == "ks", x.r_top1_h1, x.r_top1)
    x["gbin"] = pd.cut(x.g_mv_top1, np.linspace(0, 1, 11), include_lowest=True)
    bt = x.groupby(["dataset", "model", "estimator_code", "gbin"], observed=True).agg(n=("r", "size"), g_mean=("g_mv_top1", "mean"), r_mean=("r", "mean")).reset_index()
    bt["gbin"] = bt.gbin.astype(str); bt.to_csv(f"{OUT}/h1_bins.csv", index=False)
    # H2 per instance
    rows = []
    for (ds, m, e, b), g in df[ok & (df.instance_set == "population")].groupby(["dataset", "model", "estimator_code", "budget"]):
        if g.r_top1.std() == 0 or g.interaction_share.std() == 0:
            continue
        rho = spearmanr(g.interaction_share, g.r_top1)[0]
        zz = g.z_oracle.fillna(g.z_oracle.max()).values
        rows.append((ds, m, e, b, len(g), rho, partial_spearman(g.interaction_share.values, g.r_top1.values, zz)))
    pd.DataFrame(rows, columns=["dataset", "model", "estimator_code", "budget", "n", "spearman_inter_vs_r_top1", "partial_spearman_given_z"]).to_csv(f"{OUT}/h2_instance.csv", index=False)
    # H2 cell level
    na = []
    for f in sorted(glob.glob(f"{WORK}/nonadd/*.json")):
        for k, v in json.load(open(f)).items():
            na.append((os.path.basename(f)[:-5], k, v))
    na = pd.DataFrame(na, columns=["dataset", "model", "nonadd_1mR2"]); na.to_csv(f"{OUT}/h2_model_nonadd.csv", index=False)
    na["class_mean"] = na.groupby("model").nonadd_1mR2.transform("mean")
    op = pd.read_csv(f"{OUT}/operating_points_tidy.csv")
    op = op[(op.tau == 0.9) & (op.instance_set == "population") & (op.estimand == "vs_reference") & op.claim.isin(["top1", "topk3", "rbo", "sign"])]
    rows = []
    for (e, c), g in op.groupby(["estimator", "claim"]):
        g = g.merge(na, on=["dataset", "model"])
        n_all = len(g); g = g[g.op_ii_budget.notna()]
        if len(g) < 4:
            rows.append((e, c, n_all, len(g)) + (np.nan,) * 6); continue
        y = np.log2(g.op_ii_budget.values)
        r1 = spearmanr(g.nonadd_1mR2, y)[0]; r2 = spearmanr(g.class_mean, y)[0]
        bs = []
        for _ in range(2000):
            i = rng.integers(0, len(g), len(g))
            if len(np.unique(y[i])) > 1 and g.nonadd_1mR2.values[i].std() > 0:
                bs.append(spearmanr(g.nonadd_1mR2.values[i], y[i])[0])
        lo, hi = np.nanpercentile(bs, [2.5, 97.5]) if len(bs) > 100 else (np.nan, np.nan)
        rows.append((e, c, n_all, len(g), r1, lo, hi, bool(lo > 0 and r1 >= 0.5) if lo == lo else False, r2, np.nan))
    pd.DataFrame(rows, columns=["estimator", "claim", "n_cells", "n_cells_op_reached", "spearman_nonadd_vs_log2op", "ci_lo", "ci_hi",
                                "supported", "spearman_classmean_vs_log2op", "reserved"]).drop(columns="reserved").to_csv(f"{OUT}/h2_cells.csv", index=False)
    print(h1.groupby("estimator_code")[["holds_mv", "holds_pw"]].mean(), len(h1))


if __name__ == "__main__":
    main()
