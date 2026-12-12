"""A' checks (issue #6), R7 and R8 (issue #7), R1/R4 by incumbent mode. All are exploratory and post hoc; every output row says so (column `label`); the pre-registered verdicts of verdicts.py are unchanged.
usage: aprime.py RAWDIR OUTDIR   reads RAWDIR/curves_*.csv (scripts/run_curves.py: caps 0.25...16 sigma on a sqrt(2) grid; own and common incumbent) and RAWDIR/r1c_*.csv (run_r1.py, R1_MODE=common).
Definitions. Breadth fraction kf = k/m of the cheapest plan with at most b*sigma_j per task; an infeasible plan counts as kf = 1 ('inf1', a lower bound) or the target is dropped ('matched': feasible under every rule of both
families at that b). Mean family: mean, z-mean (OLLB m=39: the hierarchical mean `meanh` and z-mean; the flat mean is a second row set); median-type: median, plurality, Copeland. Gap = kf(median-type) - kf(mean family),
paired per target. Targets already first under any compared rule are dropped. Units of resampling: HELM subsets: the subset draw (m = 57: the target); full HELM board and OLLB: the target family.
Outputs: aprime_gap_curve.csv, aprime_slopes.csv (slope over ln m of the median-type/mean-type ratio and difference, k/m, depth per task in sigma units and in points), aprime_r7.csv (equivalence to +-0.05 per ln m),
aprime_crossover.csv, aprime_r8.csv, aprime_by_mode.csv (R1 and R4 by incumbent mode)."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from stats import cluster_mean_ci
from families import fam_map
RAW, OUT = sys.argv[1:3]
NB = int(os.environ.get("NBOOT", 2000))
LABEL = "exploratory, not pre-registered at first look (post hoc formulation)"
MED = ["median", "plurality", "copeland"]
BGRID = [round(0.25 * 2 ** (i / 2), 6) for i in range(13)]
REG = {"helmsub": "helm_subset", "helm": "helm_full", "m6raw": "ollb_bundled", "m39": "ollb_free"}
BOARDNAME = {"helm_subset": "helm_mmlu (subsets)", "helm_full": "helm_mmlu", "ollb_bundled": "ollb_bench_raw", "ollb_free": "ollb_sub"}


def load():
    parts = []
    for key, regime in REG.items():
        for mode in ("own", "common"):
            fs = sorted(glob.glob(f"{RAW}/curves_{key}_{mode}_s*.csv")) if key == "helmsub" else sorted(glob.glob(f"{RAW}/curves_{key}_{mode}.csv") + glob.glob(f"{RAW}/curves_{key}_{mode}_p*.csv"))
            if not fs: continue
            d = pd.concat([pd.read_csv(f) for f in fs]); d["regime"] = regime; d["mode"] = mode
            if key == "helmsub":
                d = d.drop_duplicates(["m_sub", "draw", "target", "rule", "b"]); d["cl"] = np.where(d.m_sub < 57, d.draw.astype(str), d.target.astype(str)); d["model"] = ""
            else:
                d["draw"] = -1; d["m_sub"] = d.m
                fam = fam_map("helm" if key == "helm" else key)[1]; d["cl"] = d.model.map(fam)
            parts.append(d)
    return pd.concat(parts, ignore_index=True)


C = load()
C["kf"] = np.where(C.feas_breadth, C.k_breadth / C.m, 1.0)
C["dsig"] = C.cost_depth / C.m           # depth per task, sigma units (the primary price unit of E2)
C["dpts"] = C.depth_pts / C.m            # depth per task, points
IDX = ["regime", "mode", "m", "draw", "target", "model", "cl", "b"]
W = C.pivot_table(index=IDX, columns="rule", values=["kf", "feas_breadth", "gap0", "dsig", "dpts"], aggfunc="first")
W.columns = [f"{a}|{r}" for a, r in W.columns]; W = W.reset_index()
FAMS = lambda regime: {"": (["meanh", "zmean"] if regime == "ollb_free" else ["mean", "zmean"])} | ({"flat": ["mean", "zmean"]} if regime == "ollb_free" else {})


def cols(W, kind, rules): return W[[f"{kind}|{r}" for r in rules]]


def cells(W, regime, meanf, a_rules):
    """Target-level quantities of a (mean family, comparison rules) pair; `ok` = no compared rule is already first, `matched` = ok and every compared rule is feasible at b."""
    d = W[W.regime == regime].copy(); allr = list(dict.fromkeys(meanf + a_rules))
    d["ok"] = (cols(d, "gap0", allr) > 0).all(axis=1); d["matched"] = d.ok & cols(d, "feas_breadth", allr).astype(bool).all(axis=1)
    d["kf_a"] = cols(d, "kf", a_rules).mean(axis=1); d["kf_m"] = cols(d, "kf", meanf).mean(axis=1)
    d["inf_a"] = 1 - cols(d, "feas_breadth", a_rules).astype(float).mean(axis=1); d["inf_m"] = 1 - cols(d, "feas_breadth", meanf).astype(float).mean(axis=1)
    for k in ("dsig", "dpts"):
        d[f"{k}_a"] = cols(d, k, a_rules).mean(axis=1); d[f"{k}_m"] = cols(d, k, meanf).mean(axis=1)
    return d


# ------------------------------------------------------------------------------------------------ A'.1 gap curve (+ share infeasible, matched gap, depth ratio)
rows = []
for regime in C.regime.unique():
    for fname, meanf in FAMS(regime).items():
        mf = "+".join(meanf) + (" (flat)" if fname == "flat" else "")
        for aname, a_rules in [("median-type", MED)] + [(r, [r]) for r in MED + ["min"]]:
            d = cells(W, regime, meanf, a_rules)
            for (mode, m, b), g in d.groupby(["mode", "m", "b"]):
                g = g[g.ok]
                if not len(g): continue
                base = dict(regime=regime, board=BOARDNAME[regime], mode=mode, m=int(m), b_sigma=b, mean_family=mf, rule_a=aname, n_targets=len(g), share_infeasible_mean_family=float(g.inf_m.mean()),
                            share_infeasible_median_type=float(g.inf_a.mean()), share_matched=float(g.matched.mean()), label=LABEL)
                e = cluster_mean_ci((g.kf_a - g.kf_m).values, [g.cl.values], nboot=NB // 2, seed=31)
                rows.append(dict(base, statistic="gap_k_over_m_inf1", value=e[0], ci_lo=e[1], ci_hi=e[2], n_clusters=e[3], n_used=len(g)))
                gm = g[g.matched]
                if len(gm) >= 2:
                    e = cluster_mean_ci((gm.kf_a - gm.kf_m).values, [gm.cl.values], nboot=NB // 2, seed=32)
                    rows.append(dict(base, statistic="gap_k_over_m_matched", value=e[0], ci_lo=e[1], ci_hi=e[2], n_clusters=e[3], n_used=len(gm)))
                    for k, nm in (("dsig", "log_depth_ratio_sigma_matched"), ("dpts", "log_depth_ratio_points_matched")):
                        ok = (gm[f"{k}_m"] > 0) & (gm[f"{k}_a"] > 0)
                        if ok.sum() >= 2:
                            e = cluster_mean_ci(np.log(gm[f"{k}_a"][ok] / gm[f"{k}_m"][ok]).values, [gm.cl[ok].values], nboot=NB // 2, seed=33)
                            rows.append(dict(base, statistic=nm, value=e[0], ci_lo=e[1], ci_hi=e[2], n_clusters=e[3], n_used=int(ok.sum())))
GC = pd.DataFrame(rows); GC.to_csv(f"{OUT}/aprime_gap_curve.csv", index=False)
print("gap curve rows", len(GC))


# ------------------------------------------------------------------------------------------------ slopes over ln m (HELM subsets): A'.2 and R7
def slope_boot(cellv, rng, nboot):
    """cellv: DataFrame(m, v) of cell values (one per subset draw). Slope of v on ln m; percentile CI by resampling cells within each m (the resampling of r4.py)."""
    cellv = cellv.dropna(); ms = sorted(cellv.m.unique())
    if len(ms) < 3: return np.nan, np.nan, np.nan, np.nan, np.nan, len(cellv)
    x = np.log(cellv.m.values); xm = x.mean(); sxx = ((x - xm) ** 2).sum(); s0 = ((x - xm) * cellv.v.values).sum() / sxx
    groups = [cellv.v.values[cellv.m.values == m] for m in ms]; xs = [np.log(m) - xm for m in ms]
    bs = np.zeros(nboot)
    for gi, (g, xv) in enumerate(zip(groups, xs)):
        pick = rng.integers(0, len(g), (nboot, len(g))); bs += xv * g[pick].sum(axis=1)
    bs /= sxx
    return s0, *np.percentile(bs, [2.5, 97.5]), *np.percentile(bs, [5, 95]), len(cellv)


SL = []; rng = np.random.default_rng(20260103)
for fname, meanf in FAMS("helm_subset").items():
    for aname, a_rules in [("median-type", MED)] + [(r, [r]) for r in MED + ["min"]]:
        d = cells(W, "helm_subset", meanf, a_rules)
        for mode in ("own", "common"):
            for b in BGRID:
                g0 = d[(d["mode"] == mode) & (d.b == b) & d.ok]
                for variant, g in (("inf1", g0), ("matched", g0[g0.matched])):
                    cell = g.groupby(["m", "draw"]).agg(kf_a=("kf_a", "mean"), kf_m=("kf_m", "mean"), da=("dsig_a", "mean"), dm=("dsig_m", "mean"), pa=("dpts_a", "mean"), pm=("dpts_m", "mean")).reset_index()
                    for stat, va, vm in (("k_over_m", "kf_a", "kf_m"), ("depth_sigma_per_task", "da", "dm"), ("depth_points_per_task", "pa", "pm")):
                        if variant == "inf1" and stat != "k_over_m": continue
                        for op in ("ratio", "diff"):
                            v = (cell[va] / cell[vm] if op == "ratio" else cell[va] - cell[vm]).replace([np.inf, -np.inf], np.nan)
                            r = slope_boot(pd.DataFrame(dict(m=cell.m, v=v)), rng, NB)
                            SL.append(dict(regime="helm_subset", mode=mode, mean_family=("+".join(meanf)), rule_a=aname, variant=variant, metric=stat, operation=op, b_sigma=b, slope_per_ln_m=r[0],
                                           ci_lo=r[1], ci_hi=r[2], ci90_lo=r[3], ci90_hi=r[4], n_cells=r[5], n_targets=len(g), label=LABEL))
SLd = pd.DataFrame(SL); SLd.to_csv(f"{OUT}/aprime_slopes.csv", index=False)
# R7: equivalence of the matched-feasible slopes to +-0.05 per ln m at b = 1, 2, 4 (95% interval inside the margin; the 90% interval, the TOST criterion, is also given)
r7 = SLd[(SLd.rule_a == "median-type") & (SLd.mean_family == "mean+zmean") & (SLd.b_sigma.isin([1.0, 2.0, 4.0]))].copy()
M = 0.05
r7["equiv_95"] = (r7.ci_lo > -M) & (r7.ci_hi < M); r7["equiv_90"] = (r7.ci90_lo > -M) & (r7.ci90_hi < M); r7["margin"] = M
r7.to_csv(f"{OUT}/aprime_r7.csv", index=False)
print(r7[(r7.variant == "matched") & (r7.mode == "own")][["metric", "operation", "b_sigma", "slope_per_ln_m", "ci_lo", "ci_hi", "equiv_95", "n_cells"]].round(3).to_string())


# ------------------------------------------------------------------------------------------------ A'.3 crossover budget and R8
def crossover(bs, g, tol=1e-9):
    """First budget at which the sign of the gap curve is opposite to its first non-zero sign (linear interpolation of the gap in log b); (nan, first sign) if it never flips."""
    s = np.where(np.abs(g) < tol, 0, np.sign(g)); nz = np.flatnonzero(s)
    if not len(nz): return np.nan, 0
    i0 = nz[0]
    for i in range(i0 + 1, len(g)):
        if s[i] == -s[i0]:
            f = g[i - 1] / (g[i - 1] - g[i]); return float(np.exp(np.log(bs[i - 1]) + f * (np.log(bs[i]) - np.log(bs[i - 1])))), int(s[i0])
    return np.nan, int(s[i0])


from lbprice.boards import load_helm, load_ollb
BOARDS = {"helm_full": load_helm(), "ollb_bundled": load_ollb("m6raw"), "ollb_free": load_ollb("m39")}
S0 = load_helm()["S"]


def headroom(regime, r):
    """Share of the available per-task headroom the mean family must use: G / sum_j w_j u_j(B) (w = 1/m, or the hierarchical weights on OLLB m=39), at B = ceilings and at b = 2 sigma."""
    if regime == "helm_subset": S = S0[:, [int(c) for c in r.cols.split()]]; w = np.full(S.shape[1], 1.0 / S.shape[1])
    else:
        b = BOARDS[regime]; S = b["S"]; w = b["w_h"] if regime == "ollb_free" else np.full(S.shape[1], 1.0 / S.shape[1])
    sig = S.std(axis=0); u = 100.0 - S[int(r.target)]
    return r.gap0 / (w * u).sum(), r.gap0 / (w * np.minimum(2.0 * sig, u)).sum()


PER = []
for regime in C.regime.unique():
    d = cells(W, regime, FAMS(regime)[""], MED)
    for (mode, m, draw, target, model, cl), g in d[d.ok].groupby(["mode", "m", "draw", "target", "model", "cl"]):
        g = g.sort_values("b"); bx, s0 = crossover(g.b.values, (g.kf_a - g.kf_m).values)
        PER.append(dict(regime=regime, mode=mode, m=int(m), draw=draw, target=target, cl=cl, b_cross=bx, first_sign=s0, share_matched_b=float(g.matched.mean())))
PER = pd.DataFrame(PER)
HM = []
for regime in C.regime.unique():
    mr = "meanh" if regime == "ollb_free" else "mean"
    sub = C[(C.regime == regime) & (C.rule == mr) & (C.b == BGRID[0])].copy(); sub["cols"] = sub["cols"].fillna("") if "cols" in sub else ""
    hh = sub.apply(lambda r: headroom(regime, r), axis=1, result_type="expand")
    HM.append(pd.DataFrame(dict(regime=regime, mode=sub["mode"].values, m=sub.m.values.astype(int), draw=sub.draw.values, target=sub.target.values, H_inf=hh[0].values, H_2=hh[1].values, Bstar_mean=sub.Bstar.values, G=sub.gap0.values)))
PER = PER.merge(pd.concat(HM), on=["regime", "mode", "m", "draw", "target"], how="left")
PER["label"] = LABEL; PER.to_csv(f"{OUT}/aprime_crossover_targets.csv", index=False)


def spear(x, y):
    ok = np.isfinite(x) & np.isfinite(y)
    return float(spearmanr(x[ok], y[ok]).statistic) if ok.sum() >= 4 and np.ptp(x[ok]) > 0 and np.ptp(y[ok]) > 0 else np.nan


R8, XO = [], []
rng8 = np.random.default_rng(88)
for (regime, mode, m), g in PER.groupby(["regime", "mode", "m"]):
    xb = g.b_cross.values; cen = np.where(np.isfinite(xb), xb, 1e3)
    # aggregate crossover of the mean gap curve
    dd = cells(W, regime, FAMS(regime)[""], MED); dd = dd[(dd["mode"] == mode) & (dd.m == m) & dd.ok]
    agg = dd.groupby("b").apply(lambda q: (q.kf_a - q.kf_m).mean(), include_groups=False)
    ax, s0 = crossover(agg.index.values, agg.values)
    XO.append(dict(regime=regime, mode=mode, m=int(m), n_targets=len(g), share_with_crossover=float(np.isfinite(xb).mean()), median_target_crossover_sigma=float(np.nanmedian(xb)) if np.isfinite(xb).any() else np.nan,
                   aggregate_crossover_sigma=ax, aggregate_first_sign=s0, median_Bstar_mean_sigma=float(np.nanmedian(g.Bstar_mean.replace(np.inf, np.nan))), median_H_inf=float(g.H_inf.median()), median_H_2sigma=float(g.H_2.median()), label=LABEL))
    cl = pd.factorize(g.cl)[0]; k = cl.max() + 1; grp = [np.flatnonzero(cl == c) for c in range(k)]
    for pred in ("H_inf", "H_2", "Bstar_mean"):
        y = g[pred].replace(np.inf, np.nan).values
        for version, x in (("targets with a crossover", np.where(np.isfinite(xb), xb, np.nan)), ("censored (no crossover = 1000 sigma)", cen)):
            r = spear(x, y); bs = []
            if k >= 3:
                for _ in range(NB // 4):
                    ix = np.concatenate([grp[c] for c in rng8.integers(0, k, k)]); bs.append(spear(x[ix], y[ix]))
            ok = np.isfinite(x) & np.isfinite(y)
            R8.append(dict(regime=regime, board=BOARDNAME[regime], mode=mode, m=int(m), predictor=pred, version=version, spearman=r, ci_lo=np.nanpercentile(bs, 2.5) if len(bs) and np.isfinite(bs).any() else np.nan,
                           ci_hi=np.nanpercentile(bs, 97.5) if len(bs) and np.isfinite(bs).any() else np.nan, n=int(ok.sum()), n_clusters=int(k), threshold=0.7, label=LABEL))
pd.DataFrame(XO).to_csv(f"{OUT}/aprime_crossover.csv", index=False); R8 = pd.DataFrame(R8); R8.to_csv(f"{OUT}/aprime_r8.csv", index=False)
print(pd.DataFrame(XO).round(2).to_string()); print(R8[R8["mode"] == "own"].round(2).to_string())


# ------------------------------------------------------------------------------------------------ R1 and R4 by incumbent mode
import r4
from r1lib import r1_detail
BM = {"helm": "helm_mmlu", "m6raw": "ollb_bench_raw", "m39": "ollb_sub"}
rows = []
own1 = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RAW}/r1_*.csv"))]); com1 = [pd.read_csv(f) for f in sorted(glob.glob(f"{RAW}/r1c_*.csv"))]
for mode, r1 in (("own", own1), ("common", pd.concat(com1) if com1 else None)):
    if r1 is None: continue
    for x in r1_detail(r1, NB, BM, mode=mode):
        if x["c"] != 1.0 or x["rule"] not in MED: continue
        v = "supported" if x["share_more_breadth"] >= 0.8 and x["ci_lo"] > 0 else ("partial" if x["share_more_breadth"] >= 0.6 and x["ci_lo"] > 0 else "failed")
        rows.append(dict(R="R1", board=x["board"], mode=mode, rule=f"{x['rule']} vs {x['reference']}", statistic="share of targets needing more breadth fraction; mean diff in k/m (b = median B* of the mean family)", value=x["share_more_breadth"],
                         ci_lo=x["ci_lo"], ci_hi=x["ci_hi"], detail=f"mean diff {x['mean_diff_kfrac']:.3f}, n={x['n_targets']}, clusters={x['n_clusters']}, b={x['b_sigma']:.3f} sigma", verdict=v, label=LABEL))
for mode in ("own", "common"):
    s = SLd[(SLd["mode"] == mode) & (SLd.rule_a == "median-type") & (SLd.mean_family == "mean+zmean") & (SLd.variant == "inf1") & (SLd.operation == "ratio") & (SLd.metric == "k_over_m") & SLd.b_sigma.isin([1.0, 2.0, 4.0])].set_index("b_sigma")
    if len(s):
        prim = s.loc[2.0]; v = "failed" if not prim.ci_lo > 0 else ("supported" if all(s.ci_lo > 0) else "partial")
        rows.append(dict(R="R4", board="helm_mmlu (random subsets)", mode=mode, rule="median-type / mean-type", statistic="slope of breadth-fraction ratio vs ln m, b=2 sigma (infeasible = 1)", value=prim.slope_per_ln_m, ci_lo=prim.ci_lo, ci_hi=prim.ci_hi,
                         detail="b=1,2,4 sigma: " + ", ".join(f"{b:g}: {s.loc[b].slope_per_ln_m:.3f} [{s.loc[b].ci_lo:.3f}, {s.loc[b].ci_hi:.3f}]" for b in s.index), verdict=v, label=LABEL))
    o = C[(C["mode"] == mode) & C.regime.isin(["ollb_bundled", "ollb_free"]) & C.b.isin([1.0, 2.0, 4.0])]
    if set(o.regime) == {"ollb_bundled", "ollb_free"}:
        r4.BYM.clear(); f = r4.ollb(o.assign(m_sub=o.m), "inf1"); f = f[f.rule_pair.str.contains("meanh") & (f.statistic == "ratio_m39_minus_m6") & f.rule_pair.str.startswith("median-type")].set_index("B_sigma")
        prim = f.loc[2.0]
        rows.append(dict(R="R4", board="ollb (m=39 free vs m=6 bundled)", mode=mode, rule="median-type / mean-type (meanh)", statistic="ratio at m=39 minus ratio at m=6, b=2 sigma (infeasible = 1)", value=prim.slope, ci_lo=prim.ci_lo, ci_hi=prim.ci_hi,
                         detail="b=1,2,4: " + ", ".join(f"{b:g}: {f.loc[b].slope:.3f} [{f.loc[b].ci_lo:.3f}, {f.loc[b].ci_hi:.3f}]" for b in f.index), verdict="supported" if prim.ci_lo > 0 else "failed", label=LABEL))
BMo = pd.DataFrame(rows); BMo.to_csv(f"{OUT}/aprime_by_mode.csv", index=False)
print(BMo[["R", "board", "mode", "rule", "value", "ci_lo", "ci_hi", "verdict"]].round(3).to_string())
