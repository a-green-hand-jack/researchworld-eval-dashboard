"""R11 (post hoc; idea-repo#10, Brief R11): is the m-trend of the median-type/mean-type price ratio a property of the OWN incumbent (the maximum over all other models' noisier aggregates at small m) rather than of the rule?  Exploratory, not pre-registered at first look (post hoc formulation).
usage: r11.py RAWDIR OUTDIR   reads RAWDIR/curves_helmsub_{own,common}_s*.csv (scripts/run_curves.py, same subset draws, same targets in both modes); writes OUTDIR/r11_slopes.csv, r11_levels.csv.
(i) slope over ln m of the log price ratio (per-task price = cost in sigma units / m; uncapped and caps 1, 2, 4 sigma) of median-type (median, plurality, Copeland) and of single rules over the mean family (mean, z-mean), over targets
    feasible under all five rules (mean, z-mean, median, plurality, Copeland; min rows: also feasible under min) and not already first under any compared rule, for the own and for the common incumbent (5 best others under the official
    mean score). Cell = one (m, subset draw); statistic = slope of the per-m means of the cell log-ratio on ln m (equal weight per m; m = 57 is the full board, one cell); percentile CI from resampling the subset draws within m, the SAME
    resampled draws for both modes, which also gives the CI of the common-minus-own difference and of the ratio common/own.
    Declared test: supported if |common slope| <= 1/2 |own slope| (point) and the common slope is outside the own-incumbent CI; refuted if the common slope lies inside the own-incumbent CI; partial otherwise.
(ii) levels: per (m, draw, target, rule in mean, median, min, z-mean) under each incumbent: the shortfall gap0 of the target to the strongest rival aggregate and the strongest rival's level above the mean aggregate of all other models, both in sigma units (points / mean task sd;
    z-mean aggregates are already in sigma units); slope over ln m of the log of the per-m mean of the cell means (same resampling)."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from lbprice import rules as R
from lbprice.e1 import incumbents
RAW, OUT = sys.argv[1:3]
NB = int(os.environ.get("NBOOT", 4000))
LABEL = "exploratory, not pre-registered at first look (post hoc formulation)"
MEANF = ["mean", "zmean"]; MEDT = ["median", "plurality", "copeland"]; FIVE = MEANF + MEDT
CAPS = ["inf", "1", "2", "4"]


def load(mode):
    fs = sorted(glob.glob(f"{RAW}/curves_helmsub_{mode}_s*.csv"))
    d = pd.concat([pd.read_csv(f) for f in fs]).drop_duplicates(["m_sub", "draw", "target", "rule", "b"])
    inf = d.drop_duplicates(["m_sub", "draw", "target", "rule"]).assign(cap="inf", cost=lambda x: x.depth_inf, feas=lambda x: x.feas_inf)
    cap = d[d.b.isin([1.0, 2.0, 4.0])].assign(cap=lambda x: x.b.map(lambda v: str(int(v))), cost=lambda x: x.cost_depth, feas=lambda x: x.feas_depth)
    x = pd.concat([inf, cap]); x["mode"] = mode
    S0 = pd.read_csv("data_proc/helm_mmlu_em.csv", index_col=0).values * 100.0
    sb = {c: S0[:, [int(v) for v in c.split()]].std(axis=0).mean() for c in x.cols.unique()}
    x["gs"] = np.where(x.rule == "zmean", x.gap0, x.gap0 / x.cols.map(sb))   # shortfall in sigma units (z-mean aggregates already are)
    return x[["mode", "m", "draw", "target", "rule", "cap", "cost", "feas", "gap0", "gs", "cols"]]


def cell_stats(L):
    """per (mode, cap, m, draw): mean per-task price (sigma/m) of each rule over the matched targets, for the five-rule set and for the set plus min."""
    L = L[L.rule.isin(FIVE + ["min"])].copy(); L["p"] = L.cost / L.m
    W = L.pivot_table(index=["mode", "cap", "m", "draw", "target"], columns="rule", values=["p", "feas", "gap0", "gs"], aggfunc="first")
    W.columns = [f"{a}|{r}" for a, r in W.columns]; W = W.reset_index()
    out = []
    for name, rs in (("five", FIVE), ("five+min", FIVE + ["min"])):
        ok = np.ones(len(W), bool)
        for r in rs: ok &= W[f"feas|{r}"].astype(bool).values & (W[f"gap0|{r}"].values > 0) & (W[f"p|{r}"].fillna(1).values > 1e-9)
        g = W[ok].groupby(["mode", "cap", "m", "draw"])[[f"p|{r}" for r in rs] + [f"gs|{r}" for r in rs]].mean().reset_index(); g.columns = [c.replace("p|", "") for c in g.columns]
        g["matched_set"] = name; g["n_cells_targets"] = W[ok].groupby(["mode", "cap", "m", "draw"]).size().values
        out.append(g)
    return pd.concat(out, ignore_index=True)


def derived(g):
    mf = g[MEANF].mean(axis=1); md = g[MEDT].mean(axis=1)
    d = pd.DataFrame({"log ratio median-type/mean-family": np.log(md / mf), "log ratio median/mean-family": np.log(g["median"] / mf), "log price mean-family": np.log(mf), "log price median": np.log(g["median"]),
                      "log price median-type": np.log(md)}, index=g.index)
    if "min" in g and g["min"].notna().any() and not g["min"].isna().all():
        d["log ratio min/mean-family"] = np.log(g["min"] / mf); d["log price min"] = np.log(g["min"])
    for r in ("mean", "zmean", "median", "min"):
        if r in g and f"gs|{r}" in g: d[f"log price per unit shortfall {r}"] = np.log(g[r] / g[f"gs|{r}"]); d[f"log shortfall {r} (matched targets)"] = np.log(g[f"gs|{r}"])
    return d


def per_m(vals):  # vals: dict m -> array
    return np.array([v.mean() for v in vals])


def slope(x, y):
    xs = x - x.mean(); return (y * xs).sum(axis=-1) / (xs ** 2).sum()


def joint(own, com, rng, min_m=0):
    """own, com: Series indexed by (m, draw). Align draws; resample draws within m (same draws in both modes). Returns dict with slopes and CIs."""
    j = pd.concat([own.rename("o"), com.rename("c")], axis=1).replace([np.inf, -np.inf], np.nan).dropna().reset_index()
    j = j[j.m >= min_m]; ms = np.array(sorted(j.m.unique()))
    if len(ms) < 3: return None
    O = [j.o.values[j.m.values == m] for m in ms]; C = [j.c.values[j.m.values == m] for m in ms]
    bo = np.empty((NB, len(ms))); bc = np.empty((NB, len(ms)))
    for i in range(len(ms)):
        ix = rng.integers(0, len(O[i]), (NB, len(O[i]))); bo[:, i] = O[i][ix].mean(axis=1); bc[:, i] = C[i][ix].mean(axis=1)
    x = np.log(ms); so = slope(x, per_m(O)); sc = slope(x, per_m(C)); so_b = slope(x, bo); sc_b = slope(x, bc)
    pc = lambda v: (float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5)))
    ratio = sc / so if so != 0 else np.nan
    return dict(slope_own=float(so), own_lo=pc(so_b)[0], own_hi=pc(so_b)[1], slope_common=float(sc), common_lo=pc(sc_b)[0], common_hi=pc(sc_b)[1],
                diff_common_minus_own=float(sc - so), diff_lo=pc(sc_b - so_b)[0], diff_hi=pc(sc_b - so_b)[1],
                ratio_common_over_own=float(ratio), ratio_lo=pc(sc_b / so_b)[0], ratio_hi=pc(sc_b / so_b)[1], n_m=len(ms), n_cells=int(sum(len(v) for v in O)), m_values=" ".join(map(str, ms)),
                half_rule=bool(abs(sc) <= 0.5 * abs(so)), common_inside_own_ci=bool(pc(so_b)[0] <= sc <= pc(so_b)[1]))


def verdict(r):
    if r["common_inside_own_ci"]: return "refuted"
    return "supported" if r["half_rule"] else "partial"


rng = np.random.default_rng(20260111)
LO, LC = load("own"), load("common")
G = cell_stats(pd.concat([LO, LC]))
rows = []
for ms_name in ("five", "five+min"):
    for cap in CAPS:
        gg = G[(G.matched_set == ms_name) & (G.cap == cap)]
        dd = {md: derived(gg[gg["mode"] == md].set_index(["m", "draw"])) for md in ("own", "common")}
        for stat in dd["own"].columns:
            if ms_name == "five" and "min" in stat: continue
            if ms_name == "five+min" and "min" not in stat: continue
            if ms_name == "five+min" and "min" in stat and stat.startswith("log price per") is False and stat.startswith("log shortfall") is False and False: continue
            for lo, nm in ((0, "all m"), (20, "m >= 20")):
                r = joint(dd["own"][stat], dd["common"][stat], rng, lo)
                if r is None: continue
                rows.append(dict(statistic=stat, cap_sigma=cap, matched_set=ms_name, m_range=nm, **r, verdict_rule="common <= half of own and outside own CI" if stat.startswith("log ratio") else "", verdict=verdict(r) if stat.startswith("log ratio") else "", label=LABEL))
S = pd.DataFrame(rows); S.to_csv(f"{OUT}/r11_slopes.csv", index=False)
print(S[S.m_range == "all m"][["statistic", "cap_sigma", "slope_own", "own_lo", "own_hi", "slope_common", "common_lo", "common_hi", "ratio_common_over_own", "ratio_lo", "ratio_hi", "verdict", "n_cells"]].round(3).to_string())

# ---------------------------------------------------------------------------- (ii) levels
lv = []
for mode, L in (("own", LO), ("common", LC)):
    base = L.drop_duplicates(["m", "draw", "target", "rule"])
    S0 = pd.read_csv("data_proc/helm_mmlu_em.csv", index_col=0).values * 100.0
    for (m, draw), q in base.groupby(["m", "draw"]):
        cols = np.array([int(c) for c in q.cols.iloc[0].split()]); Sb = S0[:, cols]; sig = Sb.std(axis=0); sbar = sig.mean(); Aoff = Sb.mean(axis=1)
        As = {r: R.scores(Sb, r, **({"sigma": sig} if r == "zmean" else {})) for r in ("mean", "zmean", "median", "min")}
        for t in sorted(q.target.unique()):
            riv = np.delete(np.arange(Sb.shape[0]), t) if mode == "own" else incumbents(Aoff, t, 5); oth = np.delete(np.arange(Sb.shape[0]), t)
            for r, A in As.items():
                unit = 1.0 if r == "zmean" else sbar
                lv.append(dict(mode=mode, m=int(m), draw=int(draw), target=int(t), rule=r, shortfall=(A[riv].max() - A[t]) / unit, rival_above_field=(A[riv].max() - A[oth].mean()) / unit, field_sd=A[oth].std() / unit))
LV = pd.DataFrame(lv); LV.to_csv(f"{RAW}/r11_levels_cells.csv", index=False)
lr = []
for rule in ("mean", "zmean", "median", "min"):
    for stat in ("shortfall", "rival_above_field", "field_sd"):
        d = LV[(LV.rule == rule)]
        if stat == "shortfall": d = d[d[stat] > 0]
        c = d.groupby(["mode", "m", "draw"])[stat].mean().reset_index(); c = c[c[stat] > 0]; c["lg"] = np.log(c[stat])
        o = c[c["mode"] == "own"].set_index(["m", "draw"]).lg; cm = c[c["mode"] == "common"].set_index(["m", "draw"]).lg
        for lo, nm in ((0, "all m"), (20, "m >= 20")):
            r = joint(o, cm, rng, lo)
            if r: lr.append(dict(rule=rule, statistic=f"log {stat} (sigma units)", m_range=nm, **r, label=LABEL))
LR = pd.DataFrame(lr); LR.to_csv(f"{OUT}/r11_levels.csv", index=False)
print(LR[LR.m_range == "all m"][["rule", "statistic", "slope_own", "own_lo", "own_hi", "slope_common", "common_lo", "common_hi", "n_cells"]].round(3).to_string())

# ---------------------------------------------------------------------------- how often the two incumbents coincide (same strongest rival set => same cost)
j = LO.merge(LC, on=["m", "draw", "target", "rule", "cap"], suffixes=("_own", "_common"))
j["same_gap0"] = (j.gap0_own - j.gap0_common).abs() < 1e-9; j["same_cost"] = ((j.cost_own - j.cost_common).abs() < 1e-6) | (j.cost_own.isna() & j.cost_common.isna())
OV = j[j.cap == "inf"].groupby("rule").agg(n=("same_cost", "size"), share_same_gap0=("same_gap0", "mean"), share_same_cost=("same_cost", "mean")).reset_index()
OV.to_csv(f"{OUT}/r11_overlap.csv", index=False); print(OV.round(3).to_string())
