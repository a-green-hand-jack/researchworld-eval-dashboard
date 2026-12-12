"""C6 (DESIGN.md addendum C): the no-conformal logistic-normal region vs its conformalised version and the lambda = 0 raw score.
usage: python3 code/analysis/c6_nocf.py results/c6_raw results/tidy results/
Reads the raw task files of run_c6.py; writes results/c6_reps.parquet (per replication x method), c6_cells.csv, c6_dial_slopes.csv.
Intervals: 95% t over replications (a replication re-draws the mean function, training, calibration and test sets).
'loses': the 95% interval of the mean coverage lies wholly outside [0.88, 0.92]; 'keeps': wholly inside; else 'straddles'.
V = log m_0-volume (analytic, untruncated, same measure) of the conformalised Mahalanobis ellipsoid minus that of the lambda = 0 raw ball;
verdict as in contrasts.py (delta = 0.05 on log-volume at K = 3)."""
import sys, os, glob, zlib
import numpy as np, pandas as pd
from scipy import stats

BAND = (0.88, 0.92)
DELTA = 0.05


def t_ci(x):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    n = len(x); m = x.mean(); h = stats.t.ppf(0.975, n - 1) * x.std(ddof=1) / np.sqrt(n)
    return n, m, m - h, m + h


def verdict(d, delta):
    n, m, lo, hi = t_ci(d)
    t90 = stats.t.ppf(0.95, n - 1) * np.std(d, ddof=1) / np.sqrt(n)
    if m - t90 > -delta and m + t90 < delta: return "equivalent"
    return "different" if (lo > 0 or hi < 0) else "inconclusive"


def load(raw):
    dfs = []
    for f in sorted(glob.glob(os.path.join(raw, "c6*.parquet"))):
        d = pd.read_parquet(f); d["task"] = os.path.basename(f)[:-8]; dfs.append(d)
    df = pd.concat(dfs, ignore_index=True)
    r0 = df.task.str.extract(r"-r(\d+)$")[0].astype(int)
    df["part"] = np.where(df.task.str.startswith("c6dial"), "dial", "main")
    df["rep"] = r0 + df.groupby(["task", "method"]).cumcount()
    df["cell"] = np.where(df.part == "dial", "LN-het|gamma" + df.gamma.astype(str), df.regime)
    return df


def main(raw, tidy, out):
    df = load(raw)
    # invariants: unique keys, replications as designed
    assert not df.duplicated(["part", "cell", "method", "rep"]).any()
    cnt = df.groupby(["part", "cell", "method"]).size()
    assert (cnt == 200).all(), cnt[cnt != 200]
    assert df.groupby("part").cell.nunique().to_dict() == {"dial": 5, "main": 16}
    # validation: lambda = 0 raw coverage equals the main run's (same seeds) to 1e-9
    m = pd.read_parquet(os.path.join(tidy, "cases.parquet"))
    m = m[(m.n_cal == 500) & (m.score_family == "alpha_power_lam0") & (m.score_scale == "raw") & (m.calibration == "split")][["seed", "generator", "coverage_given_cal"]]
    v = df[(df.part == "main") & (df.method == "conf_lam0_raw")].merge(m, on=["seed"], how="left")
    v = v[v.kind == v.generator]
    err = (v["cov"] - v.coverage_given_cal).abs().max()
    print("validation: max |cov(lam0 raw, this run) - cov(main run)| over", len(v), "replications:", err)
    assert len(v) == 3200 and err < 1e-9
    df.to_parquet(os.path.join(out, "c6_reps.parquet"), index=False)
    rows = []
    for (part, cell), g in df.groupby(["part", "cell"]):
        row = dict(part=part, cell=cell, generator=g.kind.iloc[0], gamma=g.gamma.iloc[0] if part == "dial" else (0.8 if g.kind.iloc[0] == "LN-het" else np.nan),
                   b_target=g.b.iloc[0], n_cal=500, n_rep=int(g.rep.nunique()))
        for meth, h in g.groupby("method"):
            n, mu, lo, hi = t_ci(h["cov"])
            row.update({f"cov_{meth}": mu, f"cov_{meth}_lo": lo, f"cov_{meth}_hi": hi,
                        f"class_{meth}": "loses" if (hi < BAND[0] or lo > BAND[1]) else ("keeps" if (lo >= BAND[0] and hi <= BAND[1]) else "straddles"),
                        f"logvol_m0_{meth}": h.log_vol_m0_untrunc.mean()})
            for s in range(3):
                row[f"cov_ent{s}_{meth}"] = h[f"cov_ent{s}"].mean()
        w = g.pivot(index="rep", columns="method", values="log_vol_m0_untrunc")
        d = (w["conf_mahalanobis"] - w["conf_lam0_raw"]).values
        n, mu, lo, hi = t_ci(d)
        row.update(V_mean=mu, V_lo=lo, V_hi=hi, V_verdict=verdict(d, DELTA))
        d2 = (w["nominal_ellipsoid"] - w["conf_mahalanobis"]).values
        row.update(nominal_minus_conf_logvol=d2.mean())
        rows.append(row)
    C = pd.DataFrame(rows)
    C["b_real_mean"] = df.groupby(["part", "cell"]).b_real.mean().reindex(pd.MultiIndex.from_frame(C[["part", "cell"]])).values   # per-replication value, mean over replications
    C.to_csv(os.path.join(out, "c6_cells.csv"), index=False)
    # dial slopes: bootstrap over replications within every gamma level
    D = df[df.part == "dial"]
    rng = np.random.default_rng(zlib.crc32(b"c6|slope"))
    gam = sorted(D.gamma.unique())
    srows = []
    for what, f in (("cov_nominal_ellipsoid", lambda g: g[g.method == "nominal_ellipsoid"]["cov"].values),
                    ("cov_conf_mahalanobis", lambda g: g[g.method == "conf_mahalanobis"]["cov"].values),
                    ("V", lambda g: (g[g.method == "conf_mahalanobis"].set_index("rep").log_vol_m0_untrunc
                                     - g[g.method == "conf_lam0_raw"].set_index("rep").log_vol_m0_untrunc).values)):
        arr = {x: f(D[D.gamma == x]) for x in gam}
        slope = lambda a: np.polyfit(gam, [a[x].mean() for x in gam], 1)[0]
        bs = [slope({x: arr[x][rng.integers(0, len(arr[x]), len(arr[x]))] for x in gam}) for _ in range(2000)]
        srows.append(dict(statistic=what, slope_per_unit_gamma=slope(arr), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5),
                          **{f"mean_g{x:g}": arr[x].mean() for x in gam}))
    S = pd.DataFrame(srows); S.to_csv(os.path.join(out, "c6_dial_slopes.csv"), index=False)
    pd.set_option("display.width", 250)
    print(C[["part", "cell", "b_real_mean", "cov_nominal_ellipsoid", "class_nominal_ellipsoid", "cov_conf_mahalanobis", "cov_conf_lam0_raw",
             "V_mean", "V_lo", "V_hi", "V_verdict", "nominal_minus_conf_logvol"]].round(3).to_string())
    print(S.round(4).to_string())
    print(C.groupby("part").class_nominal_ellipsoid.value_counts())


if __name__ == "__main__":
    main(*sys.argv[1:4])
