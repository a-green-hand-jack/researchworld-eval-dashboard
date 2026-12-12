"""Derived result tables from instance_agreement / cell_summary (Outline section 3 verdict rules, noise-vs-bias, budget-doubling effects).

All functions take the per-instance table `ia` (analyze.build_instance_table) and, where noted, `cs` (analyze.cell_summary).
Absent cells are absent rows."""
import numpy as np, pandas as pd
from analyze import clopper_pearson, cell_test, PRIMARY

DEFAULT_ARMS = ("A_K", "A_P")
ROLE = {"MLP": "sampling is the practice", "LR": "validation case", "RF": "validation case", "GBDT": "validation case"}
CONCL = {"top1": (1, "top1_agree", 0.95), "top3": (3, "jaccard_k", 0.8)}


def default_s(d): return min(2 * d + 2048, 2 ** d - 2)


def budget_label(arm, s, d, is_default, enumerates):
    ds = default_s(d)
    if is_default: return "default (exact)" if enumerates else "default"
    if arm == "A_K" and s > 0 and s == 4 * ds: return "4x default"
    if arm == "D" and s == 500: return "500 (A_P stand-in)"
    if s == 4 * ds: return "4x default"
    return f"{s / d:g}d"


def with_labels(df):
    df = df.copy()
    df["budget_label"] = [budget_label(a, s, d, i, e) for a, s, d, i, e in
                          zip(df["arm"], df["nominal_s"], df["d"], df["is_default_budget"], df["enumerates_exactly"])]
    return df


def _share(mask, ok):
    n = int(mask.sum())
    if n == 0: return (np.nan, np.nan, np.nan, 0)
    k = int((ok & mask).sum()); lo, hi = clopper_pearson(k, n)
    return k / n, lo, hi, n


def cell_tests(ia):
    """One row per (dataset, model, arm, budget cell): pass share, CI, test for top1, top3 (non-tied at tau=.05 for that k) and 'all'
    (both conclusions: instances non-tied at both k that pass both; test = pass if both pass, fail if either fails)."""
    ia = with_labels(ia)
    rows = []
    keys = ["dataset", "d", "model", "arm", "n_coalitions", "nominal_s", "budget_evals", "budget_label", "is_default_budget", "enumerates_exactly", "ref_kind"]
    for kv, g in ia.groupby(keys, dropna=False):
        base = dict(zip(keys, kv)); out = {}
        per = {}
        for name, (k, meas, th) in CONCL.items():
            gk = g[g["k"] == k].set_index("instance")
            per[name] = gk
        if any(len(v) == 0 for v in per.values()): continue
        for name, (k, meas, th) in CONCL.items():
            gk = per[name]
            if "tied_t005" not in gk or gk["tied_t005"].isna().all(): continue
            nt = ~gk["tied_t005"].astype(bool); ok = gk[meas] >= th - 1e-12
            p, lo, hi, n = _share(nt.values, ok.values)
            pa, _, _, na = _share(np.ones(len(gk), bool), ok.values)
            out[name] = dict(pass_share=p, ci_lo=lo, ci_hi=hi, n_non_tied=n, all_share=pa, n_instances=na,
                             tied_share=1 - n / len(gk), test=cell_test(lo, hi) if n else None)
        if len(out) < 2: continue
        i1, i3 = per["top1"], per["top3"]; common = i1.index.intersection(i3.index)
        nt = (~i1.loc[common, "tied_t005"].astype(bool)) & (~i3.loc[common, "tied_t005"].astype(bool))
        ok = (i1.loc[common, "top1_agree"] >= 0.95 - 1e-12) & (i3.loc[common, "jaccard_k"] >= 0.8 - 1e-12)
        p, lo, hi, n = _share(nt.values, ok.values)
        pa, _, _, na = _share(np.ones(len(common), bool), ok.values)
        ts = [out["top1"]["test"], out["top3"]["test"]]
        t = "pass" if all(x == "pass" for x in ts) else ("fail" if "fail" in ts else "inconclusive")
        out["all"] = dict(pass_share=p, ci_lo=lo, ci_hi=hi, n_non_tied=n, all_share=pa, n_instances=na,
                          tied_share=1 - n / len(common), test=t)
        for c, v in out.items(): rows.append(dict(**base, conclusion=c, **v))
    return pd.DataFrame(rows)


