"""Claim C3 / H3: does margin/SE predict instance inadequacy? usage: analyze_mechanism.py [RESULT_DIR]
Reads instance_results.parquet and cell_summary.csv (written by analyze_grid.py). Writes
  mechanism_auroc.csv      AUROC of each score for "instance inadequate at B", pooled and within cell, with clustered CIs
  mechanism_bins.csv       failure rate vs margin/SE bin (oracle and observable apart), for Fig 4
  variance_attribution.csv which factor separates adequate from inadequate instances (logistic regression, McFadden R^2)
Definitions (PREREG.md 'Changes' 2026-12-06): oracle margin/SE = (|phi*|_(3)-|phi*|_(4)) / pooled SD over the R runs of
the top-4 attributes of phi* at that B; observable margin/SE = the same gap computed on a 'split-half run' (the mean of two
independent runs at B/2, equal cost) over the SE from its two halves, SE_i = |a_i-b_i|/2 pooled over the top-4 attributes of the
split-half run; its outcome is the adequacy of that split-half run (eqcost2_p_adequate). Rows below the library default only
(cells that enumerate at the default are excluded: exact by construction), protocol F, Tier-1 explainers."""
import sys, os
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

resdir = sys.argv[1] if len(sys.argv) > 1 else str(__import__("pathlib").Path(__file__).resolve().parent.parent / "results")
inst = pd.read_parquet(os.path.join(resdir, "instance_results.parquet"))
cs = pd.read_csv(os.path.join(resdir, "cell_summary.csv"))
cs = cs[["dataset", "model", "explainer", "protocol", "m", "d", "exact_by_construction", "scale"]]
df = inst.merge(cs, on=["dataset", "model", "explainer", "protocol", "m"])
df = df[(df.protocol == "F") & (df.exact_by_construction == 0) & df.explainer.isin(["shap_default", "shap_l1off"])].copy()
df["cluster"] = df.dataset + "/" + df.model + "/" + df.explainer
df["ratio_oracle"] = df.margin_oracle / df.se_pooled.clip(lower=1e-12)
df["conf"] = np.abs(2 * df.prob - 1)
df["fail"] = (df.p_adequate < 0.9 - 1e-9).astype(int)
dfo = df.dropna(subset=["eqcost2_ratio_obs"]).copy()
dfo["fail_sh"] = (dfo.eqcost2_p_adequate < 0.9 - 1e-9).astype(int)
rng = np.random.default_rng(0)
N_BOOT = 500


def auc(y, s):
    return roc_auc_score(y, s) if 0 < y.sum() < len(y) else np.nan


def scores(d, outcome, ratio):
    """Scores oriented so that a higher score predicts inadequacy."""
    y = d[outcome].values
    rate_model = d.groupby("model")[outcome].transform("mean").values      # 'model class alone' (in-sample rate)
    return y, {"margin/SE": -np.log(d[ratio].clip(lower=1e-6).values), "confidence |2p-1|": -d.conf.values,
               "d": d.d.values.astype(float), "model class": rate_model,
               "budget log2(rows B)": -np.log2(d.rows_B.values), "budget m/d": -np.log(d.m.values / d.d.values)}   # experiment-repo#6 item 3


def clustered_boot(d, outcome, ratio, n_boot=N_BOOT):
    """Resample instances within cluster (cell), keeping all budgets of a drawn instance; returns AUROC draws per score."""
    groups = {c: g for c, g in d.groupby("cluster")}
    inst_ix = {c: [g.index[g.inst == i].values for i in g.inst.unique()] for c, g in groups.items()}
    draws = {}
    for b in range(n_boot):
        ix = np.concatenate([np.concatenate([inst_ix[c][j] for j in rng.integers(0, len(inst_ix[c]), len(inst_ix[c]))]) for c in inst_ix])
        y, sc = scores(d.loc[ix], outcome, ratio)
        for k, v in sc.items(): draws.setdefault(k, []).append(auc(y, v))
    return draws


