"""E4 (RQ2, RQ3): exact-free diagnostics from repeated runs and the equal-cost comparison.
Uses raw runs (phi_hat[C,N,R,d]) + exact references.  For each (model, model seed) configuration, explainer E and budget m:
 (a) noise-normalised top-3 gap: per instance, D_r = |phi_hat_r|_(3) - |phi_hat_r|_(4) over the R=30 runs;
     z_runs = mean_r D_r / sd_r D_r (no reference needed), z_exact = (|phi|_(3)-|phi|_(4)) / sd_r D_r.
 (b) repeated-run flags: the R runs are cut into G=R//r disjoint groups of r runs; flag score = 1 - mean pairwise Jaccard of the r
     top-3 sets (1 = disagreement); 'any_disagreement' flags groups whose top-3 sets are not all identical.  Targets: instance-level
     failure (p_top3_exact < 0.9, the pre-set rank criterion) and run-level failure (the group's first run has the wrong top-3 set).
     AUC with a cluster (model_seed, instance) bootstrap CI, pooled over model seeds.
 (c) equal cost: mean of r=3 runs at budget m (G=10 groups per instance) vs one run at budget 3m (R=30 runs), same pre-set criteria.
Outputs: results/e4_gap_{D}.parquet, results/e4_flags_{D}.csv, results/e4_equalcost_{D}.csv, results/e4_equalcost_instances_{D}.parquet"""
import argparse, glob, os, re, sys
import numpy as np
import pandas as pd
from scipy.stats import rankdata
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from shapreli.metrics import topk_mask, valid_topk

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--cache", default="/hutian/work/cache")
ap.add_argument("--raw", nargs="+", default=["/hutian/work/raw", "/hutian/work/raw_e4"])
ap.add_argument("--out", default="results")
ap.add_argument("--B", type=int, default=200)
ap.add_argument("--ests", nargs="+", default=["kernel", "permutation", "leverage"])
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
rng = np.random.default_rng(7)
ref = {os.path.basename(f)[len(a.dataset) + 1:-4]: np.load(f)["phi"] for f in glob.glob(f"{a.cache}/{a.dataset}_s*_*.npz")}
files = {}
for f in [g for r_ in a.raw for g in glob.glob(f"{r_}/{a.dataset}_*_m*.npz")]:
    est, m = re.match(rf".*/{a.dataset}_(.+)_m(\d+)\.npz", f).groups()
    files[(est, int(m))] = f


def load(est, m):
    z = np.load(files[(est, m)])
    return z["phi_hat"].astype(float), [str(c) for c in z["configs"]], z["n_eval"]