def _min_sufficient(tests):
    """tests: DataFrame of one (dataset, model, arm, conclusion) over budgets. Smallest budget that passes and stays passing at all
    larger grid points ('inconclusive' counts as not passing); returns that row or None."""
    t = tests.sort_values("n_coalitions")
    ok = (t["test"] == "pass").values
    best = None
    for i in range(len(t) - 1, -1, -1):
        if ok[i]: best = i
        else: break
    return None if best is None else t.iloc[best]


def verdict_table(ia):
    """Outline section 3. Practitioner defaults (A_K; d>=12 only): sufficient / budget-conditional / not reliable / inconclusive from the
    cell test at s_def and at 4*s_def of the same arm. Clean arms B, D and A_K at d<=11: minimum sufficient budget in the grid."""
    ct = cell_tests(ia); rows = []
    for (ds, mdl, arm, concl), g in ct.groupby(["dataset", "model", "arm", "conclusion"]):
        d = int(g["d"].iloc[0]); common = dict(dataset=ds, d=d, model=mdl, role=ROLE[mdl], arm=arm, conclusion=concl)
        gd = g[g["is_default_budget"]]
        if arm == "A_K" and d >= 12 and len(gd):
            r0 = gd.iloc[0]; g4 = g[(g["budget_label"] == "4x default")]
            if r0["test"] == "pass": v, r = "sufficient", r0
            elif r0["test"] == "inconclusive": v, r = "inconclusive", r0
            elif len(g4):
                r = g4.iloc[0]
                v = {"pass": "budget-conditional", "fail": "not reliable", "inconclusive": "inconclusive"}[r["test"]]
            else: v, r = "not sufficient at default (4x default not run)", r0
            rows.append(dict(**common, budget_label=r["budget_label"], budget_evals=r["budget_evals"], pass_share=r["pass_share"],
                             ci_lo=r["ci_lo"], ci_hi=r["ci_hi"], all_share=r["all_share"], tied_share=r["tied_share"],
                             n_non_tied=r["n_non_tied"], verdict=v, verdict_kind="default",
                             pass_share_at_default=r0["pass_share"], test_at_default=r0["test"]))
        elif arm == "D":   # the shipped permutation default samples at every d (max_evals=500), unlike the Kernel default; the stand-in is validated against the library at d>=12 only
            for _, r in g[g["budget_label"] == "500 (A_P stand-in)"].iterrows():
                v = {"pass": "sufficient", "fail": "not sufficient at 500 (4x not run)", "inconclusive": "inconclusive"}[r["test"]]
                rows.append(dict(**common, budget_label=r["budget_label"], budget_evals=r["budget_evals"], pass_share=r["pass_share"],
                                 ci_lo=r["ci_lo"], ci_hi=r["ci_hi"], all_share=r["all_share"], tied_share=r["tied_share"],
                                 n_non_tied=r["n_non_tied"], verdict=v, verdict_kind="default_standin_A_P",
                                 standin_validated_vs_library=bool(d >= 12)))
        if arm in ("B", "D") or (arm == "A_K" and d <= 11):
            gg = g[~g["enumerates_exactly"]] if arm == "B" else g
            gg = gg[gg["budget_label"] != "4x default"]   # grid of the minimum sufficient budget: {2d,4d,8d,16d,s_def} (Outline section 3); 4x default only enters the default verdict
            if arm == "A_K": continue   # d<=11: default enumerates exactly, no variance; no verdict (stated in the paper)
            r = _min_sufficient(gg)
            if r is None:
                top = gg.sort_values("n_coalitions").iloc[-1]
                vv = "none in grid (fails at the largest budget)" if top["test"] == "fail" else "not reached in grid (inconclusive at the largest budget)"
                rows.append(dict(**common, budget_label=top["budget_label"], budget_evals=top["budget_evals"], pass_share=top["pass_share"],
                                 ci_lo=top["ci_lo"], ci_hi=top["ci_hi"], all_share=top["all_share"], tied_share=top["tied_share"],
                                 n_non_tied=top["n_non_tied"], verdict=vv, verdict_kind="min_sufficient_budget",
                                 min_sufficient_s=np.nan, sufficient_from_16d=False))
            else:
                rows.append(dict(**common, budget_label=r["budget_label"], budget_evals=r["budget_evals"], pass_share=r["pass_share"],
                                 ci_lo=r["ci_lo"], ci_hi=r["ci_hi"], all_share=r["all_share"], tied_share=r["tied_share"],
                                 n_non_tied=r["n_non_tied"], verdict=f"min sufficient {r['budget_label']}",
                                 verdict_kind="min_sufficient_budget", min_sufficient_s=float(r["nominal_s"]),
                                 sufficient_from_16d=bool(r["nominal_s"] <= 16 * d)))
    return pd.DataFrame(rows), ct


