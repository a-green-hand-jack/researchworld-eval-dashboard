"""Per-run reliability metrics for one or more cell files (output of run_cell.py).

Usage: python analyze.py ../results/cell_*.npz --out ../results/tables/metrics.csv
Each row of the output is (cell, arm, budget, metric) with the mean over instances and a cluster-bootstrap
95% interval over instances. Instances are the unit; for pooled tables over model seeds, pass several cells.

shap's default KernelExplainer ignores the budget (its M is fixed by shap), so it is read from phi_default and
labelled budget="default"; it has no in-run SE.
"""
import argparse
import json
import os
import numpy as np
import pandas as pd

KS = (1, 3, 5)
EPS_TOL = (0.05, 0.1, 0.2)  # tolerance for the eps-tolerant top-k (Brief S1); 0.1 is the primary value
RELIABLE_TAUS = (0.8, 0.9, 1.0)  # rerun top-k agreement that makes an instance reliable; 0.9 is the primary value
RBO_P = 0.9
BOOT = 2000
# adverse outcome per dataset: +1 when the positive class is the adverse one (German: bad risk; Arrhythmia: arrhythmia),
# -1 when it is the favourable one (ACS: income above 50k, employed). The stress bed is synthetic: y = 1 is the
# positive class of its planted logit, read as the German convention; its adverse read-out supports nothing alone.
ADVERSE_SIGN = {"german": 1, "german_planted": 1, "arrhythmia": 1, "acs": -1, "acs_employment": -1}


def ranking(v):
    """Feature indices sorted by decreasing |v| (stable, so ties keep index order)."""
    return np.argsort(-np.abs(v), kind="stable")


def topk(v, k):
    return frozenset(ranking(v)[:k].tolist())


def topk_signed(v, k):
    """Top-k by the signed value (largest first): the features pushing furthest toward the adverse outcome."""
    return frozenset(np.argsort(-v, kind="stable")[:k].tolist())


def eps_correct(v, s, k, eps):
    """Set s is an eps-tolerant top-k of target v when every selected feature has |v| >= (1 - eps) c and every feature
    with |v| > (1 + eps) c is selected, where c = |v|_(k) (features within eps |v|_(k) of the cut are interchangeable)."""
    a = np.abs(v)
    c = np.sort(a)[::-1][k - 1]
    must = set(np.flatnonzero(a > (1 + eps) * c).tolist())
    ok_members = set(np.flatnonzero(a >= (1 - eps) * c).tolist())
    return len(s) == k and must <= s and s <= ok_members


def rbo_ext(s, t, p=RBO_P):
    """Rank-biased overlap for two full-length rankings (Webber et al. 2010, RBO_EXT at equal depth)."""
    k = len(s)
    overlap = np.array([len(set(s[:dd]) & set(t[:dd])) / dd for dd in range(1, k + 1)])
    return (overlap[-1] * p ** k) + ((1 - p) / p) * np.sum(overlap * p ** np.arange(1, k + 1))


def nogueira(sets, d, k):
    """Nogueira et al. (2018) chance-corrected stability of R top-k subsets over d features."""
    R = len(sets)
    Z = np.zeros((R, d))
    for r, s in enumerate(sets):
        Z[r, list(s)] = 1.0
    p = Z.mean(axis=0)
    sigma2 = (1.0 / d) * np.sum(p * (1 - p)) * R / (R - 1)
    chance = (k / d) * (1 - k / d)
    return 1.0 - sigma2 / chance


