"""Turn raw attribution runs (results/<tag>/*.npz) into the delivered tables.

instance_agreement.parquet : one row per (dataset, model, model_seed, arm, n_coalitions, k, instance)
cell_summary.parquet       : per (dataset, model, model_seed, arm, n_coalitions, k, stratum, measure, threshold) with
                             cluster-bootstrap (over instances) CIs
"""
import glob, json, os, sys
import numpy as np, pandas as pd
from measures import run_vs_run, run_vs_ref, gaps, KS, TAUS

M_BG = 100
# short arm codes of the Outline: A_K = shap KernelExplainer as shipped, A_P = shap PermutationExplainer as shipped,
# B = clean paired Kernel SHAP (l1_reg off), D = antithetic permutation sampling, E = plain Monte-Carlo permutation sampling
ARM_NAME = {"B": "B", "D": "D", "E": "E", "A_kernel": "A_K", "A_perm": "A_P"}
MODEL_NAME = {"lr": "LR", "rf": "RF", "gbdt": "GBDT", "mlp": "MLP"}
REF_KIND = {"lr": "closed_form", "rf": "treeshap", "gbdt": "treeshap", "mlp": "enumeration"}


def load_cell(paths):
    """Merge the parts (ref / lo / def / big / A ...) of one (dataset, model, seed) cell."""
    zs = [np.load(p, allow_pickle=True) for p in paths]
    metas = [json.load(open(p.replace(".npz", ".json"))) for p in paths]
    meta = dict(metas[0]); meta["arms"] = {}
    for m in metas: meta["arms"].update(m["arms"])
    inst = max((z["inst"] for z in zs), key=len)
    fx = max((z["fx"] for z in zs), key=len)
    for z in zs:  # nested instance sets and identical retrained model across parts
        assert np.array_equal(z["inst"], inst[:len(z["inst"])]), "instance sets differ between parts"
        assert np.allclose(z["fx"], fx[:len(z["fx"])], atol=1e-6), "model differs between parts"
    exact = next((z["exact"] for z in zs if "exact" in z.files), None)
    phis = {k: z[k] for z in zs for k in z.files if k.startswith("phi__")}
    return meta, inst, exact, phis