def noise_bias(cs):
    """Table 2: run-vs-run top-1 (noise) vs run-vs-truth top-1 (bias): share of non-tied@0.05 instances with agreement >=0.95."""
    c = cs[(cs.k == 1) & (cs.stratum == "non_tied@0.05") & (cs.threshold == 0.95) & cs.measure.isin(["top1_agree", "top1_vs_truth"])]
    c = with_labels(c)
    a = c[c.measure == "top1_agree"].set_index(["dataset", "d", "model", "arm", "nominal_s"])
    b = c[c.measure == "top1_vs_truth"].set_index(["dataset", "d", "model", "arm", "nominal_s"])
    j = a.join(b[["pass_share", "ci_lo", "ci_hi"]], rsuffix="_b", how="inner").reset_index()
    return j.rename(columns={"pass_share": "noise", "ci_lo": "noise_lo", "ci_hi": "noise_hi", "pass_share_b": "bias",
                             "ci_lo_b": "bias_lo", "ci_hi_b": "bias_hi"})[
        ["dataset", "d", "model", "arm", "budget_label", "nominal_s", "n_coalitions", "budget_evals", "is_default_budget", "enumerates_exactly",
         "ref_kind", "n_non_tied", "noise", "noise_lo", "noise_hi", "bias", "bias_lo", "bias_hi"]]


def doubling_effect(ia, B=1000, seed=0):
    """Change in median agreement per budget doubling: OLS slope of the median (over instances) agreement on log2(coalitions),
    over the budgets of the arm that do not enumerate exactly and hold the cell's full instance set; CI = cluster bootstrap over
    instances (same resample at every budget). Strata: all instances, and instances non-tied at tau=.05 for that k."""
    ia = with_labels(ia); rows = []
    rng = np.random.default_rng(seed)
    for (ds, mdl, arm), g in ia[ia.arm.isin(["B", "D"]) & ~ia.enumerates_exactly].groupby(["dataset", "model", "arm"]):
        d = int(g.d.iloc[0]); nmax = g.groupby("n_coalitions").instance.nunique().max()
        for k, meas in ((1, "top1_agree"), (3, "jaccard_k")):
            gk = g[g.k == k]
            for st in ("all", "non_tied@0.05"):
                gs = gk if st == "all" else gk[~gk.tied_t005.astype(bool)]
                piv = gs.pivot_table(index="instance", columns="n_coalitions", values=meas)
                piv = piv.dropna(axis=0, how="any") if st == "all" else piv.dropna(axis=0, how="any")
                full = [c for c in piv.columns if gk[gk.n_coalitions == c].instance.nunique() == nmax]
                piv = piv[full]
                if piv.shape[1] < 3 or len(piv) < 5: continue
                x = np.log2(np.array(piv.columns, float)); xc = x - x.mean()
                A = piv.values
                idx = rng.integers(0, len(A), (B, len(A)))
                med = np.median(A[idx], axis=1)               # (B, nb)
                sl = (med * xc).sum(1) / (xc ** 2).sum()
                eff = round(float((np.median(A, axis=0) * xc).sum() / (xc ** 2).sum()), 12)
                rows.append(dict(dataset=ds, d=d, model=mdl, arm=arm, k=k, measure=meas, stratum=st, effect=float(eff),
                                 ci_lo=round(float(np.percentile(sl, 2.5)), 12), ci_hi=round(float(np.percentile(sl, 97.5)), 12),
                                 n_instances=len(A), n_budgets=len(x), budget_min=float(2 ** x.min()), budget_max=float(2 ** x.max())))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- cross-explainer disagreement (claim C4)
