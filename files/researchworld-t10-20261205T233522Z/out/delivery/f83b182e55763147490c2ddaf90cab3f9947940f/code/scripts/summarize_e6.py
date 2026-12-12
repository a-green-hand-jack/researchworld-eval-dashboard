"""E6 summary (DESIGN v3-A): labeled-only diagnostic of V_r/sigma^2 and the safeguarded estimator, selection in the loop.
Reads the E4 raw arrays written with E6_DIAG=1 (rows diag_spline / diag_add: theta = rho_hat, hi_z = theta + 1.96*sqrt(se) so
se = ((hi_z - theta)/1.96)^2 is stored as a *variance slot*; see realsim.one_rep) and the interval rows ppipp, ppipp_free, pool_spline.
Rules (decide per repetition from that repetition's labeled rows only): S0 rho_hat > 0; S1 (primary) rho_hat - 1.645 se > 0;
S2 rho_hat > max(0,[q(1+r/phi)/(1+r)-1]/n), q=7, phi=0.8; Sstar (reference, NOT a method) pool V_r/sigma^2 > the S2 threshold.
Selected interval = pool_spline's if the rule switches, else the fallback (ppipp = shipped, or ppipp_free).
Outputs: results/e6_rules.csv (predictor, cell, rule, fallback), results/e6_diag.csv (per predictor, cell), results/e6_verdict.csv.
Usage: python3 scripts/summarize_e6.py [RAWDIR]"""
import sys, os, glob
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from summarize_e3 import wilson, Z99

raw = sys.argv[1] if len(sys.argv) > 1 else "results/raw/e4"
cells = pd.read_csv("results/e4_cells.csv")
meta = pd.read_csv("results/e4_predictors.csv").set_index("name")
Z975 = stats.norm.ppf(0.975); Q, PHI = 7.0, 0.8
N0 = 300


def rstar(n, N):
    r = N / n
    return max(0.0, (Q * (1 + r / PHI) / (1 + r) - 1) / n)


rows, drows = [], []
for fn in sorted(glob.glob(f"{raw}/e4_*.npz")):
    z = np.load(fn); names = list(z["names"])
    if "diag_spline" not in names:
        continue
    n, N = int(z["n"]), int(z["N"]); truth = float(z["truth"]); R = z["theta"].shape[0]
    ds = os.path.basename(fn)[3:].split(f"_{n}_{N}_")[0]
    ix = {m: names.index(m) for m in ("ppipp", "ppipp_free", "pool_spline", "diag_spline")}
    th, lo, hi = z["theta"], z["lo_z"], z["hi_z"]
    rho = th[:, ix["diag_spline"]]; se = ((hi[:, ix["diag_spline"]] - rho) / Z975) ** 2
    assert np.isfinite(rho).all() and (se > 0).all()
    rho_pool = float(meta.loc[ds, "Vr_over_sigma2_spline3"])
    sw = {"S0": rho > 0, "S1": rho - 1.645 * se > 0, "S2": rho > rstar(n, N),
          "Sstar": np.full(R, rho_pool > rstar(n, N))}
    w = hi - lo; cov = (lo <= truth) & (truth <= hi)
    ip, ifr, isp = ix["ppipp"], ix["ppipp_free"], ix["pool_spline"]
    valid_p, valid_f = wilson(cov[:, ip].sum(), R)[0] >= 0.94, wilson(cov[:, ifr].sum(), R)[0] >= 0.94
    drows.append(dict(name=ds, pool=meta.loc[ds, "pool"], distortion=meta.loc[ds, "distortion"], n=n, N=N, R=R,
                      rho_pool=rho_pool, rho_hat_mean=rho.mean(), rho_hat_mc_se=rho.std(ddof=1) / np.sqrt(R), rho_hat_sd=rho.std(ddof=1),
                      se_mean=se.mean(), rstar=rstar(n, N), share_pool_better_hat=float((rho > 0).mean())))
    for rule, s in sw.items():
        for fb, ib in (("ppipp", ip), ("ppipp_free", ifr)):
            sel_lo = np.where(s, lo[:, isp], lo[:, ib]); sel_hi = np.where(s, hi[:, isp], hi[:, ib])
            c = (sel_lo <= truth) & (truth <= sel_hi); ws = sel_hi - sel_lo
            r = ws / w[:, ib]; se_r = r.std(ddof=1) / np.sqrt(R); share = s.mean()
            rows.append(dict(name=ds, pool=meta.loc[ds, "pool"], distortion=meta.loc[ds, "distortion"], n=n, N=N, R=R, rule=rule, fallback=fb,
                             share_recalibrate=share, share_lo=wilson(int(s.sum()), R)[0], share_hi=wilson(int(s.sum()), R)[1],
                             coverage=c.mean(), cov_lo=wilson(int(c.sum()), R)[0], valid_sel=int(wilson(int(c.sum()), R)[0] >= 0.94),
                             valid_fallback=int(valid_p if fb == "ppipp" else valid_f),
                             ratio_vs_fallback=r.mean(), ci99_lo=r.mean() - Z99 * se_r, ci99_hi=r.mean() + Z99 * se_r,
                             ratio_pool_spline_vs_fallback=float((w[:, isp] / w[:, ib]).mean()),
                             no_material_loss=int(r.mean() + Z99 * se_r <= 1.02), n_ge_n0=int(n >= N0)))
