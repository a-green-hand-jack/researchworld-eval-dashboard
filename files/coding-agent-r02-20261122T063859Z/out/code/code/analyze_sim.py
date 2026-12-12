"""Pre-registered analysis of the synthetic grid (DESIGN.md H1-H4, H7-H9).

python -I analyze_sim.py results/sim
Unit of replication = world (independent draw of generating coefficients); reps inside a world are averaged first.
Intervals: two-sided 95% t-intervals over the 10 world means (9 df); paired differences are formed per world.
"""
import sys, os, json, itertools
import numpy as np, pandas as pd
from scipy import stats

out = sys.argv[1]
df = pd.read_csv(os.path.join(out, "sim_results.csv"))
ALPHA = 0.1
MAIN = ["L2", "L1", "Linf", "Hell", "Ait", "KL", "DirNLL", "L2norm", "MahaSqrt", "BoxMax", "BoxBonf"]
bcols = [f"bin{b}" for b in range(5)]; xcols = [f"xbin{b}" for b in range(5)]
keys = ["cell_id", "K", "noise", "level", "pred", "ncal", "method", "world"]
g = df.groupby(keys)
W = g[["cov", "cov_rand", "mms", "vol_1", "vol_0p5"] + bcols + xcols].mean().reset_index()
W["nrep"] = g.size().values
W["D"] = (W[bcols] - (1 - ALPHA)).abs().max(1)
W["Dx"] = (W[xcols] - (1 - ALPHA)).abs().max(1)
W["Dlow"] = ((1 - ALPHA) - W[bcols]).max(1).clip(lower=0)
W.to_csv(os.path.join(out, "world_table.csv"), index=False)
NW = W.world.nunique(); assert NW == 10, NW
tq = stats.t.ppf(0.975, NW - 1)

def ci(x):
    x = np.asarray(x, float); m = x.mean(); s = x.std(ddof=1) / np.sqrt(len(x)); return m, m - tq * s, m + tq * s

cells = df[["cell_id", "K", "noise", "level", "pred", "ncal"]].drop_duplicates().set_index("cell_id").sort_index()
res = {}

def wide(col, cid, methods):
    sub = W[(W.cell_id == cid) & (W.method.isin(methods))].pivot(index="world", columns="method", values=col)
    assert sub.notna().all().all() and sub.shape[0] == NW
    return sub

# ---------------------------------------------------------------- H1 / H1b validity
rows = []
for cid, c in cells.iterrows():
    sub = W[(W.cell_id == cid) & (W.method != "NominalDir")]
    for m, s in sub.groupby("method"):
        mean, lo, hi = ci(s["cov"]); up = 0.9 + 1 / (c.ncal + 1)
        passed = (hi >= 0.9) if m == "BoxBonf" else (hi >= 0.9 and lo <= up)
        rows.append(dict(cell_id=cid, **c.to_dict(), method=m, cov=mean, lo=lo, hi=hi, upper=up, passed=bool(passed),
                         max_abs_cov_minus_rand=float((s["cov"] - s["cov_rand"]).abs().max())))
H1 = pd.DataFrame(rows); H1.to_csv(os.path.join(out, "H1_validity.csv"), index=False)
for name, sel in (("H1", H1.noise.isin(["Dir", "DirHet", "LN"])), ("H1b", H1.noise == "Mult")):
    h = H1[sel]; res[name] = dict(n_pairs=int(len(h)), pass_rate=float(h.passed.mean()), n_fail=int((~h.passed).sum()),
                                  expected_fail_by_chance_approx=float(0.05 * len(h)),
                                  failures_by_method=h[~h.passed].groupby("method").size().to_dict(),
                                  max_abs_cov_minus_rand_over_all_rows=float(h.max_abs_cov_minus_rand.max()))
# also row-level (rep-level) cov-vs-rand identity
res["cov_vs_cov_rand_max_abs_rowlevel"] = float((df["cov"] - df["cov_rand"]).abs()[df.method != "NominalDir"].max())

# ---------------------------------------------------------------- H2 geometry x noise
def paired(col, cid, a, b):
    w = wide(col, cid, [a, b]); d = (w[a] - w[b]).values; return ci(d)

H2 = []
for hname, noise, favored, others in (("H2a", "Dir", "Hell", ["L2", "Ait"]), ("H2b", "LN", "Ait", ["L2", "Hell"])):
    for pred in ("oracle", "slin", "slin_mis"):
        sel = cells[(cells.noise == noise) & (cells.pred == pred) & (cells.ncal == 1000)]
        for cid, c in sel.iterrows():
            for o in others:
                m, lo, hi = paired("D", cid, o, favored)      # >0 means `favored` has the smaller gap
                H2.append(dict(h=hname, pred=pred, cell_id=cid, K=c.K, level=c.level, favored=favored, other=o,
                               D_other=float(wide("D", cid, [o])[o].mean()), D_favored=float(wide("D", cid, [favored])[favored].mean()),
                               diff=m, lo=lo, hi=hi, supported=bool(lo > 0), opposite=bool(hi < 0)))
H2 = pd.DataFrame(H2); H2.to_csv(os.path.join(out, "H2_geometry.csv"), index=False)
for (h, pred), s in H2.groupby(["h", "pred"]):
    res[f"{h}_{pred}"] = dict(n=int(len(s)), supported=int(s.supported.sum()), opposite=int(s.opposite.sum()),
                              verdict=("supported" if s.supported.sum() >= 7 / 8 * len(s) else
                                       "refuted" if s.opposite.sum() >= len(s) / 2 else "mixed"))

