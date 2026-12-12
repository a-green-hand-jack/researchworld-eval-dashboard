"""Cell metrics, per-instance metrics, verdicts. Reads results/raw/*/inst*.npz; writes results/cell_metrics.csv, results/instance_metrics.csv, results/verdicts.csv"""
import sys, os, glob, json
import numpy as np, pandas as pd
rng = np.random.default_rng(0)
NBOOT = 1000
TOLS = (0.05, 0.10)

def topk_code(phi, k):
    """phi (..., d) -> integer code of the set of the top-k attributes by |phi| (bitmask)"""
    idx = np.argsort(-np.abs(phi), axis=-1)[..., :k]
    return (1 << idx).astype(np.int64).sum(-1)

def pair_flip_U(codes):
    """U-statistic P(two runs have different top-k sets) from R codes"""
    R = len(codes); _, c = np.unique(codes, return_counts=True)
    return 1.0 - (c * (c - 1)).sum() / (R * (R - 1))

def pair_relL2(P, refnorm):
    R = len(P); D = np.sqrt(((P[:, None, :] - P[None, :, :]) ** 2).sum(-1))
    return D[np.triu_indices(R, 1)].mean() / refnorm

def pair_sign(P):
    s = np.sign(P); R = len(P); eq = (s[:, None, :] == s[None, :, :]).mean(-1)
    return eq[np.triu_indices(R, 1)].mean()

def pair_tau(P):
    a = np.abs(P); d = a.shape[1]; iu = np.triu_indices(d, 1)
    S = np.sign(a[:, iu[0]] - a[:, iu[1]]); T = S @ S.T / S.shape[1]
    return T[np.triu_indices(len(P), 1)].mean()

def run_z(P, SE, k):
    """per-run gap/SE: (|phi|_(k) - |phi|_(k+1)) / sqrt(se_(k)^2 + se_(k+1)^2), attributes ordered by the run's own |phi|"""
    o = np.argsort(-np.abs(P), axis=1); a = np.take_along_axis(np.abs(P), o, 1); se = np.take_along_axis(SE, o, 1)
    return (a[:, k - 1] - a[:, k]) / np.sqrt(se[:, k - 1] ** 2 + se[:, k] ** 2 + 1e-300)

def zoracle(ref, SE, k):
    """reference gap over the noise of the run-mean SE for the reference ordering"""
    o = np.argsort(-np.abs(ref)); a = np.abs(ref)[o]; se = np.nanmean(SE, 0)[o]
    return float((a[k - 1] - a[k]) / np.sqrt(se[k - 1] ** 2 + se[k] ** 2 + 1e-300))

def boot_mean(v, nb=NBOOT):
    v = np.asarray(v); n = len(v)
    if n == 0: return np.nan, np.nan, np.nan
    bs = v[rng.integers(0, n, (nb, n))].mean(1)
    return v.mean(), *np.percentile(bs, [2.5, 97.5])

def material_flip(phi_run, ref, k, tol):
    """run top-k set differs from reference top-k set AND the exact gap between swapped attributes > tol*max|ref|; returns (flip, material)"""
    a = np.abs(ref); ia = set(np.argsort(-a)[:k]); ib = set(np.argsort(-np.abs(phi_run))[:k])
    if ia == ib: return 0, 0
    out_, in_ = list(ia - ib), list(ib - ia)
    gap = max(abs(a[i] - a[j]) for i in out_ for j in in_)
    return 1, int(gap > tol * a.max())

def load_cell(path):
    fs = sorted(glob.glob(f"{path}/inst*.npz"))
    return [dict(np.load(f)) for f in fs]

