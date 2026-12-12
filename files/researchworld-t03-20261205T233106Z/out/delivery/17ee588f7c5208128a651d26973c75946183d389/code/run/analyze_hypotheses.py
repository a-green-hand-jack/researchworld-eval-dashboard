"""Outcomes of H1-H5 (PREREG section 3 with Changes (d), (j)) read off the delivered result files only.
usage: analyze_hypotheses.py [RESULT_DIR]   -> hypotheses.csv (long form: hypothesis, quantity, scope, value, detail) and a printed summary.
Every number is a function of cell_summary.csv, cell_curves.csv, mechanism_auroc.csv, floor_summary.csv in the same directory."""
import sys, os
import numpy as np, pandas as pd

res = sys.argv[1] if len(sys.argv) > 1 else str(__import__("pathlib").Path(__file__).resolve().parent.parent / "results")
cs = pd.read_csv(os.path.join(res, "cell_summary.csv"))
cc = pd.read_csv(os.path.join(res, "cell_curves.csv"))
ma = pd.read_csv(os.path.join(res, "mechanism_auroc.csv"))
fl = pd.read_csv(os.path.join(res, "floor_summary.csv"))
NONADD = ("rf", "xgb", "mlp")
out = []
def add(h, quantity, scope, value, detail=""):
    out.append(dict(hypothesis=h, quantity=quantity, scope=scope, value=value, detail=detail))

# stochastic default cells (Changes (d)); verdicts at the library-default budget, protocol F
dflt = cs[(cs.is_default == 1) & (cs.protocol == "F")]
sd = dflt[(dflt.exact_by_construction == 0) & (dflt.explainer == "shap_default")]
ccF = cc[(cc.protocol == "F") & (cc.default_stochastic == 1) & (cc.explainer == "shap_default")]

# ---- H1 -------------------------------------------------------------------------------------------------
for ex in ("shap_default", "shap_l1off"):
    s = dflt[(dflt.exact_by_construction == 0) & (dflt.explainer == ex) & dflt.model.isin(NONADD)]
    k = cc[(cc.protocol == "F") & (cc.default_stochastic == 1) & (cc.explainer == ex) & cc.model.isin(NONADD)]
    pairs = k.h1_global_top3_same_pair_share.mean()
    notsuff = int((s.verdict != "sufficient").sum())
    add("H1", "stochastic non-additive cells (RF/XGB/MLP, d>11)", ex, len(s), "; ".join(f"{r.dataset}/{r.model}={r.verdict}" for r in s.itertuples()))
    add("H1", "share of disjoint run pairs with the same global top-3 set (mean over cells)", ex, round(pairs, 4),
        "per cell: " + ", ".join(f"{r.dataset}/{r.model}={r.h1_global_top3_same_pair_share:.2f}" for r in k.itertuples()))
    add("H1", "cells whose verdict at the default is not 'sufficient'", ex, notsuff, f"of {len(s)}; threshold: at least half")
    add("H1", "H1 met (pairs >= 0.95 and not-sufficient >= half)", ex, int(pairs >= 0.95 and notsuff * 2 >= len(s)),
        "borderline cells count as not sufficient; descriptive if fewer than 4 cells")

# ---- H2 -------------------------------------------------------------------------------------------------
for ex in ("shap_default", "shap_l1off"):
    k = cc[(cc.protocol == "F") & (cc.explainer == ex) & cc.model.isin(NONADD)]
    sl = k.h2_slope_1mCap3.dropna()
    inr = int(((sl >= -0.6) & (sl <= -0.4)).sum())
    add("H2", "log-log slope of mean(1-Cap_3) vs m, non-additive cells: median [min, max]", ex, round(float(sl.median()), 3),
        f"[{sl.min():.2f}, {sl.max():.2f}] over {len(sl)} cells with a defined slope; {inr} in [-0.6,-0.4]")
    for scope, kk in (("all non-additive cells", k), ("stochastic non-additive cells (d>11)", k[k.default_stochastic == 1])):
        n_sp = int(kk.h2_B90_spread_ge10.sum())
        add("H2", "cells with 90th/10th percentile ratio of per-instance B-to-90% >= 10 (censored quantiles count)", f"{ex}, {scope}", n_sp,
            f"of {len(kk)}; threshold: at least half")
    sl2 = k[k.default_stochastic == 1].h2_slope_1mCap3.dropna()
    add("H2", "slope median over stochastic non-additive cells", ex, round(float(sl2.median()), 3), f"[{sl2.min():.2f}, {sl2.max():.2f}]")