rows = []
for name, d, outcome, ratio in (("oracle margin/SE (instance, run at B)", df, "fail", "ratio_oracle"),
                                ("observable margin/SE (split-half run at B)", dfo, "fail_sh", "eqcost2_ratio_obs")):
    if len(d) < 50: continue
    for scope, dd in (("all budgets below default", d),
                      ("library default only (stochastic cells)", d[d.is_default == 1]),
                      ("boundary stratum", d[d.stratum == 1])):
        if len(dd) < 50 or dd[outcome].nunique() < 2: continue
        y, sc = scores(dd, outcome, ratio)
        draws = clustered_boot(dd, outcome, ratio, n_boot=200 if scope != "all budgets below default" else N_BOOT)
        base = {k: auc(y, v) for k, v in sc.items()}
        PRE = ("confidence |2p-1|", "d", "model class")           # the comparators fixed in PREREG; budget scores are added beside (item 3 of experiment-repo#6)
        BUD = ("budget log2(rows B)", "budget m/d")
        best_alt = max(PRE, key=lambda k: np.nan_to_num(base[k], nan=-1))
        dd_ = np.array(draws["margin/SE"]) - np.array(draws[best_alt])
        best_bud = max(BUD, key=lambda k: np.nan_to_num(base[k], nan=-1))
        dd_b = np.array(draws["margin/SE"]) - np.array(draws[best_bud])
        for k in sc:
            lo, hi = np.nanpercentile(draws[k], [2.5, 97.5])
            rows.append(dict(version=name, scope=scope, score=k, auroc=base[k], ci_lo=lo, ci_hi=hi, n_rows=len(dd),
                             n_inst_cells=int(dd.groupby(["cluster", "inst"]).ngroups), fail_rate=float(dd[outcome].mean()),
                             margin_minus_best_alt=base["margin/SE"] - base[best_alt] if k == "margin/SE" else np.nan,
                             margin_minus_best_alt_lo=np.nanpercentile(dd_, 2.5) if k == "margin/SE" else np.nan,
                             margin_minus_best_alt_hi=np.nanpercentile(dd_, 97.5) if k == "margin/SE" else np.nan,
                             best_alt=best_alt if k == "margin/SE" else "",
                             margin_minus_budget=base["margin/SE"] - base[best_bud] if k == "margin/SE" else np.nan,
                             margin_minus_budget_lo=np.nanpercentile(dd_b, 2.5) if k == "margin/SE" else np.nan,
                             margin_minus_budget_hi=np.nanpercentile(dd_b, 97.5) if k == "margin/SE" else np.nan,
                             budget_comparator=best_bud if k == "margin/SE" else ""))
        # within-cell AUROC (average over cell x budget groups with both outcomes): isolates instance-level information
        w = []
        for _, g in dd.groupby(["cluster", "m"]):
            if 0 < g[outcome].sum() < len(g):
                w.append((auc(g[outcome].values, -np.log(g[ratio].clip(lower=1e-6).values)), auc(g[outcome].values, -g.conf.values)))
        if w:
            w = np.array(w)
            rows.append(dict(version=name, scope=scope + " [within cell x budget, mean over groups]", score="margin/SE", auroc=w[:, 0].mean(), n_rows=len(w)))
            rows.append(dict(version=name, scope=scope + " [within cell x budget, mean over groups]", score="confidence |2p-1|", auroc=w[:, 1].mean(), n_rows=len(w)))
pd.DataFrame(rows).to_csv(os.path.join(resdir, "mechanism_auroc.csv"), index=False)

# margin/SE after the budget (experiment-repo#6 item 3): nested logistic models of "instance inadequate", all budgets below the default, oracle margin/SE.
# AUROC and McFadden R^2 in-sample; the gain of margin/SE over B (and over B + controls) with a clustered bootstrap CI (instances resampled within cell).
def _fit(d, cols):
    X = d[cols].values.astype(float); X = (X - X.mean(0)) / np.maximum(X.std(0), 1e-9)
    lr = LogisticRegression(C=1e6, max_iter=2000).fit(X, d.fail.values)
    p = np.clip(lr.predict_proba(X)[:, 1], 1e-9, 1 - 1e-9); y = d.fail.values; p0 = y.mean()
    ll = (y * np.log(p) + (1 - y) * np.log(1 - p)).sum(); ll0 = (y * np.log(p0) + (1 - y) * np.log(1 - p0)).sum()
    return auc(y, p), 1 - ll / ll0


dz = df.copy(); dz["log_rows"] = np.log2(dz.rows_B); dz["log_ratio"] = np.log(dz.ratio_oracle.clip(lower=1e-6)); dz["log_md"] = np.log(dz.m / dz.d)
dz = pd.concat([dz, pd.get_dummies(dz[["model", "dataset", "explainer"]], dtype=float)], axis=1)
ctrl = [c for c in dz.columns if c.startswith(("model_", "dataset_", "explainer_"))]
SPECS = {"budget (log2 rows B)": ["log_rows"], "budget (log m/d)": ["log_md"], "margin/SE (oracle)": ["log_ratio"],
         "budget + margin/SE": ["log_rows", "log_ratio"], "controls (model, dataset, explainer)": ctrl,
         "controls + budget": ctrl + ["log_rows"], "controls + budget + margin/SE": ctrl + ["log_rows", "log_ratio"]}