def instance_metrics(phi, se, target, sets_k, adv):
    """phi: (R, d) reruns of one instance and one arm/budget; se: (R, d) or None; target: (d,); adv: +1 or -1."""
    R, d = phi.shape
    out = {}
    tnorm = np.linalg.norm(target)
    out["rel_L2"] = np.mean(np.linalg.norm(phi - target, axis=1) / tnorm)
    out["RBO"] = np.mean([rbo_ext(ranking(phi[r]), ranking(target)) for r in range(R)])
    for k in KS:
        tk = topk(target, k)
        hit = np.array([topk(phi[r], k) == tk for r in range(R)], dtype=float)
        out[f"top{k}_set"] = hit.mean()
        # repeatability: agreement of the top-k sets of two independent reruns (no target needed)
        pairs = [sets_k[k][r] == sets_k[k][s] for r in range(R) for s in range(r + 1, R)]
        out[f"top{k}_pair_agree"] = np.mean(pairs)
        # reliable instance: its reruns agree on the top-k set for at least tau of the pairs (Outline s3; tau 0.9 primary)
        for tau in RELIABLE_TAUS:
            out[f"top{k}_reliable_{tau}"] = float(np.mean(pairs) >= tau - 1e-9)
        for eps in EPS_TOL:
            out[f"top{k}_eps{eps}_set"] = np.mean([eps_correct(target, sets_k[k][r], k, eps) for r in range(R)])
        # adverse-direction read-out: top-k by the signed value toward the adverse outcome
        adv_t = topk_signed(adv * target, k)
        out[f"top{k}_adverse_set"] = np.mean([topk_signed(adv * phi[r], k) == adv_t for r in range(R)])
        tidx = sorted(tk)
        sign_ok = np.array([np.all(np.sign(phi[r, tidx]) == np.sign(target[tidx])) for r in range(R)], dtype=float)
        out[f"top{k}_sign"] = sign_ok.mean()
        out[f"top{k}_nogueira"] = nogueira(sets_k[k], d, k)
        # repeatability minus accuracy on the same instance: > 0 when the reruns agree more often than they are right
        out[f"top{k}_repeat_minus_set"] = out[f"top{k}_pair_agree"] - out[f"top{k}_set"]
    # active features: nonzero attributions per run (shap's default zeroes the features its LARS path drops)
    out["n_nonzero"] = np.mean(np.sum(phi != 0, axis=1))
    if se is not None and np.all(np.isfinite(se)):
        # Plug-in margin: gap between the k-th and (k+1)-th |phi| in the same run, over its SE from the run's own SEs.
        for k in KS:
            gaps, segap, correct = [], [], []
            for r in range(R):
                rk = ranking(phi[r])
                a, b = rk[k - 1], rk[k]
                gaps.append(abs(phi[r, a]) - abs(phi[r, b]))
                segap.append(np.sqrt(se[r, a] ** 2 + se[r, b] ** 2))
                correct.append(topk(phi[r], k) == topk(target, k))
            gaps, segap, correct = np.array(gaps), np.array(segap), np.array(correct)
            out[f"top{k}_zplug_mean"] = np.mean(gaps / segap)
            out[f"top{k}_cover_1.96"] = np.mean(np.abs(phi - target) <= 1.96 * se)
            out[f"top{k}_correct_frac"] = correct.mean()
            out[f"top{k}_zplug_cells"] = (gaps / segap, correct)
        # In-run SE against the rerun spread: ratio of RMS(in-run SE) to rerun SD, median over features.
        sd = phi.std(axis=0, ddof=1)
        rms_se = np.sqrt(np.mean(se ** 2, axis=0))
        ok = sd > 0
        out["se_over_sd"] = np.median(rms_se[ok] / sd[ok]) if ok.any() else np.nan
    return out


def cluster_ci(vals, rng):
    """Mean and 95% bootstrap interval, resampling instances (the unit)."""
    vals = np.asarray(vals, dtype=float)
    vals = vals[np.isfinite(vals)]
    if len(vals) == 0:
        return np.nan, np.nan, np.nan
    idx = rng.integers(0, len(vals), size=(BOOT, len(vals)))
    boots = vals[idx].mean(axis=1)
    return vals.mean(), *np.quantile(boots, [0.025, 0.975])