# ---- H3 -------------------------------------------------------------------------------------------------
m = ma[ma.score == "margin/SE"]
for r in m.itertuples():
    if "within" in r.scope:
        alt = ma[(ma.version == r.version) & (ma.scope == r.scope) & (ma.score == "confidence |2p-1|")].auroc
        add("H3", "AUROC margin/SE (within cell x budget groups, mean) vs confidence", f"{r.version}; {r.scope}", round(r.auroc, 3), f"confidence {alt.iloc[0]:.3f}")
        continue
    alts = ma[(ma.version == r.version) & (ma.scope == r.scope) & (ma.score != "margin/SE")]
    alts_pre = alts[~alts.score.str.startswith("budget")]          # the comparators fixed in PREREG (h); budget-only predictors are reported on their own row below
    add("H3", "AUROC margin/SE and best alternative; difference with 95% CI", f"{r.version}; {r.scope}", round(r.auroc, 3),
        f"best alt {r.best_alt}={alts_pre.auroc.max():.3f}; diff {r.margin_minus_best_alt:.3f} [{r.margin_minus_best_alt_lo:.3f}, {r.margin_minus_best_alt_hi:.3f}]; >= 0.05: {int(r.margin_minus_best_alt_lo >= 0.05)}")
    if isinstance(r.budget_comparator, str) and r.budget_comparator:      # budget-only predictor beside the preregistered comparators (experiment-repo#6 item 3)
        add("H3", "AUROC margin/SE minus best budget-only predictor (log2 rows B or log m/d); difference with 95% CI", f"{r.version}; {r.scope}", round(r.auroc, 3),
            f"budget predictor {r.budget_comparator}={alts[alts.score == r.budget_comparator].auroc.iloc[0]:.3f}; diff {r.margin_minus_budget:.3f} [{r.margin_minus_budget_lo:.3f}, {r.margin_minus_budget_hi:.3f}]")

# ---- H4 (reworded, Changes (j)) -------------------------------------------------------------------------
l1 = cs[(cs.protocol == "F") & (cs.explainer == "shap_l1off") & (cs.exact_by_construction == 0)]
for ds in ("german", "german_oh", "arrhythmia"):
    x = l1[l1.dataset == ds]
    mmin = x.m.min()
    xm = x[x.m == mmin]
    for r in xm.itertuples():
        add("H4", "frac adequate at the smallest grid budget (shap_l1off, protocol F)", f"{ds}/{r.model}, m={r.m}", round(r.frac_adequate, 3),
            f"CI [{r.ci_lo:.3f}, {r.ci_hi:.3f}]; ci_lo>=0.99: {int(r.ci_lo >= 0.99)}")
lr = l1[(l1.model == "lr")]
for ds in ("german", "german_oh", "arrhythmia"):
    x = lr[lr.dataset == ds]; r = x[x.m == x.m.min()].iloc[0]
    others = l1[(l1.dataset == ds) & (l1.model != "lr") & (l1.m == r.m)].frac_adequate
    add("H4", "LR vs other models at the same smallest budget", ds, round(r.frac_adequate, 3), "others: " + ", ".join(f"{v:.3f}" for v in others))

for ds in ("german", "german_oh", "arrhythmia"):
    for mdl, g in l1[l1.dataset == ds].sort_values(["model", "m"]).groupby("model"):
        ok = g[g.frac_adequate >= 0.99]
        add("H4", "smallest grid budget with adequate fraction >= 0.99 (point value; shap_l1off, F)", f"{ds}/{mdl}",
            int(ok.m.min()) if len(ok) else -1, "grid: " + " ".join(f"{int(a)}:{b:.3f}" for a, b in zip(g.m, g.frac_adequate)))

# ---- H5 -------------------------------------------------------------------------------------------------
stoch_cells = {(r.dataset, r.model) for r in sd.itertuples()}
for ex in ("shap_default", "shap_l1off"):
    f = fl[(fl.explainer == ex) & fl.share_noise_le_floor.notna()]
    fs = f[[(r.dataset, r.model) in stoch_cells for r in f.itertuples()]]
    for r in fs.itertuples():
        add("H5", "share of instances with explainer-noise loss <= retrain-seed loss (default budget)", f"{ex} {r.dataset}/{r.model}", round(r.share_noise_le_floor, 3),
            f"CI [{r.ci_lo:.2f}, {r.ci_hi:.2f}]; worst-10% noise instances: {r.share_noise_le_floor_tail10:.2f}; mean noise loss {r.mean_noise_loss:.4f} vs seed loss {r.mean_seed_loss:.4f}; equal-accuracy seeds {r.n_equal_acc}/{r.n_seed_models}")
    ge75 = int((fs.share_noise_le_floor >= 0.75).sum()); tail_lt = int((fs.share_noise_le_floor_tail10 < 0.75).sum())
    add("H5", "stochastic cells with a seed floor: share >= 0.75 / tail < 0.75", ex, ge75, f"of {len(fs)} cells (floor run for German attribute level only; none for column-level German or Arrhythmia); tail<0.75 in {tail_lt}")
    fa = f
    add("H5", "all cells with a seed floor: share >= 0.75 / tail10 < 0.75", ex, int((fa.share_noise_le_floor >= 0.75).sum()), f"of {len(fa)} cells; tail<0.75 in {int((fa.share_noise_le_floor_tail10 < 0.75).sum())}; min share {fa.share_noise_le_floor.min():.2f}")

h = pd.DataFrame(out)
h.to_csv(os.path.join(res, "hypotheses.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 170); pd.set_option("display.max_rows", 300)
print(h.to_string())