GAIN = [("budget + margin/SE", "budget (log2 rows B)"), ("controls + budget + margin/SE", "controls + budget")]
groups = {c: g for c, g in dz.groupby("cluster")}
inst_ix = {c: [g.index[g.inst == i].values for i in g.inst.unique()] for c, g in groups.items()}
boot = []
for b in range(100):
    ix = np.concatenate([np.concatenate([inst_ix[c][j] for j in rng.integers(0, len(inst_ix[c]), len(inst_ix[c]))]) for c in inst_ix])
    db = dz.loc[ix]; r = {k: _fit(db, v) for k, v in SPECS.items()}
    boot.append(r)
ab = []
for k, v in SPECS.items():
    a, r2 = _fit(dz, v)
    ab.append(dict(model=k, auroc=a, mcfadden_r2=r2, n_rows=len(dz), fail_rate=float(dz.fail.mean())))
for full, base_ in GAIN:
    g_a = [r[full][0] - r[base_][0] for r in boot]; g_r = [r[full][1] - r[base_][1] for r in boot]
    ab.append(dict(model=f"gain of margin/SE: [{full}] - [{base_}]", auroc=_fit(dz, SPECS[full])[0] - _fit(dz, SPECS[base_])[0],
                   mcfadden_r2=_fit(dz, SPECS[full])[1] - _fit(dz, SPECS[base_])[1],
                   auroc_lo=np.percentile(g_a, 2.5), auroc_hi=np.percentile(g_a, 97.5), r2_lo=np.percentile(g_r, 2.5), r2_hi=np.percentile(g_r, 97.5), n_rows=len(dz)))
pd.DataFrame(ab).to_csv(os.path.join(resdir, "mechanism_after_budget.csv"), index=False)

# failure rate vs margin/SE bins (Fig 4)
edges = [0, 0.25, 0.5, 1, 2, 4, 8, np.inf]
bins = []
for name, d, outcome, ratio in (("oracle", df, "fail", "ratio_oracle"), ("observable", dfo, "fail_sh", "eqcost2_ratio_obs")):
    if len(d) == 0: continue
    b = pd.cut(d[ratio], edges, right=False)
    for k, g in d.groupby(b, observed=True):
        lo, hi = np.percentile([rng.choice(g[outcome].values, len(g)).mean() for _ in range(500)], [2.5, 97.5])
        bins.append(dict(version=name, bin=str(k), bin_lo=k.left, bin_hi=k.right, n=len(g), fail_rate=g[outcome].mean(), ci_lo=lo, ci_hi=hi))
pd.DataFrame(bins).to_csv(os.path.join(resdir, "mechanism_bins.csv"), index=False)

# variance attribution: which factor separates adequate from inadequate instances (all budgets below the default)
d = df.copy()
d["log_rows"] = np.log2(d.rows_B); d["log_ratio"] = np.log(d.ratio_oracle.clip(lower=1e-6))
facs = {"budget B": ["log_rows"], "model class": [c for c in ("model",)], "dataset (and d)": ["dataset"],
        "explainer": ["explainer"], "margin/SE (oracle)": ["log_ratio"], "confidence": ["conf"]}
X = pd.get_dummies(d[["log_rows", "model", "dataset", "explainer", "log_ratio", "conf"]], columns=["model", "dataset", "explainer"], dtype=float)
cols = {k: [c for c in X.columns if any(c == v or c.startswith(v + "_") for v in vs)] for k, vs in facs.items()}
y = d.fail.values


def mcf(cs_):
    if not cs_ or y.sum() in (0, len(y)): return 0.0
    Z = X[cs_].values; Z = (Z - Z.mean(0)) / np.maximum(Z.std(0), 1e-9)
    lr = LogisticRegression(C=1e6, max_iter=2000).fit(Z, y)
    p = np.clip(lr.predict_proba(Z)[:, 1], 1e-9, 1 - 1e-9)
    ll = (y * np.log(p) + (1 - y) * np.log(1 - p)).sum(); p0 = y.mean()
    ll0 = (y * np.log(p0) + (1 - y) * np.log(1 - p0)).sum()
    return 1 - ll / ll0 if ll0 != 0 else 0.0


if y.sum() not in (0, len(y)):
    allc = sum(cols.values(), []); full = mcf(allc)
    va = [dict(factor=k, mcfadden_r2_alone=mcf(c), mcfadden_r2_drop_one=full - mcf([x for x in allc if x not in c]), mcfadden_r2_full=full,
               n_rows=len(d)) for k, c in cols.items()]
    pd.DataFrame(va).to_csv(os.path.join(resdir, "variance_attribution.csv"), index=False)
print("mechanism done")
