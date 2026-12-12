"""H4 verdicts from results/h4a_<board>.csv.gz and results/h4b_<board>.csv.gz -> results/h4_summary.json (Brief rev. 4 rules).
H4a predictive iff grouped-CV R^2 of [log gap, factor-score gap, residual norm, density(w=.25)] >= 0.5 and exceeds the gap-only baseline by >= 0.1.
H4b predictive iff |partial Spearman(rho1, D | m', n')| >= 0.3 and the blocked-CV R^2 gain over the (m', n')-only baseline is >= 0.1; positive sign = reversed."""
import sys, os, json
import numpy as np, pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from scipy.stats import rankdata

RULES = ["mean", "zmean", "median", "trimmed", "min", "borda", "plurality", "copeland"]
FLOOR = 0.1
R = "/hutian/repo/results/"


def oof(X, y, groups, folds=5):
    pred = np.zeros(len(y)); k = min(folds, len(set(groups)))
    for tr, te in GroupKFold(n_splits=k).split(X, y, groups):
        pred[te] = make_pipeline(StandardScaler(), LinearRegression()).fit(X[tr], y[tr]).predict(X[te])
    return pred


def r2(y, p):
    return float(1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum())


def boot_groups(y, p0, p1, groups, B=500, seed=0):
    rng = np.random.default_rng(seed); ug = np.unique(groups); idx = {g: np.where(groups == g)[0] for g in ug}; out = []
    for _ in range(B):
        sel = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))])
        out.append((r2(y[sel], p0[sel]), r2(y[sel], p1[sel])))
    o = np.array(out); lo = lambda x: [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]
    return dict(base=lo(o[:, 0]), full=lo(o[:, 1]), gain=lo(o[:, 1] - o[:, 0]))


def h4a(board):
    d = pd.read_csv(R + f"h4a_{board}.csv.gz"); C = d[["cost_" + r for r in RULES]]
    ok = C.notna().all(axis=1); d, C = d[ok].reset_index(drop=True), C[ok].reset_index(drop=True)
    groups = d.group.values; d["lgap"] = np.log(d.gap)
    outs = {"D": np.log((C.max(axis=1) + FLOOR) / (C.min(axis=1) + FLOOR)).values}
    for r in RULES: outs["logcost_" + r] = np.log(C["cost_" + r].values + FLOOR)
    res = dict(n_targets=int(len(d)), n_groups=int(len(set(groups))), n_dropped_infeasible_or_timeout=int((~ok).sum()))
    for dens in ("dens25", "dens50"):
        full = ["lgap", "fgap", "resid", dens]
        for name, y in outs.items():
            if dens == "dens50" and name != "D": continue
            p0 = oof(d[["lgap"]].values, y, groups); p1 = oof(d[full].values, y, groups)
            e = dict(r2_gap_only=r2(y, p0), r2_full=r2(y, p1)); e["gain"] = e["r2_full"] - e["r2_gap_only"]
            e["predictive"] = bool(e["r2_full"] >= 0.5 and e["gain"] >= 0.1)
            if name == "D" and dens == "dens25": e["ci95_groups_bootstrap"] = boot_groups(y, p0, p1, groups)
            res[f"{name}__{dens}" if name == "D" else name] = e
    # coefficients of the full model on standardised features (descriptive)
    X = StandardScaler().fit_transform(d[["lgap", "fgap", "resid", "dens25"]].values)
    res["D_coef_std"] = dict(zip(["lgap", "fgap", "resid", "dens25"], map(float, LinearRegression().fit(X, outs["D"]).coef_)))
    return res


def partial_spearman(x, y, Z):
    rx, ry = rankdata(x), rankdata(y); Zr = np.column_stack([rankdata(z) for z in Z.T]); A = np.column_stack([np.ones(len(x)), Zr])
    ex = rx - A @ np.linalg.lstsq(A, rx, rcond=None)[0]; ey = ry - A @ np.linalg.lstsq(A, ey_ := ry, rcond=None)[0]
    return float(np.corrcoef(ex, ey)[0, 1]) if ex.std() > 0 and ey.std() > 0 else float("nan")


def h4b(board):
    d = pd.read_csv(R + f"h4b_{board}.csv.gz"); d = d[d.D.notna() & (d.n_ok >= 5)].reset_index(drop=True)
    res = dict(n_subboards=int(len(d)), m_sub=sorted(map(int, d.m_sub.unique())), n_sub=sorted(map(int, d.n_sub.unique())))
    ctrl = d[["m_sub", "n_sub"]].values.astype(float)
    if board == "ollb": ctrl = d[["n_sub"]].values.astype(float)
    ps = partial_spearman(d.rho1.values, d.D.values, ctrl); res["partial_spearman_rho1_D"] = ps
    rng = np.random.default_rng(0); bs = []
    for _ in range(1000):
        i = rng.integers(0, len(d), len(d)); bs.append(partial_spearman(d.rho1.values[i], d.D.values[i], ctrl[i]))
    res["partial_spearman_ci95"] = [float(np.nanpercentile(bs, 2.5)), float(np.nanpercentile(bs, 97.5))]
    res["rho1_range"] = [float(d.rho1.min()), float(d.rho1.max())]
    if d.block.nunique() > 1:  # held-out task sets: train on one pool's sub-boards, predict the other's
        y = d.D.values; p0 = np.zeros(len(y)); p1 = np.zeros(len(y))
        for b in d.block.unique():
            tr, te = (d.block != b).values, (d.block == b).values
            Xb = np.column_stack([d.m_sub, d.n_sub]).astype(float); Xf = np.column_stack([d.rho1, d.m_sub, d.n_sub]).astype(float)
            p0[te] = make_pipeline(StandardScaler(), LinearRegression()).fit(Xb[tr], y[tr]).predict(Xb[te])
            p1[te] = make_pipeline(StandardScaler(), LinearRegression()).fit(Xf[tr], y[tr]).predict(Xf[te])
        res["blocked_cv"] = dict(r2_baseline=r2(y, p0), r2_full=r2(y, p1), gain=r2(y, p1) - r2(y, p0))
        res["predictive"] = bool(abs(ps) >= 0.3 and res["blocked_cv"]["gain"] >= 0.1 and ps < 0)
        res["reversed"] = bool(ps >= 0.3 and res["partial_spearman_ci95"][0] > 0)
    else:
        res["blocked_cv"] = None; res["predictive"] = None; res["reversed"] = bool(ps >= 0.3 and res["partial_spearman_ci95"][0] > 0)
        res["note"] = "OLLB has m=6 columns (OLLB-fine not built): model-subset sub-boards only, no held-out task sets, H4b not testable here; descriptive."
    return res


if __name__ == "__main__":
    out = {}
    for board in ("helm", "ollb"):
        o = {}
        if os.path.exists(R + f"h4a_{board}.csv.gz"): o["H4a"] = h4a(board)
        if os.path.exists(R + f"h4b_{board}.csv.gz"): o["H4b"] = h4b(board)
        out[board] = o
    json.dump(out, open(R + "h4_summary.json", "w"), indent=1); print(json.dumps(out, indent=1))