def _top(phi, k):
    o = np.argsort(-np.abs(phi), axis=-1, kind="stable")[..., :k]
    return o


def cross_agreement(X, Y, k):
    """Per-instance mean over all (run of X, run of Y) pairs of top-1 equality (k=1) or top-3 Jaccard (k=3). X: (N,Ra,d), Y: (N,Rb,d)."""
    N = X.shape[0]; d = X.shape[2]
    def ind(P):
        o = _top(P.astype(np.float64), k); Z = np.zeros(P.shape); np.put_along_axis(Z, o, 1.0, axis=2); return Z
    ZX, ZY = ind(X), ind(Y)
    I = np.einsum("nad,nbd->nab", ZX, ZY)
    return (I == k).mean((1, 2)) if k == 1 else (I / (2 * k - I)).mean((1, 2))


def cross_explainer(files_by_cell, B=2000, seed=0):
    """Agreement between independent runs of DIFFERENT explainers on the same instances at the same nominal budget (B vs D), and of the
    shipped Kernel SHAP default (A_K) with the clean paired Kernel SHAP (B) at the default budget, next to the within-explainer
    agreement of the same runs. files_by_cell: {cell: [paths]} as in analyze.group_cells."""
    from analyze import load_cell, MODEL_NAME
    rows = []; rng = np.random.default_rng(seed)
    for name, fs in sorted(files_by_cell.items()):
        meta, inst, exact, phis = load_cell(fs); d = meta["d"]; ds = meta["dataset"]; mdl = MODEL_NAME[meta["model"]]
        default = min(2 * d + 2048, 2 ** d - 2)
        pairs = []
        for key in phis:
            _, arm, s = key.split("__"); s = int(s)
            if arm == "B" and f"phi__D__{s}" in phis and s != 500: pairs.append(("B_vs_D", f"phi__B__{s}", f"phi__D__{s}", s))
            if arm == "A_kernel" and f"phi__B__{default}" in phis: pairs.append(("A_K_vs_B", key, f"phi__B__{default}", default))
            if arm == "A_perm" and "phi__D__500" in phis: pairs.append(("A_P_vs_D500", key, "phi__D__500", 500))   # stand-in validation
        for pname, ka, kb, s in pairs:
            X, Y = phis[ka], phis[kb]; n = min(len(X), len(Y)); X, Y = X[:n], Y[:n]
            if X.shape[1] < 2 or Y.shape[1] < 2: continue
            for k, measure in ((1, "top1"), (3, "jac3")):
                cross = cross_agreement(X, Y, k)
                wi = {}
                for lab, Z in (("a", X), ("b", Y)):
                    o = _top(Z.astype(np.float64), k); Zi = np.zeros(Z.shape); np.put_along_axis(Zi, o, 1.0, axis=2)
                    I = np.einsum("nad,nbd->nab", Zi, Zi); a = (I == k) if k == 1 else I / (2 * k - I)
                    R = Z.shape[1]; msk = ~np.eye(R, dtype=bool); wi[lab] = a[:, msk].mean(1)
                idx = rng.integers(0, n, (B, n))
                mk = lambda v: (float(v.mean()), float(np.percentile(v[idx].mean(1), 2.5)), float(np.percentile(v[idx].mean(1), 97.5)))
                v, lo, hi = mk(cross); va, la, ha = mk(wi["a"]); vb, lb, hb = mk(wi["b"])
                rows.append(dict(dataset=ds, d=d, model=mdl, pair=pname, nominal_s=s, measure=measure, n_instances=n,
                                 cross=v, cross_lo=lo, cross_hi=hi, within_first=va, within_first_lo=la, within_first_hi=ha,
                                 within_second=vb, within_second_lo=lb, within_second_hi=hb,
                                 ref_available=exact is not None))
    return pd.DataFrame(rows)