def auc(score, bad):
    """P(score of a failing item > score of a non-failing item), ties 1/2."""
    n1 = bad.sum()
    n0 = len(bad) - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    r = rankdata(score)
    return (r[bad].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def groups(x, r):
    """(N,R,...) -> (N,G,r,...) disjoint groups of r consecutive runs."""
    N, R = x.shape[:2]
    G = R // r
    return x[:, :G * r].reshape(N, G, r, *x.shape[2:])


def pair_jac_disagree(te):
    """te (N,G,r,d) bool top-3 masks -> mean pairwise Jaccard (N,G) and any-disagreement (N,G)."""
    r = te.shape[2]
    tf = te.astype(float)
    inter = np.einsum("ngrd,ngsd->ngrs", tf, tf)
    jac = inter / (6 - inter)
    iu = np.triu_indices(r, 1)
    return jac[..., iu[0], iu[1]].mean(-1), (jac[..., iu[0], iu[1]] < 1).any(-1)


def boot_auc(score, bad, unit, B):
    """cluster bootstrap over units (array of unit ids per item)."""
    u = np.unique(unit)
    idx = {k: np.where(unit == k)[0] for k in u}
    v = []
    for _ in range(B):
        s = rng.choice(u, len(u))
        ii = np.concatenate([idx[k] for k in s])
        v.append(auc(score[ii], bad[ii]))
    return np.nanquantile(v, [0.025, 0.975])


gap_rows, flag_rows, ec_rows, ec_inst = [], [], [], []
for est in a.ests:
    ms = sorted(m for (e, m) in files if e == est)
    for m in ms:
        ph, cfgs, used = load(est, m)
        items = []  # per (cfg) pooled arrays for flags
        per = {}
        for c, cfg in enumerate(cfgs):
            seed, model = int(cfg.split("_")[0][1:]), cfg.split("_")[1]
            phi = ref[cfg]
            N, R, d = ph[c].shape
            s = -np.sort(-np.abs(ph[c]), axis=-1)
            D = s[..., 2] - s[..., 3]
            sd = D.std(1, ddof=1)
            se = -np.sort(-np.abs(phi), axis=-1)
            te = topk_mask(ph[c], 3)
            tr = topk_mask(phi, 3)
            hit = (te == tr[:, None, :]).all(-1)  # (N,R)
            p = hit.mean(1)
            valid3 = valid_topk(phi, 3)
            gap_rows.append(pd.DataFrame(dict(
                dataset=a.dataset, model=model, model_seed=seed, explainer=est, budget=m, instance_id=np.arange(N),
                tie_excluded=~valid3,
                gap3_exact=se[:, 2] - se[:, 3], run_gap_mean=D.mean(1), run_gap_sd=sd,
                z_runs=D.mean(1) / np.maximum(sd, 1e-12), z_exact=(se[:, 2] - se[:, 3]) / np.maximum(sd, 1e-12),
                p_top3_exact=p, flip_prob=1 - p)))
            per[(model, seed)] = (te, hit, p, valid3)
        # (b) flags
        for model in sorted({k[0] for k in per}):
            ks = [k for k in per if k[0] == model]
            for r in (2, 3, 5):
                sc, bad_i, bad_r, unit, anyd = [], [], [], [], []
                for k in ks:
                    te, hit, p, valid = per[k]
                    jac, dis = pair_jac_disagree(groups(te, r))
                    G = jac.shape[1]
                    ok = np.repeat(valid[:, None], G, 1)
                    gh = groups(hit, r)[:, :, 0]
                    sc.append((1 - jac)[ok]); anyd.append(dis[ok])
                    bad_i.append(np.repeat((p < 0.9)[:, None], G, 1)[ok]); bad_r.append((~gh)[ok])
                    unit.append((np.arange(len(p))[:, None] + 100000 * k[1] + np.zeros((1, G), int))[ok])
                sc, anyd, bi, br, unit = map(np.concatenate, (sc, anyd, bad_i, bad_r, unit))
                for tgt, bad in (("instance_not_rank_reliable", bi), ("first_run_wrong", br)):
                    lo, hi = boot_auc(sc, bad, unit, a.B)
                    flag_rows.append(dict(dataset=a.dataset, model=model, explainer=est, budget=m, r_runs=r, target=tgt,
                                          n_items=len(sc), base_rate=bad.mean(), auc=auc(sc, bad), auc_lo=lo, auc_hi=hi,
                                          any_disagree_flag_rate=anyd.mean(),
                                          tpr_any_disagree=anyd[bad].mean() if bad.any() else np.nan,
                                          fpr_any_disagree=anyd[~bad].mean() if (~bad).any() else np.nan))
        # (c) equal cost, if 3m exists
        if (est, 3 * m) in files:
            ph3, cfg3, used3 = load(est, 3 * m)
            for c, cfg in enumerate(cfgs):
                assert cfg3[c] == cfg
                seed, model = int(cfg.split("_")[0][1:]), cfg.split("_")[1]
                phi = ref[cfg]
                nrm = np.linalg.norm(phi, axis=-1)
                tr = topk_mask(phi, 3)
                g = groups(ph[c], 3).mean(2)  # (N,G,d) average of 3 runs
                hit_a = (topk_mask(g, 3) == tr[:, None, :]).all(-1)
                rel_a = np.linalg.norm(g - phi[:, None, :], axis=-1) / np.maximum(nrm, 1e-12)[:, None]
                hit_s = (topk_mask(ph3[c], 3) == tr[:, None, :]).all(-1)
                rel_s = np.linalg.norm(ph3[c] - phi[:, None, :], axis=-1) / np.maximum(nrm, 1e-12)[:, None]
                valid = valid_topk(phi, 3)
                ec_inst.append(pd.DataFrame(dict(
                    dataset=a.dataset, model=model, model_seed=seed, explainer=est, budget_m=m, instance_id=np.arange(len(phi)),
                    tie_excluded=~valid, evals_avg3=3 * used[:].mean(1), evals_single3m=used3.mean(1),
                    p_top3_avg3=hit_a.mean(1), p_top3_single3m=hit_s.mean(1),
                    rel_l2_med_avg3=np.median(rel_a, 1), rel_l2_med_single3m=np.median(rel_s, 1))))

gap = pd.concat(gap_rows, ignore_index=True)
gap.to_parquet(f"{a.out}/e4_gap_{a.dataset}.parquet", index=False)
pd.DataFrame(flag_rows).to_csv(f"{a.out}/e4_flags_{a.dataset}.csv", index=False, float_format="%.5g")
# gap as a predictor of instance-level failure (rank criterion): AUC of -z (small normalised gap => failure)
zrows = []
for (model, est, m), g in gap.groupby(["model", "explainer", "budget"]):
    g = g[~g.tie_excluded]
    bad = (g.p_top3_exact < 0.9).to_numpy()
    unit = (g.model_seed * 100000 + g.instance_id).to_numpy()
    for col in ("z_runs", "z_exact"):
        sc = -g[col].to_numpy()
        lo, hi = boot_auc(sc, bad, unit, a.B)
        zrows.append(dict(dataset=a.dataset, model=model, explainer=est, budget=m, predictor=col, n=len(g), base_rate=bad.mean(),
                          auc=auc(sc, bad), auc_lo=lo, auc_hi=hi))
pd.DataFrame(zrows).to_csv(f"{a.out}/e4_gap_auc_{a.dataset}.csv", index=False, float_format="%.5g")
if ec_inst:
    ei = pd.concat(ec_inst, ignore_index=True)
    ei.to_parquet(f"{a.out}/e4_equalcost_instances_{a.dataset}.parquet", index=False)
    rows = []
    for (model, est, m), g in ei.groupby(["model", "explainer", "budget_m"]):
        v = g[~g.tie_excluded]
        n = len(v)
        idx = rng.integers(0, n, (2000, n))
        out = dict(dataset=a.dataset, model=model, explainer=est, budget_m=m, n_used=n, evals_avg3=v.evals_avg3.mean(), evals_single3m=v.evals_single3m.mean())
        pa = ((v.p_top3_avg3 >= 0.9) & (v.rel_l2_med_avg3 <= 0.10)).to_numpy(float)
        ps = ((v.p_top3_single3m >= 0.9) & (v.rel_l2_med_single3m <= 0.10)).to_numpy(float)
        for nm, x in (("frac_pass_avg3", pa), ("frac_pass_single3m", ps), ("mean_p_top3_avg3", v.p_top3_avg3.to_numpy()),
                      ("mean_p_top3_single3m", v.p_top3_single3m.to_numpy()), ("median_rel_l2_avg3", v.rel_l2_med_avg3.to_numpy()),
                      ("median_rel_l2_single3m", v.rel_l2_med_single3m.to_numpy())):
            out[nm] = np.median(x) if nm.startswith("median") else x.mean()
        for nm, x, y in (("diff_frac_pass", pa, ps), ("diff_mean_p_top3", v.p_top3_avg3.to_numpy(), v.p_top3_single3m.to_numpy())):
            dd = (x - y)[idx].mean(1)
            out[nm], out[nm + "_lo"], out[nm + "_hi"] = (x - y).mean(), *np.quantile(dd, [0.025, 0.975])
        rows.append(out)
    pd.DataFrame(rows).to_csv(f"{a.out}/e4_equalcost_{a.dataset}.csv", index=False, float_format="%.5g")
print("done", len(gap), len(flag_rows))
