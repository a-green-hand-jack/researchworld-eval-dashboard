"""E6b summary (DESIGN v3-B): the E6 labeled-only diagnostic and safeguarded estimator on (i) synthetic pools with known V_r/sigma^2 and
(ii) the six E3 headline cells of the benchmarks.  Same rules as summarize_e6.py (S0, S1 primary, S2, Sstar reference), same statistics,
same decision per repetition from that repetition's labeled rows.  rho_pool: results/e6b_pools.csv (synthetic) or the spline3 row of
results/e2_audit.csv (benchmarks).  Writes results/e6b_diag.csv, results/e6b_rules.csv (key: name, n, N, rule, fallback), results/e6b_verdict.csv.
Usage: python3 scripts/summarize_e6b.py [RAWDIR]"""
import sys, os, glob
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from summarize_e3 import wilson, Z99

raw = sys.argv[1] if len(sys.argv) > 1 else "results/raw/e6b"
cells = pd.read_csv("results/e6b_cells.csv")
syn = pd.read_csv("results/e6b_pools.csv").set_index("name")
e2 = pd.read_csv("results/e2_audit.csv"); e2 = e2[e2.learner == "spline3"].set_index("dataset")
Z975 = stats.norm.ppf(0.975); Q, PHI = 7.0, 0.8


def rstar(n, N):
    r = N / n
    return max(0.0, (Q * (1 + r / PHI) / (1 + r) - 1) / n)


rows, drows = [], []
for c in cells.itertuples():
    fn = f"{raw}/{c.dataset}_{c.n}_{c.N}_affine-spline.npz"
    if not os.path.exists(fn):
        print("MISSING", fn); continue
    z = np.load(fn); names = list(z["names"]); n, N = int(z["n"]), int(z["N"]); truth = float(z["truth"]); R = z["theta"].shape[0]
    assert (n, N, R) == (c.n, c.N, c.R), fn
    ds = c.dataset[3:] if c.dataset.startswith("e4_") else c.dataset
    kind = "synthetic" if ds in syn.index else "benchmark"
    rho_pool = float(syn.loc[ds, "Vr_over_sigma2_spline3"]) if kind == "synthetic" else float(e2.loc[ds, "Vr_over_sigma2"])
    ix = {m: names.index(m) for m in ("ppipp", "ppipp_free", "pool_spline", "diag_spline")}
    th, lo, hi = z["theta"], z["lo_z"], z["hi_z"]
    rho = th[:, ix["diag_spline"]]; se = ((hi[:, ix["diag_spline"]] - rho) / Z975) ** 2
    assert np.isfinite(rho).all() and (se >= 0).all()
    sw = {"S0": rho > 0, "S1": rho - 1.645 * se > 0, "S2": rho > rstar(n, N), "Sstar": np.full(R, rho_pool > rstar(n, N))}
    w = hi - lo; cov = (lo <= truth) & (truth <= hi)
    ip, ifr, isp = ix["ppipp"], ix["ppipp_free"], ix["pool_spline"]
    vp, vf = wilson(cov[:, ip].sum(), R)[0] >= 0.94, wilson(cov[:, ifr].sum(), R)[0] >= 0.94
    drows.append(dict(name=ds, kind=kind, n=n, N=N, R=R, rho_pool=rho_pool, rho_hat_mean=rho.mean(), rho_hat_mc_se=rho.std(ddof=1) / np.sqrt(R),
                      rho_hat_sd=rho.std(ddof=1), se_mean=se.mean(), rstar=rstar(n, N), share_pool_better_hat=float((rho > 0).mean()),
                      tracks=int(abs(rho.mean() - rho_pool) <= 0.03 + 0.1 * abs(rho_pool))))
    for rule, s in sw.items():
        for fb, ib in (("ppipp", ip), ("ppipp_free", ifr)):
            sl = np.where(s, lo[:, isp], lo[:, ib]); sh = np.where(s, hi[:, isp], hi[:, ib])
            cc = (sl <= truth) & (truth <= sh); r = (sh - sl) / w[:, ib]; se_r = r.std(ddof=1) / np.sqrt(R)
            rows.append(dict(name=ds, kind=kind, n=n, N=N, R=R, rule=rule, fallback=fb, rho_pool=rho_pool, share_recalibrate=s.mean(),
                             coverage=cc.mean(), cov_lo=wilson(int(cc.sum()), R)[0], valid_sel=int(wilson(int(cc.sum()), R)[0] >= 0.94),
                             valid_fallback=int(vp if fb == "ppipp" else vf), ratio_vs_fallback=r.mean(),
                             ci99_lo=r.mean() - Z99 * se_r, ci99_hi=r.mean() + Z99 * se_r,
                             ratio_pool_spline_vs_fallback=float((w[:, isp] / w[:, ib]).mean()), no_material_loss=int(r.mean() + Z99 * se_r <= 1.02)))
s = pd.DataFrame(rows); d = pd.DataFrame(drows)
assert not s[["name", "n", "N", "rule", "fallback"]].duplicated().any()
s.to_csv("results/e6b_rules.csv", index=False); d.to_csv("results/e6b_diag.csv", index=False)
out = []
for kind in ("synthetic", "benchmark"):
    dd = d[d.kind == kind]
    out.append(dict(statistic=f"{kind}: cells", value=len(dd)))
    out.append(dict(statistic=f"{kind}: share of cells where mean rho_hat within +-(0.03+0.1 rho_pool)", value=dd.tracks.mean() if len(dd) else np.nan))
    for fb in ("ppipp",):
        g = s[(s.kind == kind) & (s.rule == "S1") & (s.fallback == fb) & (s.valid_fallback == 1)]
        out.append(dict(statistic=f"{kind}: S1 cells with valid fallback / invalid selected coverage / upper99 ratio>1.02 / worst ratio",
                        value=len(g), lo=int((g.valid_sel == 0).sum()), hi=int((g.no_material_loss == 0).sum()), note=f"worst={g.ratio_vs_fallback.max():.4f}" if len(g) else ""))
pd.DataFrame(out).to_csv("results/e6b_verdict.csv", index=False)
print(len(s), "rule rows", len(d), "diag rows"); print(pd.DataFrame(out).to_string())