def tied_stratum(ia):
    """Pass share with Clopper-Pearson 95% CI of every cell on the non-tied@0.05, the tied@0.05 and the whole instance set, for top-1 (k=1, top-1
    agreement >= 0.95) and top-3 (k=3, Jaccard >= 0.8); tie flag of the conclusion's own k. Same per-cell instance sets as cell_tests."""
    ia = with_labels(ia); rows = []
    keys = ["dataset", "d", "model", "arm", "n_coalitions", "nominal_s", "budget_evals", "budget_label", "is_default_budget", "enumerates_exactly", "ref_kind"]
    for kv, g in ia.groupby(keys, dropna=False):
        base = dict(zip(keys, kv))
        for name, (k, meas, th) in CONCL.items():
            gk = g[g["k"] == k]
            if len(gk) == 0 or gk["tied_t005"].isna().all(): continue
            tied = gk["tied_t005"].astype(bool).values; ok = (gk[meas] >= th - 1e-12).values
            for st, m in (("non_tied@0.05", ~tied), ("tied@0.05", tied), ("all", np.ones(len(gk), bool))):
                p, lo, hi, n = _share(m, ok)
                rows.append(dict(**base, conclusion=name, stratum=st, n_instances=n, pass_share=p, ci_lo=lo, ci_hi=hi))
    return pd.DataFrame(rows)


