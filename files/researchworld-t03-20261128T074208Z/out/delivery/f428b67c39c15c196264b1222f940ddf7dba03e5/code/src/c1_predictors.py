"""C1 guard against 'C1 is just the CLT' (review must 4): does z predict single-run failure better than the raw gap or d?
Event: instance-level r_k < 0.9 (r_k = fraction of the R reruns whose top-k set equals the reference). Scores (higher = safer):
  z_true     gap / sqrt(sd_k^2 + sd_{k+1}^2), sd from the R reruns (oracle: needs reruns)
  z_plugin   single-run plug-in z of the unbiased estimator (median over runs), available at the same budget; for the other estimators it is the
             z of the companion unbiased run at the same (cell, budget, instance): what a user could compute from one run
  gap_rel    reference gap / max|phi*| (oracle, no variance)
  se_rel     in-run SE (unbiased estimator) / max|phi*| (lower = safer)
  obs_gap_rel_run0 / z_plugin1  the same two quantities from ONE run (run 0): observed gap / max|phi_hat| and the plug-in z of that run (feasible)
             (obs_gap_rel_med, z_plugin: medians over the R runs)
  d          dimension (constant inside a group; shown pooled over groups of the same budget level for completeness)
AUC = P(score of a non-failing instance > score of a failing one) within (dataset, model, explainer, budget, k) groups, 95 % CI by
bootstrap over (mseed, instance) clusters. python src/c1_predictors.py -> results/tables/c1_predictors.csv"""
import os, sys
import numpy as np, pandas as pd
from scipy.stats import rankdata
T = os.path.join(os.path.dirname(__file__), "..", "results", "tables")

def auc(score, fail):
    n1, n0 = fail.sum(), (~fail).sum()
    if n1 < 3 or n0 < 3: return np.nan
    r = rankdata(score); return (r[~fail].sum() - n0 * (n0 + 1) / 2) / (n0 * n1)

def main():
    m = pd.read_csv(f"{T}/instance_metrics.csv"); m = m[m.ref_method != "unbiased_ref"]
    m = m[m.tag.isin(["v1", "main", "v1p"])] if "tag" in m else m
    comp = m[m.explainer == "unbiased"][["dataset", "model", "mseed", "budget", "inst", "k", "z_plugin_med", "z_plugin_run0", "se_rel"]].rename(
        columns=dict(z_plugin_med="z_plugin_comp", z_plugin_run0="z_plugin_run0_comp", se_rel="se_rel_comp"))
    m = m.merge(comp, on=["dataset", "model", "mseed", "budget", "inst", "k"], how="left")
    m["z_plugin"] = np.where(m.explainer == "unbiased", m.z_plugin_med, m.z_plugin_comp); m["se_rel_f"] = np.where(m.explainer == "unbiased", m.se_rel, m.se_rel_comp)
    m["z_plugin1"] = np.where(m.explainer == "unbiased", m.z_plugin_run0, m.z_plugin_run0_comp)
    m["fail"] = m.r_k < 0.9; m["cl"] = m.mseed * 100000 + m.inst
    rng = np.random.RandomState(0); rows = []
    feats = {"z_true": 1, "z_plugin": 1, "gap_rel": 1, "se_rel_f": -1, "obs_gap_rel_med": 1, "obs_gap_rel_run0": 1, "z_plugin1": 1}
    for key, g in m.groupby(["dataset", "model", "explainer", "budget", "k"]):
        g = g.dropna(subset=["z_true"]); f = g.fail.values
        if f.sum() < 3 or (~f).sum() < 3: continue
        cl = g.cl.values; ucl = np.unique(cl); idx = {c: np.where(cl == c)[0] for c in ucl}
        for fn, sgn in feats.items():
            s = sgn * g[fn].values
            ok = np.isfinite(s)
            if ok.sum() < 20: continue
            a0 = auc(s[ok], f[ok]); bs = []
            for _ in range(200):
                ii = np.concatenate([idx[c] for c in rng.choice(ucl, len(ucl))]); ii = ii[ok[ii]]
                v = auc(s[ii], f[ii])
                if np.isfinite(v): bs.append(v)
            rows.append(dict(zip(["dataset", "model", "explainer", "budget", "k"], key), feature=fn, n=int(ok.sum()), n_fail=int(f[ok].sum()),
                             auc=a0, lo=np.percentile(bs, 2.5) if bs else np.nan, hi=np.percentile(bs, 97.5) if bs else np.nan))
    R = pd.DataFrame(rows); R.to_csv(f"{T}/c1_predictors.csv", index=False)
    P = R.pivot_table(index=["dataset", "model", "explainer", "budget", "k"], columns="feature", values="auc")
    P["n_fail"] = R.groupby(["dataset", "model", "explainer", "budget", "k"]).n_fail.first()
    pd.set_option("display.width", 220); pd.set_option("display.max_rows", 400)
    print(P.round(3).to_string())
    print("mean AUC by explainer, feature:\n", R.groupby(["explainer", "feature"]).auc.agg(["mean", "median", "count"]).round(3))
    # paired difference z_true - gap_rel and z_plugin - gap_rel across groups
    W = P.dropna(subset=["z_true", "gap_rel"]); print("groups z_true > gap_rel:", (W.z_true > W.gap_rel).mean(), "n", len(W), "mean diff", (W.z_true - W.gap_rel).mean())
    for a, b in (("z_plugin1", "obs_gap_rel_run0"), ("z_plugin", "obs_gap_rel_med")):
        W = P.dropna(subset=[a, b]); print(f"groups {a} > {b}:", (W[a] > W[b]).mean(), "n", len(W), "mean diff", (W[a] - W[b]).mean())
    W = P.dropna(subset=["z_plugin", "gap_rel"]); print("groups z_plugin > gap_rel:", (W.z_plugin > W.gap_rel).mean(), "n", len(W), "mean diff", (W.z_plugin - W.gap_rel).mean())

if __name__ == "__main__":
    main()
