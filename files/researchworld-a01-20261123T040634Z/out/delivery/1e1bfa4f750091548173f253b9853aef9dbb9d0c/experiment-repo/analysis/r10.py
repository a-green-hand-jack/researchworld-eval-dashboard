"""R10 (post hoc; idea-repo#10): does the discreteness of the median's required count explain the m-trend of the median-type/mean-type depth-per-task ratio?  Exploratory, not pre-registered at first look (post hoc formulation).
usage: r10.py RAWDIR OUTDIR   reads RAWDIR/r10_cells_{A,B,P}.csv (scripts/run_r10.py) and the observed curves RAWDIR/curves_helmsub_own_s*.csv (own incumbent); writes OUTDIR/r10.csv, r10_validation.csv.
Cell = one (m, subset draw): over targets that are not already first under any compared rule and feasible under all of them (matched), the mean per-task price (cost in sigma units / m) of the compared rule X
(median or min) and of the mean family (mean and z-mean averaged).  Statistics: slope over ln m of the cell ratio X/mean-family and of its log, of the log numerator and of the log denominator; per-m means of the cell values
are regressed on ln m with equal weight per m (m = 57, the full board, is one cell and carries no sampling noise); percentile CI from resampling cells within each m (NBOOT draws).
Tests (idea-repo#10): (a) the exact solver on many more draws ("simulated A", the draws 0..59 are those of the observed curves) predicts the observed slope; (c) slope restricted to m >= 20 and m >= 30 against the full range, with the
CI of the difference sub - full from the same resamples; (b) parity, every m = 5..13 (even m solved exactly for m <= 12); (d) subsets drawn with replacement (B), m up to 121.
Verdict rule fixed by idea-repo: supported if (a) the simulated slope lies in the observed slope's CI and (c) the m >= 20 slope is flatter than the full-range slope (difference CI excludes 0); otherwise unexplained."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
RAW, OUT = sys.argv[1:3]
NB = int(os.environ.get("NBOOT", 4000))
LABEL = "exploratory, not pre-registered at first look (post hoc formulation)"
RULES = ["mean", "zmean", "median", "min"]


def capname(c): return "inf" if str(c) == "inf" else str(int(float(c)))


def long_observed():
    fs = sorted(glob.glob(f"{RAW}/curves_helmsub_own_s*.csv"))
    d = pd.concat([pd.read_csv(f) for f in fs]); d = d[d.rule.isin(RULES)].drop_duplicates(["m_sub", "draw", "target", "rule", "b"])
    inf = d.drop_duplicates(["m_sub", "draw", "target", "rule"]).assign(cap="inf", cost=lambda x: x.depth_inf, feasible=lambda x: x.feas_inf)
    cap = d[d.b.isin([1.0, 2.0, 4.0])].assign(cap=lambda x: x.b.astype(str), cost=lambda x: x.cost_depth, feasible=lambda x: x.feas_depth)
    x = pd.concat([inf, cap])
    x["cap"] = x.cap.map(capname)
    return x[["m", "draw", "target", "rule", "cap", "cost", "feasible"]]


def cells(L, X, also=()):
    """L: long frame (m, draw, target, rule, cap, cost, feasible). Returns per (cap, m, draw): mean per-task price of X and of the mean family over matched targets."""
    L = L[L.rule.isin(["mean", "zmean", X, *also])].copy(); L["cap"] = L.cap.map(capname)
    W = L.pivot_table(index=["cap", "m", "draw", "target"], columns="rule", values=["cost", "feasible"], aggfunc="first")
    W.columns = [f"{a}|{r}" for a, r in W.columns]; W = W.reset_index()
    cs = [f"cost|{r}" for r in ("mean", "zmean", X, *also)]; fs = [f"feasible|{r}" for r in ("mean", "zmean", X, *also)]
    ok = W[fs].astype(bool).all(axis=1) & (W[cs].fillna(1) > 1e-9).all(axis=1)
    W = W[ok].copy()
    W["den"] = (W["cost|mean"] + W["cost|zmean"]) / 2 / W.m; W["num"] = W[f"cost|{X}"] / W.m
    g = W.groupby(["cap", "m", "draw"]).agg(num=("num", "mean"), den=("den", "mean"), n=("num", "size")).reset_index()
    g["ratio"] = g.num / g.den; g["log_ratio"] = np.log(g.ratio); g["log_num"] = np.log(g.num); g["log_den"] = np.log(g.den)
    return g


def slopes(g, stat, ranges, rng):
    """slope over ln m of the per-m means of `stat` for each m-range in `ranges` ({name: lo}), with percentile CIs and the CI of (range slope - full slope) from common resamples."""
    ms = np.array(sorted(g.m.unique())); vals = [g.loc[g.m == m, stat].replace([np.inf, -np.inf], np.nan).dropna().values for m in ms]
    keep = [i for i, v in enumerate(vals) if len(v)]; ms = ms[keep]; vals = [vals[i] for i in keep]
    boot = np.empty((NB, len(ms))); pt = np.array([v.mean() for v in vals])
    for i, v in enumerate(vals): boot[:, i] = v[rng.integers(0, len(v), (NB, len(v)))].mean(axis=1)
    x = np.log(ms); res = {}
    def sl(sel, y):
        xs = x[sel] - x[sel].mean(); return (y[..., sel] * xs).sum(axis=-1) / (xs ** 2).sum()
    full = np.ones(len(ms), bool); bf = sl(full, boot)
    for name, lo in ranges.items():
        sel = ms >= lo
        if sel.sum() < 2: continue
        b = sl(sel, boot); e = sl(sel, pt); dlt = b - bf
        res[name] = dict(slope=float(e), ci_lo=float(np.percentile(b, 2.5)), ci_hi=float(np.percentile(b, 97.5)), diff_vs_full=float(e - sl(full, pt)),
                         diff_ci_lo=float(np.percentile(dlt, 2.5)), diff_ci_hi=float(np.percentile(dlt, 97.5)), n_m=int(sel.sum()), n_cells=int(sum(len(vals[i]) for i in np.flatnonzero(sel))), m_lo=int(ms[sel].min()), m_hi=int(ms[sel].max()))
    return res


rng = np.random.default_rng(20260110)
RANGES = {"all m": 0, "m >= 20": 20, "m >= 30": 30}
sims = {s: pd.read_csv(f"{RAW}/r10_cells_{s}.csv") for s in "ABP" if os.path.exists(f"{RAW}/r10_cells_{s}.csv")}
obs = long_observed()
rows = []; VAL = []


def add(source, X, cap, stat, res, **kw):
    for rname, r in res.items():
        rows.append(dict(source=source, rule_X=X, cap_sigma=cap, statistic=stat, m_range=rname, **r, label=LABEL, **kw))


for X in ("median", "min", "median_cont"):
    sources = {} if X == "median_cont" else {"observed (curves, 60 draws per m)": cells(obs, X)}
    for s, d in sims.items():
        cs = cells(d, X, also=("median",) if X == "median_cont" else ())
        if s == "A":
            sources["simulated A (no replacement, up to 300 draws, fine odd grid)"] = cs
            sources["simulated A, observed grid and first 60 draws"] = cs[cs.m.isin([5, 9, 15, 25, 41, 57]) & (cs.draw < 60)]
            sources["simulated A, observed grid, all draws"] = cs[cs.m.isin([5, 9, 15, 25, 41, 57])]
            if X == "median_cont": sources["simulated A, observed grid and first 60 draws"] = cs[cs.m.isin([5, 9, 15, 25, 41, 57]) & (cs.draw < 60)]
        elif s == "B": sources["simulated B (WITH replacement, m up to 121)"] = cs
        elif s == "P": sources["simulated P (parity grid m = 5..13)"] = cs
    for name, cs in sources.items():
        for cap in ("inf", "1", "2", "4"):
            g = cs[cs.cap == cap]
            if not len(g): continue
            for stat in ("ratio", "log_ratio", "log_num", "log_den"):
                add(name, X, cap, stat, slopes(g, stat, RANGES, rng))
    # validation: simulated A (first 60 draws, observed grid) against the observed curves, cell by cell
    if "A" in sims:
        lo = long_observed(); ls = sims["A"].assign(cap=lambda x: x.cap.map(capname)); ls = ls[ls.m.isin([5, 9, 15, 25, 41, 57]) & (ls.draw < 60)]
        j = lo.merge(ls, on=["m", "draw", "target", "rule", "cap"], suffixes=("_obs", "_sim")); j = j[j.rule.isin(["mean", "zmean", "median", "min"])]
        j["abs_diff"] = (j.cost_obs - j.cost_sim).abs()
        for (rule, cap), q in j.groupby(["rule", "cap"]):
            VAL.append(dict(rule=rule, cap_sigma=cap, n=len(q), max_abs_diff=float(q.abs_diff.max()), share_within_1e6=float((q.abs_diff.fillna(0) < 1e-6).mean()), feasible_mismatch=int((q.feasible_obs != q.feasible_sim).sum())))
# (b) parity: per-m means of the cell log ratio regressed on ln m and an indicator of even m (m = 5..13), resampling cells within m
PAR = []
if "P" in sims:
    for X in ("median", "median_cont", "min"):
        for cap in ("inf", "2"):
            g = cells(sims["P"], X, also=("median",) if X == "median_cont" else ()); g = g[g.cap == cap]
            ms = np.array(sorted(g.m.unique())); vals = [g.loc[g.m == m, "log_ratio"].replace([np.inf, -np.inf], np.nan).dropna().values for m in ms]
            Xm = np.column_stack([np.ones(len(ms)), np.log(ms), (ms % 2 == 0).astype(float)])
            pinv = np.linalg.pinv(Xm); bt = np.empty((NB, 3))
            for b in range(NB): bt[b] = pinv @ np.array([v[rng.integers(0, len(v), len(v))].mean() for v in vals])
            e = pinv @ np.array([v.mean() for v in vals])
            PAR.append(dict(rule_X=X, cap_sigma=cap, slope_ln_m=e[1], slope_ci_lo=np.percentile(bt[:, 1], 2.5), slope_ci_hi=np.percentile(bt[:, 1], 97.5), even_minus_odd=e[2],
                            even_ci_lo=np.percentile(bt[:, 2], 2.5), even_ci_hi=np.percentile(bt[:, 2], 97.5), n_cells=int(sum(len(v) for v in vals)), m_values=" ".join(map(str, ms)), label=LABEL))
pd.DataFrame(PAR).to_csv(f"{OUT}/r10_parity.csv", index=False); print(pd.DataFrame(PAR).drop(columns=["label"]).round(3).to_string())
R = pd.DataFrame(rows); R.to_csv(f"{OUT}/r10.csv", index=False)
V = pd.DataFrame(VAL); V.to_csv(f"{OUT}/r10_validation.csv", index=False)
print(V.drop_duplicates().to_string() if len(V) else "no validation")
p = R[(R.rule_X == "median") & (R.statistic == "log_ratio") & (R.cap_sigma == "inf")]
print(p[["source", "m_range", "slope", "ci_lo", "ci_hi", "diff_vs_full", "diff_ci_lo", "diff_ci_hi", "n_cells"]].round(3).to_string())
