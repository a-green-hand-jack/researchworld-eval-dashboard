"""Summaries: budget-to-criterion per cell (results/budget_to_criterion.csv) and the C3 yardstick (results/yardstick_summary.csv, results/yardstick_ratio.csv).
Yardstick: P(top-3 differs) between two models/backgrounds, U-statistic over all pairs of the K retrained models (bootstrap variants: those within the
Rashomon tolerance EPS in test AUC of the original) and over the K background draws; relative L2 = mean pairwise ||phi_a-phi_b|| / ||phi_orig||.
The explainer's own noise comes from the same instances' E1 / E1d default-budget runs (instance_metrics.csv)."""
import sys, os, glob
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module
rng = np.random.default_rng(2)
EPS = 0.01; NB = 1000

def topk_code(phi, k=3):
    idx = np.argsort(-np.abs(phi), axis=-1)[..., :k]; return (1 << idx).astype(np.int64).sum(-1)

def flip_matrix(PH):
    """PH (K, n_inst, d) -> F (n_inst, K, K): 1 if top-3 sets of models a, b differ at the instance; and L (n_inst, K, K) L2 distance"""
    C = topk_code(PH); F = (C[:, None, :] != C[None, :, :]).astype(float).transpose(2, 0, 1)
    L = np.sqrt(((PH[:, None] - PH[None, :]) ** 2).sum(-1)).transpose(2, 0, 1)
    return F, L

def pair_mean(F, ia=None, ib=None):
    K = F.shape[1]
    if ia is None: ia = np.arange(K)
    sub = F[:, ia][:, :, ia]; m = ia[:, None] != ia[None, :]
    return sub[:, m].mean(1)                                    # per instance

def boot_ci(F, kept, ii=None):
    """hierarchical bootstrap: instances and the kept models resampled; pairs of identical models skipped"""
    n, K, _ = F.shape; out = []
    for _ in range(NB):
        ia = rng.choice(kept, len(kept)); ii_ = rng.integers(0, n, n)
        out.append(pair_mean(F[ii_], ia).mean())
    return np.percentile(out, [2.5, 97.5])

def budget_to_criterion():
    CM = pd.read_csv("results/cell_metrics.csv"); CM = CM[CM.stratum == "pool"]; rows = []
    for (ds, model, est), g in CM.groupby(["dataset", "model", "est"]):
        if est == "E1d": continue
        g = g.sort_values("n_coal"); r = dict(dataset=ds, model=model, d=g.d.iloc[0], est=est, n_inst=g.n_inst.min())
        for k in (1, 3):
            ok = g[g[f"reliable{k}"]]
            r[f"first_reliable_n_coal_k{k}"] = ok.n_coal.min() if len(ok) else np.nan
            r[f"first_reliable_evals_k{k}"] = ok.evals.min() if len(ok) else np.nan
            r[f"reached_k{k}"] = bool(len(ok))
            # stays reliable at every larger budget in the sweep
            r[f"monotone_k{k}"] = bool(len(ok) and g[g.n_coal >= ok.n_coal.min()][f"reliable{k}"].all())
        rows.append(r)
    pd.DataFrame(rows).to_csv("results/budget_to_criterion.csv", index=False)