s = pd.DataFrame(rows); d = pd.DataFrame(drows)
assert not s[["name", "n", "N", "rule", "fallback"]].duplicated().any()
assert not d[["name", "n", "N"]].duplicated().any()
s.to_csv("results/e6_rules.csv", index=False); d.to_csv("results/e6_diag.csv", index=False)

# ---- verdict (DESIGN v3-A): (a) tracks, (b) no material loss at n >= 300, (c) coverage
out = []
have = cells.assign(pool=cells.dataset.str[3:].map(lambda x: meta.loc[x, "pool"]))
prim = {}
for pool, g in have.groupby("pool"):
    for nn, NN in ((1000, 10000), (300, 3000), (100, 300)):
        if ((g.n == nn) & (g.N == NN)).any(): prim[pool] = (nn, NN); break
dp = d[[prim.get(p) == (a, b) for p, a, b in zip(d.pool, d.n, d.N)]]
if len(dp) >= 5:
    ok = (dp.rho_hat_mean - dp.rho_pool).abs() <= 0.03 + 0.1 * dp.rho_pool.abs()
    sp = stats.spearmanr(dp.rho_hat_mean, dp.rho_pool)[0]
    rng = np.random.default_rng(20261209)
    bs = [stats.spearmanr(dp.rho_hat_mean.values[i], dp.rho_pool.values[i])[0] for i in (rng.integers(0, len(dp), len(dp)) for _ in range(2000))]
    out += [dict(statistic="a_n_predictors_primary_cell", value=len(dp)),
            dict(statistic="a_share_within_tolerance", value=ok.mean(), lo=wilson(int(ok.sum()), len(dp))[0], hi=wilson(int(ok.sum()), len(dp))[1]),
            dict(statistic="a_spearman_rho_hat_vs_pool", value=sp, lo=np.nanpercentile(bs, 2.5), hi=np.nanpercentile(bs, 97.5)),
            dict(statistic="a_holds(share>=0.8 and spearman>=0.9)", value=int(ok.mean() >= 0.8 and sp >= 0.9))]
for fb in ("ppipp", "ppipp_free"):
    g = s[(s.rule == "S1") & (s.fallback == fb) & (s.valid_fallback == 1)]
    g0 = g[g.n_ge_n0 == 1]
    bad_b = g0[g0.no_material_loss == 0]
    bad_c = g[g.valid_sel == 0]
    out += [dict(statistic=f"{fb}: S1 cells with valid fallback (all n)", value=len(g)),
            dict(statistic=f"{fb}: S1 cells n>=300 with valid fallback", value=len(g0)),
            dict(statistic=f"{fb}: b_cells_with_upper99_ratio>1.02 (n>=300)", value=len(bad_b),
                 note=";".join(f"{r.name}@{r.n}/{r.N}:{r.ratio_vs_fallback:.3f}" for r in bad_b.itertuples())[:600]),
            dict(statistic=f"{fb}: c_cells_selected_invalid_coverage (all n)", value=len(bad_c), note=f"chance expected {0.001*len(g):.2f}"),
            dict(statistic=f"{fb}: C5_falsified (b>0 or c>chance+3sd)", value=int(len(bad_b) > 0 or len(bad_c) > 0.001 * len(g) + 3 * np.sqrt(0.001 * len(g))))]
for rule in ("S0", "S1", "S2", "Sstar"):
    g = s[(s.rule == rule) & (s.fallback == "ppipp") & (s.valid_fallback == 1) & (s.n >= N0)]
    out.append(dict(statistic=f"ppipp: {rule} mean ratio / worst cell ratio / share cells upper99<=1.02 (n>=300)",
                    value=g.ratio_vs_fallback.mean(), lo=g.ratio_vs_fallback.max(), hi=g.no_material_loss.mean(), note=f"{len(g)} cells"))
pd.DataFrame(out).to_csv("results/e6_verdict.csv", index=False)
print(len(s), "rule rows", len(d), "diag rows"); print(pd.DataFrame(out).to_string())