def series(z, l1off=None):
    """(arm, budget, phi (n,R,d), se (n,R,d) or None, rows (n,R)) for every budget-aware arm and budget,
    then shap's default once, then the default with feature selection off (results/l1off, when present)."""
    arms, budgets = list(z["arms"]), list(z["budgets"])
    for a, arm in enumerate(arms):
        for b, M in enumerate(budgets):
            se = z["se"][:, a, b]
            yield arm, int(M), z["phi"][:, a, b], (None if np.all(np.isnan(se)) else se), z["rows"][:, a, b]
    if not np.all(np.isnan(z["phi_default"])):  # the R = 200 subset skips shap's default
        yield "kernel_default", "default", z["phi_default"], None, z["rows_default"]
    if l1off is not None:  # same coalitions and rows as the default, l1_reg = 0 (default_l1off.py)
        yield "kernel_default_l1off", "default", l1off["phi"], None, l1off["rows"]


def analyse(path, rng):
    z = np.load(path, allow_pickle=True)
    target = z["target"]
    n_inst = target.shape[0]
    cell = os.path.basename(path).replace(".npz", "")
    adv = ADVERSE_SIGN[json.loads(str(z["meta"]))["dataset"]]
    l1off_path = os.path.join(os.path.dirname(path), "l1off", os.path.basename(path))
    l1off = np.load(l1off_path) if os.path.exists(l1off_path) else None
    recs = []
    for arm, budget, phi, se, rows in series(z, l1off):
        R = phi.shape[1]
        # Other-instance null: how often a run of instance i matches the top-k set of instance j != i.
        null = {k: [] for k in KS}
        tops = {k: [topk(target[j], k) for j in range(n_inst)] for k in KS}
        for i in range(n_inst):
            sets_i = {k: [topk(phi[i, r], k) for r in range(R)] for k in KS}
            for j in range(n_inst):
                if i == j:
                    continue
                for k in KS:
                    null[k].append(np.mean([s == tops[k][j] for s in sets_i[k]]))
        for k in KS:
            recs.append(dict(cell=cell, arm=arm, budget=budget, metric=f"null_top{k}_set",
                             mean=np.mean(null[k]), lo=np.nan, hi=np.nan))
        per = {}
        for i in range(n_inst):
            sets_k = {k: [topk(phi[i, r], k) for r in range(R)] for k in KS}
            se_i = None if se is None else se[i]
            m = instance_metrics(phi[i], se_i, target[i], sets_k, adv)
            for key, val in m.items():
                per.setdefault(key, []).append(val)
            per.setdefault("rows_per_run", []).append(np.mean(rows[i]))
        for key, vals in per.items():
            if key.endswith("_cells"):
                continue
            mean, lo, hi = cluster_ci(vals, rng)
            recs.append(dict(cell=cell, arm=arm, budget=budget, metric=key, mean=mean, lo=lo, hi=hi))
        # Pooled z calibration over all instances and reruns for this arm and budget.
        for k in KS:
            cells = per.get(f"top{k}_zplug_cells", [])
            if not cells:
                continue
            zs = np.concatenate([c[0] for c in cells])
            ok = np.concatenate([c[1] for c in cells]).astype(float)
            for lo_z, hi_z, name in [(0, 1, "z<1"), (1, 2, "1<=z<2"), (2, 3, "2<=z<3"), (3, np.inf, "z>=3")]:
                sel = (zs >= lo_z) & (zs < hi_z)
                if sel.any():
                    recs.append(dict(cell=cell, arm=arm, budget=budget, metric=f"top{k}_correct_given_{name}",
                                     mean=ok[sel].mean(), lo=np.nan, hi=np.nan, n=int(sel.sum())))
    # global-importance control: the top-k of the mean |phi*| over instances, with no run at all
    gmean = np.mean(np.abs(target), axis=0)
    for k in KS:
        tops = [topk(target[i], k) for i in range(n_inst)]
        g = topk(gmean, k)
        recs.append(dict(cell=cell, arm="target", budget="global", metric=f"global_top{k}_set",
                         mean=np.mean([t == g for t in tops]), lo=np.nan, hi=np.nan))
    return recs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cells", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    recs = []
    for path in args.cells:  # a fresh generator per cell: each cell's intervals do not depend on which cells are passed
        recs += analyse(path, np.random.default_rng(0))
    df = pd.DataFrame(recs)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"wrote {len(df)} rows to {args.out}")


if __name__ == "__main__":
    main()