def cell_rows(paths, r_sub=None, draw=None, light=False):
    """r_sub: use only r_sub of the R runs of every (instance, arm) that has more (the first r_sub when draw is None, otherwise a
    random subset of r_sub runs per instance, seeded by `draw`); `R` in the rows is then r_sub. light: only the measures the cell tests use."""
    meta, inst, exact, phis = load_cell(paths)
    d = meta["d"]; dataset, model, seed = meta["dataset"], meta["model"], meta["seed"]
    rows = []
    for key, arr in phis.items():
        _, arm, s = key.split("__"); s = int(s)
        N, R, _ = arr.shape
        if r_sub is not None and R > r_sub:
            if draw is None: arr = arr[:, :r_sub]
            else:
                rg = np.random.default_rng([draw, N, R, d, int(s)])
                arr = np.stack([arr[i][np.sort(rg.choice(R, r_sub, replace=False))] for i in range(N)])
            R = r_sub
        info = meta["arms"][f"{arm}__{s}"]
        ncoal = info["coalitions_per_run"]
        default_s = min(2 * d + 2048, 2 ** d - 2)
        enum_exact = (arm == "B" and s >= 2 ** d - 2) or (arm == "A_kernel" and d <= 11 and s <= 2 ** d - 2)
        is_def = (arm in ("A_kernel", "A_perm") and s == 0) or (arm in ("B", "D", "E") and s == default_s)
        for i in range(N):
            ref = exact[i] if (exact is not None and i < len(exact)) else None
            rr = run_vs_run(arr[i].astype(np.float64), ref=ref, light=light)
            rv = run_vs_ref(arr[i].astype(np.float64), ref) if ref is not None else {}
            gp = gaps(ref) if ref is not None else {}
            if ref is not None:  # SD over runs of the paired gap |phi|(k)-|phi|(k+1), features fixed by the reference order
                o = np.argsort(-np.abs(ref), kind="stable"); a = np.abs(arr[i].astype(np.float64))
            for k in KS:
                if k >= d: continue
                row = dict(dataset=dataset, model=MODEL_NAME[model], model_seed=seed, arm=ARM_NAME[arm],
                           n_coalitions=float(ncoal), budget_evals=float(ncoal) * M_BG, nominal_s=s,
                           is_default_budget=bool(is_def), enumerates_exactly=bool(enum_exact),
                           ref_kind=REF_KIND[model] if ref is not None else "none", R=R, d=d, instance=int(inst[i]),
                           k=k, top1_agree=rr["top1"], jaccard_k=rr.get(f"jac{k}"), setequal_k=rr.get(f"seteq{k}"),
                           nogueira_k=rr.get(f"nogueira{k}"), sign_agree_material=rr["sign_mat"], n_material=rr["n_mat"],
                           rbo=rr.get(f"rbo{k}"), kendall_tau=rr["tau"])
                if ref is not None:
                    row.update(gap_over_S=gp[f"gap{k}"], S=gp["S"],
                               top1_vs_truth=rv["top1_ref"], jaccard_vs_truth=rv[f"jac{k}_ref"],
                               setequal_vs_truth=rv[f"seteq{k}_ref"], rel_l2_vs_truth=rv["relL2"],
                               bias_rel_l2=rv["bias_relL2"], sign_vs_truth_material=rv["sign_mat_ref"])
                    for t in TAUS:
                        row[f"tied_t{int(round(t * 100)):03d}"] = gp[f"tied{k}_{t}"]
                    row["gap_run_sd_over_S"] = float(np.std(a[:, o[k - 1]] - a[:, o[k]], ddof=1) / gp["S"])
                    row["gap_se"] = row["gap_run_sd_over_S"] / np.sqrt(R)  # paired SE of the gap estimated from the R runs
                rows.append(row)
    return rows


def group_cells(files):
    cells = {}
    for f in files:
        cells.setdefault(os.path.basename(f).rsplit("__", 1)[0], []).append(f)
    return cells


def build_instance_table(files, **kw):
    rows = []
    for name, fs in sorted(group_cells(files).items()): rows += cell_rows(fs, **kw)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- summaries with CIs
PRIMARY = {1: ("top1_agree", 0.95), 3: ("jaccard_k", 0.8), 4: ("jaccard_k", 0.8), 5: ("jaccard_k", 0.8)}
THRESH = {"top1_agree": [0.8, 0.9, 0.95, 0.99], "jaccard_k": [0.6, 0.7, 0.8, 0.9], "setequal_k": [0.5, 0.8, 0.95],
          "top1_vs_truth": [0.95], "jaccard_vs_truth": [0.8]}   # *_vs_truth: share of instances whose run-vs-reference agreement clears the bar (bias)
CELL_PASS = 0.90
STRATA = ("all", "non_tied@0.01", "non_tied@0.02", "non_tied@0.05", "non_tied@0.10")
TIED_COL = {"non_tied@0.01": "tied_t001", "non_tied@0.02": "tied_t002", "non_tied@0.05": "tied_t005", "non_tied@0.10": "tied_t010"}
CI_METHOD = ("pass_share: exact Clopper-Pearson 95% interval of the share of instances (the cluster unit; one indicator per "
             "instance) -- the percentile bootstrap of a share is degenerate at 0 and 1, exactly where most cells sit; medians, means and "
             "effects: percentile 95% interval of B=2000 cluster-bootstrap resamples of instances (resampling unit = explained instance; "
             "instances are the same across budgets and arms); exceptions: doubling_effect and the adaptive-policy gain use B=1000, the E4 AUROC and "
             "precision intervals B=500")