def main():
    cells = sorted(glob.glob("results/raw/*_*"))
    CM, IM = [], []
    for c in cells:
        ds, model = os.path.basename(c).rsplit("_", 1)
        recs = load_cell(c)
        if not recs: continue
        d = int(recs[0]["d"]); bud = recs[0]["budgets"]; dflt = int(recs[0]["default"])
        ests = [("E1", bi) for bi in range(len(bud))] + [("E2", bi) for bi in range(len(bud))] + ([("E1d", -1)] if "E1d_phi" in recs[0] else [])
        rows = {}
        for r in recs:
            ref = r["ref_exact"] if not np.isnan(r["ref_exact"]).any() else 0.5 * (r["ref_e1_0"] + r["ref_e1_1"])
            exact = not np.isnan(r["ref_exact"]).any()
            rn = max(np.linalg.norm(ref), 1e-12); srt = np.sort(np.abs(ref))[::-1]
            floor_l2 = np.linalg.norm(r["ref_e1_0"] - r["ref_e1_1"]) / rn
            floor_f3 = float(topk_code(r["ref_e1_0"], 3) != topk_code(r["ref_e1_1"], 3))
            for est, bi in ests:
                if est == "E1d": P, U = r["E1d_phi"], r["E1d_used"]; SE = None
                else: P, SE, U = r[f"{est}_b{bi}_phi"], r[f"{est}_b{bi}_se"], r[f"{est}_b{bi}_used"]
                m = dict(dataset=ds, model=model, d=d, est=est, bi=bi, n_coal=int(bud[bi]) if bi >= 0 else dflt, used=float(U.mean()),
                         evals=float(U.mean() * 100), stratum=r["stratum"], test_idx=int(r["test_idx"]), p=float(r["p"]), ref_exact=exact,
                         ref_floor_relL2=floor_l2, ref_floor_flip3=floor_f3, ref_norm=rn, max_ref=srt[0])
                for k in (1, 3):
                    codes = topk_code(P, k); m[f"q{k}"] = pair_flip_U(codes)
                    m[f"qref{k}"] = float((codes != topk_code(ref, k)).mean())
                    m[f"gap{k}"] = srt[k - 1] - srt[k]
                    for tol in TOLS:
                        fm = np.array([material_flip(P[j], ref, k, tol) for j in range(len(P))])
                        m[f"qref{k}_adj{int(tol*100)}"] = fm[:, 1].mean(); m[f"qref{k}_neartie{int(tol*100)}"] = (fm[:, 0] - fm[:, 1]).mean()
                m["degenerate_frac"] = float((np.linalg.norm(P - ref, axis=1) / rn > 100).mean())  # rank-deficient solves (see README)
                if SE is not None:
                    for k in (1, 3):
                        z = run_z(P, SE, k); m[f"z{k}_run_mean"] = float(z.mean()); m[f"z{k}_run_sd"] = float(z.std(ddof=1))
                        m[f"z{k}_oracle"] = zoracle(ref, SE, k)
                m["relL2_pair"] = pair_relL2(P, rn); m["relL2_ref"] = float(np.linalg.norm(P - ref, axis=1).mean() / rn)
                m["sign_agree"] = pair_sign(P); m["tau"] = pair_tau(P)
                m["bias_relL2"] = float(np.linalg.norm(P.mean(0) - ref) / rn)
                IM.append(m)
    IM = pd.DataFrame(IM); IM.to_csv("results/instance_metrics.csv", index=False)
    # cell level (pool stratum = random held-out sample; boundary stratum reported separately)
    keys = ["dataset", "model", "d", "est", "bi", "n_coal"]
    for strat in ["pool", "bound"]:
        for key, g in IM[IM.stratum == strat].groupby(keys):
            row = dict(zip(keys, key)); row.update(stratum=strat, n_inst=len(g), evals=g.evals.mean(), used=g.used.mean())
            for k in (1, 3):
                for q in (f"q{k}", f"qref{k}", f"qref{k}_adj5", f"qref{k}_adj10", f"qref{k}_neartie5"):
                    mu, lo, hi = boot_mean(g[q].values); row[q], row[q + "_lo"], row[q + "_hi"] = mu, lo, hi
                row[f"reliable{k}"] = bool(row[f"q{k}"] <= 0.05 and row[f"q{k}_hi"] <= 0.10)
                row[f"q{k}_p90"] = g[f"q{k}"].quantile(0.9); row[f"q{k}_p99"] = g[f"q{k}"].quantile(0.99)
                row[f"frac_q{k}_gt10"] = (g[f"q{k}"] > 0.10).mean()
            for q in ("relL2_pair", "relL2_ref", "sign_agree", "tau", "bias_relL2"):
                mu, lo, hi = boot_mean(g[q].values); row[q], row[q + "_lo"], row[q + "_hi"] = mu, lo, hi
            row["relL2_pair_median"] = g.relL2_pair.median(); row["degenerate_frac"] = g.degenerate_frac.mean()
            ge = g[g.ref_exact]  # R2 against an exact vector only
            row["n_inst_exact"] = len(ge)
            for k in (1, 3): row[f"qref{k}_exactonly"] = ge[f"qref{k}"].mean() if len(ge) else np.nan
            row["ref_exact_frac"] = g.ref_exact.mean(); row["ref_floor_relL2"] = g.ref_floor_relL2.mean(); row["ref_floor_flip3"] = g.ref_floor_flip3.mean()
            CM.append(row)
    CM = pd.DataFrame(CM); CM.to_csv("results/cell_metrics.csv", index=False)
    verdicts(CM)
    print(CM.groupby(["dataset", "model", "est"])[["q3", "relL2_pair"]].agg(["min", "max"]).round(3).to_string())

MIN_JUDGED = 10

def verdicts(CM):
    """H1a/H1b on the d>=12 cells at the library-default budget, pool (random) stratum; rows: E1 (l1_reg=False, row P), E1d (as deployed, row D), E2 (row P).
    H1a rejected if mean relative L2 >= 0.1 in at least half the cells; H1b rejected if every cell is reliable for both k=3 and k=1.
    A cell is 'undecided' for k when the point criterion and the CI disagree (mean<=0.05 but CI upper>0.10 / mean>0.05 but CI lower<=0.05... see code)."""
    out = []
    big = CM[(CM.d >= 12) & (CM.stratum == "pool") & (CM.n_inst >= MIN_JUDGED)]   # cells with fewer instances are not judged
    for est in ("E1", "E1d", "E2"):
        g = big[(big.est == est) & ((big.n_coal == big.d.map(lambda d: min(2 * d + 2048, 2 ** d - 2))) | (est == "E1d"))]
        if est != "E1d": g = g[g.n_coal == g.d.map(lambda d: min(2 * d + 2048, 2 ** d - 2))]
        if g.empty: continue
        n = len(g)
        h1a_frac = float((g.relL2_pair >= 0.1).mean())
        rel3 = g.reliable3.values; rel1 = g.reliable1.values
        undec3 = ((g.q3 <= 0.05) & (g.q3_hi > 0.10)) | ((g.q3 > 0.05) & (g.q3_lo <= 0.05))
        out.append(dict(est=est, n_cells=n, cells=";".join(g.dataset + "/" + g.model), frac_cells_relL2_ge_0p1=h1a_frac, H1a="rejected" if h1a_frac >= 0.5 else "not rejected",
                        n_reliable_k3=int(rel3.sum()), n_reliable_k1=int(rel1.sum()), n_undecided_k3=int(undec3.sum()),
                        H1b="rejected" if (rel3.all() and rel1.all()) else "not rejected", mean_q3=g.q3.mean(), mean_q1=g.q1.mean()))
    pd.DataFrame(out).to_csv("results/verdicts.csv", index=False)

if __name__ == "__main__":
    main()
