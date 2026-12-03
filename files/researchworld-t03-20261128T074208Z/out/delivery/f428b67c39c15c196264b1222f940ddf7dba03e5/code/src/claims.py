"""Claim-level aggregation of results/tables/instance_metrics.csv (one row per dataset, model, mseed, explainer, budget, instance, k).
Every interval is a cluster bootstrap (2000 resamples) over (dataset, model, mseed, instance) clusters, i.e. the instance is the unit,
never the R reruns of one instance. Outputs results/tables/c{1,2,3,5}_*.csv. Usage: python src/claims.py
  C1  heterogeneity: per-instance r_k (P[top-k correct]) vs the boundary z-score z = gap / sqrt(sd_j^2 + sd_{j+1}^2) of the run distribution
  C2  budget law: B*(x) = smallest budget with r_k >= 0.9; its spread over instances and its relation to 1/gap^2
  C3  yardstick: rerun agreement vs correctness vs chance 1/C(d,k)
  C5  default decomposition: shap KernelExplainer library default (l1_reg=num_features(10)) vs l1_reg=False at the same budget:
      relative bias and sd of phi-hat, top-k correctness; paired by instance
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from math import comb
import numpy as np, pandas as pd
from scipy.stats import norm, spearmanr

T = os.path.join(os.path.dirname(__file__), "..", "results", "tables")
NB = 2000
KEY = ["dataset", "model", "explainer", "budget", "k"]

def boot(x, stat=np.mean, seed=0):
    """cluster bootstrap CI for stat over the clusters in x (1-D array of per-cluster values)."""
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    if len(x) < 2: return (np.nan, np.nan)
    rng = np.random.RandomState(seed); s = [stat(x[rng.randint(0, len(x), len(x))]) for _ in range(NB)]
    return tuple(np.percentile(s, [2.5, 97.5]))

def load():
    df = pd.read_csv(os.path.join(T, "instance_metrics.csv"))
    # references that are themselves a noisy estimate (ref_method == unbiased_ref) cannot score the estimators: excluded unless --include-noisy-ref
    if "--include-noisy-ref" not in sys.argv: df = df[df.ref_method != "unbiased_ref"]
    df["cluster"] = df.dataset + "|" + df.model + "|" + df.mseed.astype(str) + "|" + df.inst.astype(str)
    df["chance"] = [1 / comb(int(d), int(k)) for d, k in zip(df.d, df.k)]
    return df

def c1_c3(df):
    cell, bins = [], []
    for key, g in df.groupby(KEY):
        r = g.r_k.values; cl = g.cluster.values
        lo, hi = boot(r)
        rho = spearmanr(g.z_true, r)[0] if g.z_true.notna().sum() > 3 else np.nan
        z = g.z_true.values
        pred = norm.cdf(np.clip(z, 0, None))                    # boundary-pair normal approximation for P[the pair is ordered correctly]
        cell.append(dict(zip(KEY, key), ref_method=g.ref_method.iloc[0], d=int(g.d.iloc[0]), n_cluster=len(g), mean_r=r.mean(), r_lo=lo, r_hi=hi,
                         mean_r_eps=g.r_k_eps.mean(), p10_r=np.quantile(r, 0.1), frac_r_lt_half=(r < 0.5).mean(), frac_r_lt_90=(r < 0.9).mean(),
                         spearman_z_r=rho, mean_pred_from_z=np.nanmean(2 * pred - 1) if len(pred) else np.nan,
                         chance=g.chance.iloc[0], agree=g.agree.mean(), nogueira=g.nogueira.mean(), sign_ok=g.sign_ok.mean(), rbo=g.rbo.mean(),
                         frac_consistent_but_wrong=((g.agree > 0.9) & (r < 0.5)).mean(), agree_minus_correct=(g.agree - r).mean(),
                         cost_rows=g.cost_rows.mean(), rel_l2=g.rel_l2.mean()))
        edges = [0, 0.5, 1, 2, 3, np.inf]
        for a, b in zip(edges[:-1], edges[1:]):
            m = (z >= a) & (z < b)
            if m.sum() >= 3:
                l, h = boot(r[m]); bins.append(dict(zip(KEY, key), z_lo=a, z_hi=b, n=int(m.sum()), mean_r=r[m].mean(), r_lo=l, r_hi=h))
    pd.DataFrame(bins).to_csv(os.path.join(T, "c1_zbins.csv"), index=False)
    c = pd.DataFrame(cell); c.to_csv(os.path.join(T, "c1_c3_cell.csv"), index=False); return c

def c2(df, thr=0.9):
    rows, per = [], []
    for key, g in df.groupby(["dataset", "model", "explainer", "k", "cluster"]):
        g = g.sort_values("budget"); ok = g[g.r_k >= thr]
        # B* defined only if the criterion holds at that budget and stays above at every larger one (monotone envelope)
        bstar = np.inf
        for b in g.budget.values:
            if (g[g.budget >= b].r_k >= thr).all(): bstar = b; break
        per.append(dict(zip(["dataset", "model", "explainer", "k", "cluster"], key), bstar=bstar, gap_rel=g.gap_rel.iloc[0], gap=g.gap.iloc[0],
                        bmax=g.budget.max(), nb=len(g), se_rel=g.se_rel.mean() if "se_rel" in g else np.nan))
    P = pd.DataFrame(per)
    for key, g in P.groupby(["dataset", "model", "explainer", "k"]):
        b = g.bstar.values; cens = ~np.isfinite(b); bb = np.where(cens, g.bmax.values * 4, b)   # censored: placed one grid step above the max
        lo = np.quantile(bb, 0.1); hi = np.quantile(bb, 0.9)
        x = np.log(1 / g.gap_rel.values ** 2); y = np.log(bb); ok = (~cens) & np.isfinite(x)
        slope = np.polyfit(x[ok], y[ok], 1)[0] if ok.sum() > 5 else np.nan
        rng = np.random.RandomState(0); sl = []
        for _ in range(500):
            ii = rng.randint(0, len(g), len(g)); o = ok[ii]
            if o.sum() > 5 and np.ptp(x[ii][o]) > 0: sl.append(np.polyfit(x[ii][o], y[ii][o], 1)[0])
        rho = spearmanr(x, y)[0] if len(g) > 3 else np.nan
        rows.append(dict(zip(["dataset", "model", "explainer", "k"], key), n_cluster=len(g), budgets_tried=int(g.nb.max()), thr=thr, frac_censored=cens.mean(),
                         frac_at_smallest=(b == df[(df.dataset == key[0]) & (df.model == key[1])].budget.min()).mean(),
                         bstar_q10=lo, bstar_med=np.median(bb), bstar_q90=hi, spread_q90_q10=hi / lo,
                         spearman_logb_vs_inv_gap2=rho, slope_logb_on_log_inv_gap2=slope,
                         slope_lo=np.percentile(sl, 2.5) if sl else np.nan, slope_hi=np.percentile(sl, 97.5) if sl else np.nan))
    R = pd.DataFrame(rows); R.to_csv(os.path.join(T, "c2_bstar.csv"), index=False); P.to_csv(os.path.join(T, "c2_bstar_instance.csv"), index=False); return R

def c3_floors(df):
    """E4: top-k agreement (probability that two independent draws give the same top-k set) across model retrains and across background
    resamples, for exact/TreeSHAP phi*, vs the rerun agreement of the budget-limited estimators (model seed 0, same instances)."""
    import glob, metrics as M
    rows = []
    for f in sorted(glob.glob(os.path.join(T, "..", "e4", "*.npz"))):
        ds, mo = os.path.basename(f)[:-4].split("__", 1); z = np.load(f, allow_pickle=True)
        d = z["retrain"].shape[-1]
        for k in (1, 3, 5):
            for name in ("retrain", "background"):
                A = z[name]                                              # (draws, n, d)
                ag = np.array([M.pair_agreement(A[:, i], k) for i in range(A.shape[1])])
                lo, hi = boot(ag); acc = z["acc"]
                rows.append(dict(dataset=ds, model=mo, k=k, source=name, budget=np.nan, agree=ag.mean(), lo=lo, hi=hi, n_cluster=len(ag), chance=1 / comb(d, k),
                                 **(dict(n_retrains=len(acc), acc_min=acc.min(), acc_max=acc.max(), acc_sd=acc.std(ddof=1)) if name == "retrain" else {})))
            # equal-accuracy sensitivity (review of v1, may 8): (a) retrains whose test accuracy is within 1 / 0.5 points of the median; (b) only pairs of retrains
            # whose test accuracies differ by <= 1 point (all 10 retrains used, pairs filtered); agreement per instance = mean over the admitted pairs
            acc = z["acc"]; A = z["retrain"]; mk = [M.topk_mask(A[j], k) for j in range(len(A))]
            for tol, lab in ((0.01, "retrain_eqacc"), (0.005, "retrain_eqacc_05")):
                keep = np.abs(acc - np.median(acc)) <= tol
                if keep.sum() >= 4:
                    ag = np.array([M.pair_agreement(A[keep][:, i], k) for i in range(A.shape[1])]); lo, hi = boot(ag)
                    rows.append(dict(dataset=ds, model=mo, k=k, source=lab, budget=np.nan, agree=ag.mean(), lo=lo, hi=hi, n_cluster=len(ag), n_retrains=int(keep.sum()),
                                     acc_min=acc[keep].min(), acc_max=acc[keep].max(), acc_sd=acc[keep].std(ddof=1), chance=1 / comb(d, k)))
            pr = [(a, b) for a in range(len(A)) for b in range(a + 1, len(A)) if abs(acc[a] - acc[b]) <= 0.01]
            if len(pr) >= 5:
                ag = np.array([np.mean([(mk[a][i] == mk[b][i]).all() for a, b in pr]) for i in range(A.shape[1])]); lo, hi = boot(ag)
                rows.append(dict(dataset=ds, model=mo, k=k, source="retrain_eqacc_pairs", budget=np.nan, agree=ag.mean(), lo=lo, hi=hi, n_cluster=len(ag), n_retrains=len(pr),
                                 acc_min=acc.min(), acc_max=acc.max(), acc_sd=acc.std(ddof=1), chance=1 / comb(d, k)))
            g = df[(df.dataset == ds) & (df.model == mo) & (df.mseed == 0) & (df.k == k)]
            for (ex, b), h in g.groupby(["explainer", "budget"]):
                lo, hi = boot(h.agree.values); rows.append(dict(dataset=ds, model=mo, k=k, source=ex, budget=b, agree=h.agree.mean(), lo=lo, hi=hi, n_cluster=len(h), chance=1 / comb(d, k)))
    R = pd.DataFrame(rows); R.to_csv(os.path.join(T, "c3_floors.csv"), index=False); return R

def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); m = len(p); adj = np.empty(m); run = 0
    for i, j in enumerate(o):
        run = max(run, (m - i) * p[j]); adj[j] = min(1, run)
    return adj

def c5(df):
    rows = []
    a = df[df.explainer == "kernel"]; b = df[df.explainer == "kernel_default"]
    m = a.merge(b, on=["dataset", "model", "mseed", "inst", "k", "budget"], suffixes=("_free", "_def"))
    for key, g in m.groupby(["dataset", "model", "budget", "k"]):
        d = int(g.d_free.iloc[0])
        rec = dict(zip(["dataset", "model", "budget", "k"], key), d=d, default_budget=bool(key[2] == 2 * d + 2048), n_cluster=len(g), ref_method=g.ref_method_free.iloc[0])
        for met in ["r_k", "rel_l2", "bias_rel", "sd_rel", "r_k_eps"]:
            diff = (g[met + "_def"] - g[met + "_free"]).values
            # error magnitudes are heavy-tailed (the unregularised library solve is ill-conditioned below ~d coalitions): medians for those
            st = np.mean if met.startswith("r_k") else np.median
            lo, hi = boot(diff, st); rng = np.random.RandomState(1)
            s = np.array([st(diff[rng.randint(0, len(diff), len(diff))]) for _ in range(NB)])
            rec.update({f"{met}_free": st(g[met + "_free"]), f"{met}_def": st(g[met + "_def"]), f"{met}_diff": st(diff), f"{met}_lo": lo, f"{met}_hi": hi,
                        f"{met}_p": min(1, 2 * min((s <= 0).mean(), (s >= 0).mean()) + 1 / NB)})
        rows.append(rec)
    R = pd.DataFrame(rows)
    if len(R): R["r_k_p_holm"] = holm(R.r_k_p.values); R["rel_l2_p_holm"] = holm(R.rel_l2_p.values)
    R.to_csv(os.path.join(T, "c5_default.csv"), index=False); return R

if __name__ == "__main__":
    df = load(); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
    c = c1_c3(df)
    print(c[(c.k == 3)][["dataset", "model", "explainer", "budget", "n_cluster", "mean_r", "r_lo", "r_hi", "p10_r", "frac_r_lt_half", "spearman_z_r", "chance", "agree", "frac_consistent_but_wrong"]].round(3).to_string())
    print(c2(df).round(3).to_string()); print(c5(df).round(3).to_string()); print(c3_floors(df).round(3).to_string())