def clopper_pearson(k, n, alpha=0.05):
    from scipy.stats import beta
    lo = 0.0 if k == 0 else beta.ppf(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(1 - alpha / 2, k + 1, n - k)
    return float(lo), float(hi)


def boot_ci(v, B=2000, seed=0, stat=np.mean):
    v = np.asarray(v, float)
    if len(v) == 0: return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(v), (B, len(v)))
    s = stat(v[idx], axis=1)
    return float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))


def cell_test(lo, hi, bar=CELL_PASS):
    """Outline section 3: pass if the CI lower end >= bar, fail if the upper end < bar, otherwise inconclusive."""
    return "pass" if lo >= bar else ("fail" if hi < bar else "inconclusive")


def cell_summary(df, strata=STRATA, B=2000):
    """Instances are the resampling unit (cluster bootstrap)."""
    keys = ["dataset", "d", "model", "model_seed", "arm", "n_coalitions", "k"]
    out = []
    for kv, g in df.groupby(keys):
        base = dict(zip(keys, kv))
        has_ref = "tied_t005" in g and g["tied_t005"].notna().any()
        n_non_tied = int((~g["tied_t005"].astype(bool)).sum()) if has_ref else None
        tied_share = float(g["tied_t005"].astype(bool).mean()) if has_ref else None
        for st in strata:
            if st == "all": gs = g
            else:
                col = TIED_COL[st]
                if col not in g or g[col].isna().all(): continue
                gs = g[~g[col].astype(bool)]
            if len(gs) == 0: continue
            rng = np.random.default_rng(0)
            idx = rng.integers(0, len(gs), (B, len(gs)))
            for meas, ths in THRESH.items():
                if meas not in gs or gs[meas].isna().all(): continue
                v = gs[meas].values.astype(float); vb = v[idx]
                med = float(np.median(v)); mb = np.median(vb, axis=1)
                for th in ths:
                    p = (v >= th - 1e-12).astype(float)
                    lo, hi = clopper_pearson(int(p.sum()), len(p))
                    out.append(dict(**base, stratum=st, measure=meas, threshold=th, n_instances=len(g), n_stratum=len(gs),
                                    n_non_tied=n_non_tied, tied_share=tied_share, R=int(g["R"].iloc[0]),
                                    pass_share=float(p.mean()), ci_lo=float(lo), ci_hi=float(hi),
                                    half_width=float((hi - lo) / 2), mean_agree=float(v.mean()), median_agree=med,
                                    med_lo=float(np.percentile(mb, 2.5)), med_hi=float(np.percentile(mb, 97.5)),
                                    is_default_budget=bool(g["is_default_budget"].iloc[0]),
                                    enumerates_exactly=bool(g["enumerates_exactly"].iloc[0]),
                                    budget_evals=float(g["budget_evals"].iloc[0]), nominal_s=int(g["nominal_s"].iloc[0]),
                                    ref_kind=g["ref_kind"].iloc[0]))
    return pd.DataFrame(out)


def add_verdicts(cs):
    """Pre-stated rule (Outline section 3): primary rows = non_tied@0.05 stratum, top-1 >=0.95 (k=1) and top-3 Jaccard >=0.8
    (k=3); the cell test is pass / fail / inconclusive from the CI of the pass share against 0.90."""
    cs = cs.copy()
    prim = cs.apply(lambda r: PRIMARY[int(r.k)][0] == r.measure and abs(PRIMARY[int(r.k)][1] - r.threshold) < 1e-9, axis=1)
    cs["is_primary"] = prim
    cs["cell_test"] = [cell_test(r.ci_lo, r.ci_hi) if (p and r.stratum == "non_tied@0.05") else None
                       for r, p in zip(cs.itertuples(), prim)]
    return cs


if __name__ == "__main__":
    tag = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else f"results/{tag}"
    files = sorted(glob.glob(f"results/{tag}/*.npz"))
    df = build_instance_table(files)
    df.to_parquet(f"{out}/instance_agreement.parquet", index=False)
    cs = add_verdicts(cell_summary(df))
    cs.to_parquet(f"{out}/cell_summary.parquet", index=False)
    print(len(df), len(cs))