def yardstick():
    IM = pd.read_csv("results/instance_metrics.csv"); rows, ratio_rows = [], []
    store = {}
    for fn in sorted(glob.glob("results/yardstick/*_*.npz")):
        ds, model = os.path.basename(fn)[:-4].rsplit("_", 1); z = np.load(fn); ids = z["ids"]
        d = int(z["d"]); norm = np.linalg.norm(z["orig"][0], axis=1)           # per-instance ||phi_orig||
        res = {}
        for src in ("bg", "seed", "boot"):
            PH = z[src]; K = len(PH)
            auc = z.get("auc_" + src, None) if src != "bg" else None
            kept = np.arange(K) if auc is None else np.where(np.abs(auc - float(z["auc_orig"])) <= EPS)[0]
            F, L = flip_matrix(PH)
            for tag, kk in (("all", np.arange(K)), ("rashomon", kept)):
                if len(kk) < 2: q = np.full(len(ids), np.nan); lo = hi = l2 = np.nan
                else:
                    q = pair_mean(F, kk); lo, hi = boot_ci(F, kk); Lm = pair_mean(L, kk) / norm; l2 = Lm.mean()
                rows.append(dict(dataset=ds, model=model, d=d, source={"bg": "background_resample", "seed": "seed_retrain", "boot": "bootstrap_retrain"}[src], filter=tag,
                                 n_models_kept=len(kk), n_models=K, n_inst=len(ids), q3=np.nanmean(q), q3_lo=lo, q3_hi=hi, relL2=l2,
                                 note="LR is deterministic: seed-only retrain identical by construction" if (model == "lr" and src == "seed") else ""))
                res[(src, tag)] = (F, kk, q)
        # explainer rows on the same instances: floor at the yardstick's own budget (two runs) and default-budget runs from the sweep
        C0, C1 = topk_code(z["orig"][0]), topk_code(z["orig"][1])
        rows.append(dict(dataset=ds, model=model, d=d, source="explainer_floor_at_%d_coalitions" % int(z["NS"]), filter="-", n_models_kept=2, n_models=2, n_inst=len(ids), q3=float((C0 != C1).mean()),
                         relL2=float((np.linalg.norm(z["orig"][0] - z["orig"][1], axis=1) / norm).mean())))
        sub = IM[(IM.dataset == ds) & (IM.model == model) & (IM.stratum == "pool") & IM.test_idx.isin(ids)]
        for est, lab in (("E1d", "explainer_default_rowD"), ("E1", "explainer_default_rowP")):
            g = sub[sub.est == est]
            if est == "E1": g = g[g.n_coal == min(2 * d + 2048, 2 ** d - 2)]
            if len(g) == 0: continue
            e = g.set_index("test_idx").reindex(ids)
            rows.append(dict(dataset=ds, model=model, d=d, source=lab, filter="-", n_models_kept=np.nan, n_models=30, n_inst=int(e.q3.notna().sum()), q3=e.q3.mean(), relL2=e.relL2_pair.mean()))
            store[(ds, model, est)] = (e.q3.values, res)
    Y = pd.DataFrame(rows); Y.to_csv("results/yardstick_summary.csv", index=False)
    # ratio rho = mean explainer q3 / mean retraining q3 (bootstrap variant, Rashomon-filtered), equal weight per d>=12 cell; bootstrap over instances and models
    for est, lab in (("E1d", "rowD"), ("E1", "rowP")):
        for src in ("boot", "seed"):
            cells = [(k, v) for k, v in store.items() if k[2] == est and k[0] in ("german", "employment", "pubcov")]
            use = [(k, v[0], v[1][(src, "rashomon")]) for k, v in cells if len(v[1][(src, "rashomon")][1]) >= 2 and not np.isnan(v[0]).all()]
            if not use: continue
            def rho(draw):
                num, den = [], []
                for k, qe, (F, kk, q) in use:
                    n = len(qe)
                    ii = rng.integers(0, n, n) if draw else np.arange(n)
                    ia = rng.choice(kk, len(kk)) if draw else kk
                    num.append(np.nanmean(qe[ii])); den.append(pair_mean(F[ii], ia).mean())
                return np.mean(num) / np.mean(den) if np.mean(den) > 0 else np.nan, [a / b if b > 0 else np.nan for a, b in zip(num, den)]
            r0, per = rho(False); bs = np.array([rho(True)[0] for _ in range(NB)])
            ratio_rows.append(dict(explainer_row=lab, retrain_variant=src, n_cells=len(use), cells=";".join(f"{k[0]}/{k[1]}" for k, _, _ in use), rho=r0,
                                   lo=np.nanpercentile(bs, 2.5), hi=np.nanpercentile(bs, 97.5), per_cell_ratio=";".join("%.3f" % x for x in per),
                                   verdict="supported (<1)" if np.nanpercentile(bs, 97.5) < 1 else ("rejected (>=1)" if np.nanpercentile(bs, 2.5) >= 1 else "undecided")))
    pd.DataFrame(ratio_rows).to_csv("results/yardstick_ratio.csv", index=False)

if __name__ == "__main__":
    budget_to_criterion()
    if glob.glob("results/yardstick/*.npz"): yardstick()