# ---------------------------------------------------------------- H3 ranking depends on size measure (K=3, n_cal=1000)
H3 = []; taus = []
for cid, c in cells[(cells.K == 3) & (cells.ncal == 1000)].iterrows():
    wm = {col: wide(col, cid, MAIN).mean() for col in ("vol_1", "vol_0p5", "mms")}
    arg = {k: v.idxmin() for k, v in wm.items()}
    t = {}
    for a, b in (("vol_1", "vol_0p5"), ("vol_1", "mms"), ("vol_0p5", "mms")):
        t[f"{a}~{b}"] = float(stats.kendalltau(wm[a], wm[b]).statistic)
    H3.append(dict(cell_id=cid, **c.to_dict(), **{f"argmin_{k}": v for k, v in arg.items()}, **{f"tau_{k}": v for k, v in t.items()},
                   all_same=len(set(arg.values())) == 1))
H3 = pd.DataFrame(H3); H3.to_csv(os.path.join(out, "H3_measures.csv"), index=False)
frac = float((~H3.all_same).mean())
res["H3"] = dict(n_cells=int(len(H3)), frac_disagree=frac, verdict="supported" if frac >= 0.2 else "refuted" if frac < 0.1 else "mixed",
                 mean_tau=H3[[c for c in H3.columns if c.startswith("tau_")]].mean().to_dict(),
                 min_vol_fraction_seen=float(min(df.vol_1.min(), df.vol_0p5.min())),
                 argmin_counts={k: H3[f"argmin_{k}"].value_counts().to_dict() for k in ("vol_1", "vol_0p5", "mms")})

# ---------------------------------------------------------------- H4 eps sensitivity of Ait
ait = ["Ait_e0.0001", "Ait", "Ait_e0.01", "Ait_e0.1"]; H4 = []
for cid, c in cells[cells.ncal == 1000].iterrows():
    w = wide("mms", cid, ait).mean(); H4.append(dict(cell_id=cid, **c.to_dict(), ratio=float(w.max() / w.min())))
H4 = pd.DataFrame(H4); H4.to_csv(os.path.join(out, "H4_eps.csv"), index=False)
r_mult = H4[H4.noise == "Mult"].ratio.mean(); r_oth = H4[H4.noise != "Mult"].ratio.mean()
res["H4"] = dict(ratio_Mult=float(r_mult), ratio_other=float(r_oth), by_noise=H4.groupby("noise").ratio.mean().to_dict(),
                 verdict="supported" if (r_mult >= 1.10 and r_mult - r_oth >= 0.05) else "refuted/mixed")

# ---------------------------------------------------------------- H7 Bonferroni boxes
H7 = []
for cid, c in cells[(cells.K == 8) & (cells.ncal == 1000)].iterrows():
    dc = paired("cov", cid, "BoxBonf", "BoxMax"); dm = paired("mms", cid, "BoxBonf", "BoxMax")
    H7.append(dict(cell_id=cid, **c.to_dict(), dcov=dc[0], dcov_lo=dc[1], dmms=dm[0], dmms_lo=dm[1], supported=bool(dc[1] > 0.01 * 0 and dc[0] > 0.01 and dm[1] > 0)))
H7 = pd.DataFrame(H7); H7.to_csv(os.path.join(out, "H7_bonf.csv"), index=False)
res["H7"] = dict(n=int(len(H7)), supported=int(H7.supported.sum()), mean_dcov=float(H7.dcov.mean()), mean_dmms=float(H7.dmms.mean()))

# ---------------------------------------------------------------- H8 NominalDir
H8 = []
for cid, c in cells.iterrows():
    m, lo, hi = ci(wide("cov", cid, ["NominalDir"])["NominalDir"]); H8.append(dict(cell_id=cid, **c.to_dict(), cov=m, lo=lo, hi=hi, off=abs(m - 0.9) > 0.03))
H8 = pd.DataFrame(H8); H8.to_csv(os.path.join(out, "H8_nominal.csv"), index=False)
res["H8"] = dict(frac_off_all=float(H8.off.mean()), by_noise=H8.groupby("noise").off.mean().to_dict(), by_pred=H8.groupby("pred").off.mean().to_dict(),
                 frac_off_slin_mis_or_LN_or_Mult=float(H8[(H8.pred == "slin_mis") | H8.noise.isin(["LN", "Mult"])].off.mean()))

# ---------------------------------------------------------------- H9 local adaptivity
H9 = []
for cid, c in cells[(cells.noise == "DirHet") & (cells.ncal == 1000)].iterrows():
    m, lo, hi = paired("Dx", cid, "L2", "L2norm"); m2, lo2, hi2 = paired("D", cid, "L2", "L2norm")
    H9.append(dict(cell_id=cid, **c.to_dict(), Dx_L2=float(wide("Dx", cid, ["L2"])["L2"].mean()), Dx_L2norm=float(wide("Dx", cid, ["L2norm"])["L2norm"].mean()),
                   diff_Dx=m, lo=lo, hi=hi, supported=bool(lo > 0), diff_D=m2, lo_D=lo2, hi_D=hi2))
H9 = pd.DataFrame(H9); H9.to_csv(os.path.join(out, "H9_adaptive.csv"), index=False)
res["H9"] = dict(n=int(len(H9)), supported=int(H9.supported.sum()), verdict="supported" if H9.supported.sum() >= 7 else "not supported")

json.dump(res, open(os.path.join(out, "analysis.json"), "w"), indent=1, default=float)
print(json.dumps(res, indent=1, default=float))