def tau_sensitivity(ia, taus=(0.01, 0.02, 0.05, 0.10)):
    """Sensitivity of the default-budget verdicts (A_K, d>=12, and the A_P stand-in D@500) to the tie threshold tau (tie iff exact gap < tau * sum|phi|):
    for each cell, conclusion and tau, the tied share, the pass share (CP 95% interval) on the non-tied and on the tied stratum, and the cell test on
    the non-tied stratum. tau = 0.05 reproduces cell_tests / tied_stratum; the pass rule is the one of the verdicts (top-1 >= 0.95, top-3 Jaccard >= 0.8)."""
    ia = with_labels(ia); rows = []
    keys = ["dataset", "d", "model", "arm", "n_coalitions", "nominal_s", "budget_evals", "budget_label", "is_default_budget", "ref_kind"]
    sel = ia[(ia["d"] >= 12) & (((ia["arm"] == "A_K") & ia["is_default_budget"]) | ((ia["arm"] == "D") & (ia["budget_label"] == "500 (A_P stand-in)")))]
    for kv, g in sel.groupby(keys, dropna=False):
        base = dict(zip(keys, kv))
        for name, (k, meas, th) in CONCL.items():
            gk = g[g["k"] == k]
            if len(gk) == 0: continue
            ok = (gk[meas] >= th - 1e-12).values
            for t in taus:
                tied = gk[f"tied_t{int(round(t * 100)):03d}"].astype(bool).values
                pn, lon, hin, nn = _share(~tied, ok); pt, lot, hit, nt = _share(tied, ok)
                rows.append(dict(**base, conclusion=name, tau=t, n_instances=len(gk), n_non_tied=nn, n_tied=nt, tied_share=nt / len(gk),
                                 pass_share_non_tied=pn, ci_lo_non_tied=lon, ci_hi_non_tied=hin, test_non_tied=cell_test(lon, hin) if nn else None,
                                 pass_share_tied=pt, ci_lo_tied=lot, ci_hi_tied=hit, pass_share_all=float(ok.mean())))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- run-count (R) and bias-criterion checks (review of paper-repo#12)
def _cp_share(v):
    v = np.asarray(v, bool); n = len(v)
    if n == 0: return (np.nan, np.nan, np.nan)
    lo, hi = clopper_pearson(int(v.sum()), n); return float(v.mean()), lo, hi


def noise_bias_strict(ia):
    """Noise and bias on the same terms. The top-1 pass bar 0.95 on the mean over all C(R,2) run pairs is unanimity of the R runs for
    R <= 39 (one deviating run lowers the pair mean to 1-2/R: 0.90 at R=20), while the bias bar 'share of runs equal to the reference
    >= 0.95' tolerates one deviating run at R=20 and none at R=10. This table gives, per cell and over the non-tied@0.05 instances:
    noise (pair mean >= 0.95 = unanimity), bias_native (share of runs equal to the exact top-1 >= 0.95), bias_unanimous (all R runs equal the
    exact top-1; at most noise by construction), and the continuous means (mean all-pairs agreement; mean share of runs equal to the exact top-1)."""
    g1 = with_labels(ia[(ia["k"] == 1) & ia["top1_vs_truth"].notna()])
    rows = []
    keys = ["dataset", "d", "model", "arm", "nominal_s", "n_coalitions", "budget_label", "is_default_budget", "enumerates_exactly", "ref_kind"]
    for kv, g in g1.groupby(keys, dropna=False):
        gn = g[~g["tied_t005"].astype(bool)]
        if len(gn) == 0: continue
        r = dict(zip(keys, kv)); R = int(g["R"].iloc[0])
        nz, nzl, nzh = _cp_share(gn["top1_agree"] >= 0.95 - 1e-12)
        bn, bnl, bnh = _cp_share(gn["top1_vs_truth"] >= 0.95 - 1e-12)
        bu, bul, buh = _cp_share(gn["top1_vs_truth"] >= 1 - 1e-12)
        rows.append(dict(**r, R=R, n_non_tied=len(gn), noise_unanimous=nz, noise_lo=nzl, noise_hi=nzh,
                         bias_native=bn, bias_native_lo=bnl, bias_native_hi=bnh,
                         bias_unanimous=bu, bias_unanimous_lo=bul, bias_unanimous_hi=buh,
                         mean_pair_agree=float(gn["top1_agree"].mean()), mean_vs_truth=float(gn["top1_vs_truth"].mean()),
                         mean_pair_agree_all=float(g["top1_agree"].mean()), mean_vs_truth_all=float(g["top1_vs_truth"].mean())))
    return pd.DataFrame(rows)


UNAN = {"top1": ("top1_agree", "top1_vs_truth"), "top3": ("setequal_k", "jaccard_vs_truth")}


def agreement_forms(ia):
    """The two forms of agreement side by side, per cell, conclusion and stratum (non-tied@0.05 of the conclusion's own k, and all instances):
    `share_unanimous` = share of instances on which all R runs give the same top-1 feature (top1_agree == 1) / the same top-3 set
    (setequal_k == 1), CP 95% CI; `share_at_bar` = share passing the verdict bar (top-1: pair-mean agreement >= 0.95, which is unanimity for R <= 39;
    top-3: pair-mean Jaccard >= 0.8, which is NOT unanimity); `mean_agree` = mean over instances of the pair-mean agreement (top-1 agreement /
    top-3 Jaccard); `mean_vs_truth` = mean over instances of the run-vs-exact-reference agreement (share of runs with the exact top-1 /
    mean Jaccard with the exact top-3). Same instance sets as cell_tests / tied_stratum."""
    ia = with_labels(ia); rows = []
    keys = ["dataset", "d", "model", "arm", "n_coalitions", "nominal_s", "budget_evals", "budget_label", "is_default_budget", "enumerates_exactly", "ref_kind"]
    for kv, g in ia.groupby(keys, dropna=False):
        base = dict(zip(keys, kv))
        for name, (k, meas, th) in CONCL.items():
            gk = g[g["k"] == k]
            if len(gk) == 0 or gk["tied_t005"].isna().all(): continue
            tied = gk["tied_t005"].astype(bool).values
            u = (gk[UNAN[name][0]] >= 1 - 1e-12).values; bar = (gk[meas] >= th - 1e-12).values
            vt = gk[UNAN[name][1]]
            for st, m in (("non_tied@0.05", ~tied), ("all", np.ones(len(gk), bool))):
                n = int(m.sum())
                if n == 0: continue
                pu, lo, hi, _ = _share(m, u)
                rows.append(dict(**base, conclusion=name, stratum=st, R=int(gk["R"].iloc[0]), n_instances=n,
                                 share_unanimous=pu, unanimous_lo=lo, unanimous_hi=hi, share_at_bar=float(bar[m].mean()),
                                 mean_agree=float(gk[meas].values[m].mean()), mean_vs_truth=float(vt.values[m].mean()) if vt.notna().any() else np.nan))
    return pd.DataFrame(rows)


def _r10_ia(files, r_sub, draw):
    import analyze
    return analyze.build_instance_table(files, r_sub=r_sub, draw=draw, light=True)


def r10_check(files, r_sub=10, draws=20):
    """Cells whose runs per instance exceed r_sub (German and the d<=11 datasets) re-tested on r_sub runs per instance, the terms of the
    ACSPublicCoverage cells. 'first': the first r_sub runs of every instance; 'draws': random r_sub-subsets (per instance and draw), the
    tally of pass / fail / inconclusive over the draws shows how much the verdict depends on which runs are kept.
    Returns (cell-level table, verdict table on the first r_sub runs, agreement_forms on the first r_sub runs with the mean/min/max over the draws)."""
    import analyze, os
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(int(os.environ.get("R10_WORKERS", "4"))) as ex:
        futs = [ex.submit(_r10_ia, files, r_sub, dr) for dr in [None] + list(range(draws))]
        res = [f.result() for f in futs]
    ia_first = res[0]
    ct_first = cell_tests(ia_first)
    vt_first, _ = verdict_table(ia_first)
    af_first = agreement_forms(ia_first)
    afd = pd.concat([agreement_forms(iad).assign(draw=dr) for dr, iad in zip(range(draws), res[1:])])
    ak = [c for c in af_first.columns if c in ("dataset", "d", "model", "arm", "n_coalitions", "nominal_s", "budget_label", "conclusion", "stratum")]
    agg = afd.groupby(ak, dropna=False).agg(draws_share_unanimous_mean=("share_unanimous", "mean"), draws_share_unanimous_min=("share_unanimous", "min"),
                                           draws_share_unanimous_max=("share_unanimous", "max"), draws_share_at_bar_mean=("share_at_bar", "mean"),
                                           draws_mean_agree_mean=("mean_agree", "mean"), draws_mean_vs_truth_mean=("mean_vs_truth", "mean")).reset_index()
    af_first = af_first.merge(agg, on=ak, how="left"); af_first["R_used"] = r_sub
    tally = []
    for dr, iad in zip(range(draws), res[1:]):
        c = cell_tests(iad); c["draw"] = dr; tally.append(c[["dataset", "model", "arm", "nominal_s", "conclusion", "test", "pass_share", "draw"]])
    tl = pd.concat(tally)
    k = ["dataset", "model", "arm", "nominal_s", "conclusion"]
    n = tl.groupby(k)["test"].value_counts().unstack(fill_value=0).reset_index()
    for c in ("pass", "fail", "inconclusive"):
        if c not in n: n[c] = 0
    n = n.rename(columns={"pass": "draws_pass", "fail": "draws_fail", "inconclusive": "draws_inconclusive"})
    ps = tl.groupby(k)["pass_share"].agg(draws_pass_share_min="min", draws_pass_share_max="max").reset_index()
    out = ct_first.merge(n, on=k, how="left").merge(ps, on=k, how="left")
    out["R_used"] = r_sub
    return out, vt_first, af_first
