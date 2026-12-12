"""Per-claim summaries from results/summary/inst_stats.parquet and the raw cells -> results/summary/*.csv

usage: python analyze.py [cells_cis] [e2] [e3] [e6] [grid]    (no argument: all)
  cells_cis : Table 1 material. Per cell x explainer x budget x k: mean r_k, share of instances reliable at delta,
              distribution of r_k over instances, repeatability, with percentile bootstrap CIs over instances
              (pooled_cis.csv: the same pooled over model seeds, seeds as outer cluster of a two-stage bootstrap)
  e2        : r_k binned by z = gap/SE (true SE over reruns and the run's own plug-in SE); AUC of plug-in z vs raw margin
  e3        : B*(x) per instance (grid crossing of r_k >= 1-delta), prediction c*sigma^2/gap^2, spread
  e6        : default decomposition (shipped KernelSHAP vs l1_reg=False vs phi*), bias-only error from the rerun mean
Every number says in its row which cell/explainer/budget it comes from.
"""
import os, sys, itertools
import numpy as np, pandas as pd
from scipy.stats import spearmanr, norm
sys.path.insert(0, os.path.dirname(__file__))
from common import *

SUM = os.path.join(os.path.dirname(__file__), "..", "results", "summary")
DELTAS = (0.05, 0.10)
ZB = [0, 1, 2, 3, 5, 10, np.inf]


def load_stats():
    D = pd.read_parquet(f"{SUM}/inst_stats.parquet")
    D["explainer"] = D["explainer"].astype(str)
    return D


def auc(score, y):
    """P(score of a positive > score of a negative) with ties 1/2; nan if one class is empty"""
    score, y = np.asarray(score, float), np.asarray(y, bool)
    ok = ~np.isnan(score); score, y = score[ok], y[ok]
    if y.all() or (~y).all(): return np.nan
    from scipy.stats import rankdata
    r = rankdata(score)
    return (r[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum())


def boot_stat(fn, n, B=2000, seed=0):
    rng = np.random.default_rng(seed)
    v = np.array([fn(rng.integers(0, n, n)) for _ in range(B)])
    return np.nanpercentile(v, 2.5), np.nanpercentile(v, 97.5)


def failed_fits(tol=0.10):
    """cells (model seeds) whose held-out AUC is more than `tol` below the median AUC of the other seeds of the same dataset/model/tag:
    a seed that failed to train (german_mlp_s1, AUC 0.545 against 0.78/0.80) explains a near-constant model. They stay in cells_cis.csv
    (per cell, flagged by test_auc in grid.csv) but are left out of every pooling over seeds or cells (pooled_cis.csv, c1_auc.csv)."""
    G = pd.read_csv(f"{SUM}/grid_done.csv", keep_default_na=False)
    G["a"] = pd.to_numeric(G.test_auc, errors="coerce")
    bad = set()
    for _, g in G.groupby(["dataset", "model", "tag"]):
        if len(g) < 2: continue
        for _, r in g.iterrows():
            others = g[g.cell != r.cell].a
            if r.a < others.median() - tol: bad.add(r.cell)
    return bad


def cells_cis(D):
    rows = []
    for key, g in D.groupby(["cell", "dataset", "d", "model", "model_seed", "explainer", "budget_m", "budget_mult", "k"], observed=True):
        cell, ds, d, mo, ms, ex, bm, bmult, k = key
        n = len(g)
        r = g["r_exact"].to_numpy()
        row = dict(cell=cell, dataset=ds, d=d, model=mo, model_seed=ms, explainer=ex, budget_m=bm, budget_mult=bmult, k=k,
                   n_inst=n, R=int(g["R"].iloc[0]), evals=g["evals"].mean())
        m, lo, hi = boot_mean(r, seed=1); row.update(r_mean=m, r_lo=lo, r_hi=hi)
        for dl in DELTAS:
            ind = (r >= 1 - dl - 1e-9).astype(float)
            m, lo, hi = boot_mean(ind, seed=2); row.update({f"rel{int(dl*100):02d}": m, f"rel{int(dl*100):02d}_lo": lo, f"rel{int(dl*100):02d}_hi": hi})
        row.update(r_eps_mean=g["r_eps"].mean(), r_q10=np.quantile(r, .1), r_q25=np.quantile(r, .25), r_med=np.median(r),
                   always_correct=(r == 1).mean(), mostly_wrong=(r <= .5).mean(),
                   agree_pair=g["agree_pair"].mean(), nogueira_med=g["nogueira"].median(), rbo_mean=g["rbo"].mean(),
                   rl2_med=g["rl2"].median(), sign_agree=g["sign_agree"].mean(), recovery=g["recovery"].mean(),
                   gap_rel_med=g["gap_rel"].median(), secs_med=g["secs"].median())
        zp = g["z_plugin"].to_numpy(); mr = g["margin_raw"].to_numpy(); rel = r >= 0.95 - 1e-9
        row.update(auc_zplugin=auc(zp, rel), auc_margin=auc(mr, rel), auc_ztrue=auc(g["z_true"], rel))
        rows.append(row)
    C = pd.DataFrame(rows)
    C.to_csv(f"{SUM}/cells_cis.csv", index=False)
    # pooled over model seeds (same dataset, model, explainer, budget_mult, k, tag-free cells)
    P = []
    bad = failed_fits()
    base = D[~D["cell"].str.contains("_hi") & ~D["cell"].isin(bad)]
    for key, g in base.groupby(["dataset", "d", "model", "explainer", "budget_mult", "k"], observed=True):
        seeds = g["model_seed"].nunique()
        if seeds < 2: continue
        ds, d, mo, ex, bmult, k = key
        row = dict(dataset=ds, d=d, model=mo, explainer=ex, budget_mult=bmult, k=k, n_seeds=seeds, n_inst=len(g),
                   seeds_excluded=" ".join(sorted(c for c in bad if D[D.cell == c].dataset.iloc[0] == ds and D[D.cell == c].model.iloc[0] == mo)))
        cl = g["model_seed"].to_numpy()
        for nm, x in (("r", g["r_exact"].to_numpy()), ("rel05", (g["r_exact"] >= .95 - 1e-9).astype(float).to_numpy()),
                      ("rel10", (g["r_exact"] >= .90 - 1e-9).astype(float).to_numpy())):
            m, lo, hi = boot_mean(x, cluster=cl if seeds >= 3 else None, seed=3); row.update({f"{nm}": m, f"{nm}_lo": lo, f"{nm}_hi": hi})
        row["ci_cluster"] = "seed+instance" if seeds >= 3 else "instance (<3 seeds)"
        P.append(row)
    pd.DataFrame(P).to_csv(f"{SUM}/pooled_cis.csv", index=False)
    return C


def e2(D):
    """r_k by z bins. z_true uses the SD over the R reruns; z_plugin the run's own SE (median over reruns)."""
    rows = []
    for key, g in D.groupby(["dataset", "d", "model", "explainer", "budget_mult", "k"], observed=True):
        for zc in ("z_true", "z_plugin", "margin_raw"):
            z = g[zc].to_numpy()
            if np.all(np.isnan(z)): continue
            edges = ZB if zc != "margin_raw" else np.r_[0, np.nanquantile(z, [.2, .4, .6, .8]), np.inf]
            b = np.digitize(z, edges[1:-1])
            for i in range(len(edges) - 1):
                s = g[b == i]
                if len(s) == 0: continue
                m, lo, hi = boot_mean(s["r_exact"].to_numpy(), B=500, seed=4)
                rows.append(dict(dataset=key[0], d=key[1], model=key[2], explainer=key[3], budget_mult=key[4], k=key[5], zvar=zc,
                                 bin_lo=edges[i], bin_hi=edges[i + 1], n=len(s), r_mean=m, r_lo=lo, r_hi=hi, z_med=s[zc].median()))
    pd.DataFrame(rows).to_csv(f"{SUM}/e2_zbins.csv", index=False)


def e3(D, delta=0.05):
    """B*(x): smallest budget on the grid with r_k >= 1-delta, log-interpolated between bracketing grid points
    (censored when never / always reliable). Prediction from the default-budget (or nearest) run: B_pred = m (z_c/z_true)^2,
    z_c = Phi^-1(1-delta) (boundary-pair rule; se^2 ~ 1/m)."""
    zc = norm.ppf(1 - delta)
    rows = []
    for key, g in D.groupby(["cell", "dataset", "d", "model", "model_seed", "explainer", "k"], observed=True):
        bm = sorted(g["budget_m"].unique())
        if len(bm) < 3 or bm[0] < 0: continue
        piv = g.pivot(index="instance_id", columns="budget_m", values="r_exact")[bm]
        zt = g.pivot(index="instance_id", columns="budget_m", values="z_true")[bm]
        zp = g.pivot(index="instance_id", columns="budget_m", values="z_plugin")[bm]       # median in-run z (covK/unb only), no reference or rerun SE used
        lb = np.log(np.array(bm, float))
        for iid, rr in piv.iterrows():
            r = rr.to_numpy(); ok = r >= 1 - delta - 1e-9
            if ok.all(): emp, cen = bm[0], "left"
            elif not ok.any(): emp, cen = bm[-1], "right"
            else:
                j = int(np.argmax(ok))        # first reliable grid point (assumes monotone; non-monotone cases take the first)
                if j == 0: emp, cen = bm[0], "left"
                else:
                    f = (1 - delta - r[j - 1]) / max(r[j] - r[j - 1], 1e-9)
                    emp, cen = float(np.exp(lb[j - 1] + f * (lb[j] - lb[j - 1]))), "none"
            # prediction: average of m*(zc/z)^2 over budgets whose z is finite (se^2 ~ 1/m makes them agree)
            z = zt.loc[iid].to_numpy(float); ok2 = np.isfinite(z) & (z > 0)
            pred = float(np.exp(np.mean(np.log(np.array(bm, float)[ok2] * (zc / z[ok2]) ** 2)))) if ok2.any() else np.nan
            zq = zp.loc[iid].to_numpy(float); ok3 = np.isfinite(zq) & (zq > 0)
            predp = float(np.exp(np.mean(np.log(np.array(bm, float)[ok3] * (zc / zq[ok3]) ** 2)))) if ok3.any() else np.nan
            rows.append(dict(cell=key[0], dataset=key[1], d=key[2], model=key[3], model_seed=key[4], explainer=key[5], k=key[6],
                             instance_id=iid, bstar_emp=emp, censored=cen, bstar_pred=pred, bstar_pred_plugin=predp))
    X = pd.DataFrame(rows)
    X.to_csv(f"{SUM}/e3_bstar_inst.csv.gz", index=False)
    S = []
    for key, g in X.groupby(["cell", "dataset", "d", "model", "explainer", "k"]):
        br = g[g.censored == "none"]
        row = dict(cell=key[0], dataset=key[1], d=key[2], model=key[3], explainer=key[4], k=key[5], n=len(g),
                   share_left=(g.censored == "left").mean(), share_right=(g.censored == "right").mean(), n_bracketed=len(br),
                   pred_q10=g.bstar_pred.quantile(.1), pred_med=g.bstar_pred.median(), pred_q90=g.bstar_pred.quantile(.9),
                   spread_q90_q10=g.bstar_pred.quantile(.9) / max(g.bstar_pred.quantile(.1), 1e-9),
                   spread_log10_sd=float(np.log10(g.bstar_pred.dropna()).std()))
        if len(br) >= 8:
            rho, p = spearmanr(br.bstar_emp, br.bstar_pred)
            lo, hi = boot_stat(lambda i: spearmanr(br.bstar_emp.to_numpy()[i], br.bstar_pred.to_numpy()[i])[0], len(br), B=500)
            row.update(spearman=rho, spearman_lo=lo, spearman_hi=hi, log_ratio_med=float(np.median(np.log2(br.bstar_emp / br.bstar_pred))))
        bp = br[br.bstar_pred_plugin.notna()]
        if len(bp) >= 8:
            row["n_bracketed_plugin"] = len(bp)
            row["spearman_plugin"] = spearmanr(bp.bstar_emp, bp.bstar_pred_plugin)[0]
            row["spearman_plugin_lo"], row["spearman_plugin_hi"] = boot_stat(lambda i: spearmanr(bp.bstar_emp.to_numpy()[i], bp.bstar_pred_plugin.to_numpy()[i])[0], len(bp), B=500)
            row["log_ratio_med_plugin"] = float(np.median(np.log2(bp.bstar_emp / bp.bstar_pred_plugin)))
        # rank agreement over all instances including censored (censored values are bounds): Spearman is then a lower-fidelity check
        if g.bstar_pred.notna().sum() >= 8:
            row["spearman_all"] = spearmanr(g.bstar_emp, g.bstar_pred, nan_policy="omit")[0]
        S.append(row)
    pd.DataFrame(S).to_csv(f"{SUM}/e3_bstar.csv", index=False)


def e6(D):
    """Default decomposition at the shipped budget: for every cell with both arms.
    total error   : 1 - r_k of the shipped default (shapKdef) vs phi*
    l1-free error : 1 - r_k of shapK (l1_reg=False) at the same budget (m_default)
    bias-only     : top-k of the mean over the R reruns (variance / R left) vs phi*  (for both arms)
    Reported per k with percentile bootstrap CIs over instances."""
    rows = []
    for name, path in cells(RAW):
        meta = load_meta(path)
        if "_hi" in name: continue
        runs = load_runs(path, meta)
        if ("shapKdef", None) not in runs: continue
        m0 = meta["m_default"]
        if ("shapK", m0) not in runs: continue
        ref, kind, _, _ = load_ref(path, meta["d"]); d = meta["d"]
        for k in KS:
            if k >= d: continue
            out = {}
            for arm, z in (("def", runs[("shapKdef", None)]), ("free", runs[("shapK", m0)])):
                phi = z["phi"].astype(float)
                tot = 1 - run_level(phi, ref, None, k)["correct"].mean(1)
                pm, rm = ranks(phi.mean(1))[0] < k, ranks(ref)[0] < k
                bias = (pm != rm).any(-1).astype(float)
                rep = pair_agree(ranks(phi)[0] < k)
                out[arm] = dict(tot=tot, bias=bias, rep=rep)
            n = len(ref)
            row = dict(cell=name, dataset=meta["dataset"], d=d, model=meta["model"], model_seed=meta["mseed"], k=k, n_inst=n,
                       R=meta["R"], m_default=m0, ref_kind="+".join(sorted(set(kind.tolist()))))
            for arm in ("def", "free"):
                for q in ("tot", "bias"):
                    m_, lo, hi = boot_mean(out[arm][q], B=1000, seed=5); row.update({f"{q}_{arm}": m_, f"{q}_{arm}_lo": lo, f"{q}_{arm}_hi": hi})
                row[f"unrep_{arm}"] = 1 - out[arm]["rep"].mean()
            dd = out["def"]["tot"] - out["free"]["tot"]                        # paired per-instance excess error of the default
            m_, lo, hi = boot_mean(dd, B=1000, seed=6); row.update(excess=m_, excess_lo=lo, excess_hi=hi)
            db = out["def"]["bias"] - out["free"]["bias"]
            m_, lo, hi = boot_mean(db, B=1000, seed=7); row.update(excess_bias=m_, excess_bias_lo=lo, excess_bias_hi=hi)
            b_, t_ = out["def"]["bias"], out["def"]["tot"]
            if t_.sum() > 0:
                # bias share of the default's top-k error: error that survives averaging away the sampling noise / total error (ratio of means over instances)
                rng = np.random.default_rng(8); ix = rng.integers(0, n, (1000, n)); den = t_[ix].sum(1)
                v = (b_[ix].sum(1)[den > 0] / den[den > 0])
                row.update(bias_share=min(1.0, b_.sum() / t_.sum()), bias_share_lo=float(np.percentile(np.minimum(v, 1), 2.5)),
                           bias_share_hi=float(np.percentile(np.minimum(v, 1), 97.5)))
                row.update(var_share=1 - row["bias_share"], var_share_lo=1 - row["bias_share_hi"], var_share_hi=1 - row["bias_share_lo"])
            rows.append(row)
    pd.DataFrame(rows).to_csv(f"{SUM}/e6_decomposition.csv", index=False)


def _u(score, y):
    """Mann-Whitney U (ties 1/2) and the number of positive-negative pairs"""
    from scipy.stats import rankdata
    ok = ~np.isnan(score); score, y = score[ok], y[ok]
    npos, nneg = int(y.sum()), int((~y).sum())
    if npos == 0 or nneg == 0: return 0.0, 0
    r = rankdata(score)
    return r[y].sum() - npos * (npos + 1) / 2, npos * nneg


def c1(D, delta=0.05, B=2000, seed=3):
    """C1(b): does z from the in-run SE (z_plugin, covK/unb only) classify reliable vs unreliable instances better than the raw margin?
    Pooled within-(cell,budget) concordance (pairs are only formed inside a cell and budget, so cell differences do not enter);
    reliable = per-instance r_exact >= 1-delta. Bootstrap: instances resampled within each cell (the same draw for all budgets of the cell)."""
    rng = np.random.default_rng(seed); rows = []
    X = D[(D.d > 11) & D.explainer.isin(["covK", "unb"]) & D.z_plugin.notna() & ~D.cell.isin(failed_fits())].copy()
    X["rel"] = X.r_exact >= 1 - delta
    sets = {"all_d>11": lambda g: True, "default_budget": lambda g: g.budget_mult.iloc[0] == 1.0,
            "quarter_or_less": lambda g: g.budget_mult.iloc[0] <= 0.25, "d_262": lambda g: g.d.iloc[0] > 100,
            "d_16_20": lambda g: g.d.iloc[0] <= 20}
    for ex in ("covK", "unb"):
        for k in KS:
            for nm, sel in sets.items():
                Z = X[(X.explainer == ex) & (X.k == k)]
                groups = [(c, b, g.sort_values("instance_id")) for (c, b), g in Z.groupby(["cell", "budget_mult"], observed=True)]
                groups = [(c, b, g) for c, b, g in groups if sel(g) and 0 < g.rel.sum() < len(g)]     # degenerate groups carry no pairs
                if not groups: continue
                cells = sorted({c for c, _, _ in groups}); ncell = {c: len(g) for c, _, g in groups}
                def pooled(draw):
                    out = []
                    for sc in ("z_plugin", "margin_raw"):
                        U = N = 0
                        for c, b, g in groups:
                            ix = draw[c] if draw is not None else np.arange(len(g))
                            u, n_ = _u(-g[sc].to_numpy()[ix], ~g.rel.to_numpy()[ix])      # low z / low margin = unreliable: score "unreliable-ness"
                            U += u; N += n_
                        out.append(U / N if N else np.nan)
                    return out
                a0, m0 = pooled(None)
                bs = []
                for _ in range(B):
                    draw = {c: rng.integers(0, ncell[c], ncell[c]) for c in cells}
                    a, m = pooled(draw); bs.append((a, m, a - m))
                bs = np.array(bs)
                lo, hi = np.nanpercentile(bs[:, 2], [2.5, 97.5])
                rows.append(dict(explainer=ex, k=k, subset=nm, n_groups=len(groups), n_cells=len(cells), n_pairs=int(sum(_u(-g.z_plugin.to_numpy(), ~g.rel.to_numpy())[1] for _, _, g in groups)),
                                 auc_zplugin=a0, auc_margin=m0, diff=a0 - m0, diff_lo=lo, diff_hi=hi,
                                 zplugin_lo=np.nanpercentile(bs[:, 0], 2.5), zplugin_hi=np.nanpercentile(bs[:, 0], 97.5),
                                 margin_lo=np.nanpercentile(bs[:, 1], 2.5), margin_hi=np.nanpercentile(bs[:, 1], 97.5)))
    pd.DataFrame(rows).to_csv(f"{SUM}/c1_auc.csv", index=False)
    print("c1_auc rows", len(rows))


def c1_cells(D, delta=0.05, B=1000, seed=5):
    """C1(b) per cell x explainer (covK, unb) x budget x k: AUC of z_plugin, of the raw margin and of z_true (z with the rerun SE) for
    classifying reliable (r_exact >= 1-delta) vs unreliable instances, and the paired differences with 95% percentile CIs from a
    bootstrap over instances (the same draw for the three scores). n_unreliable = number of instances with r < 1-delta; the AUC is
    undefined (nan) when either class is empty, and its CI is reported only when each class has >= 3 instances."""
    rng = np.random.default_rng(seed); rows = []
    X = D[D.explainer.isin(["covK", "unb"]) & D.z_plugin.notna()]
    for key, g in X.groupby(["cell", "dataset", "d", "model", "model_seed", "explainer", "budget_m", "budget_mult", "k"], observed=True):
        cell, ds, d, mo, ms, ex, bm, bmult, k = key
        rel = (g.r_exact.to_numpy() >= 1 - delta - 1e-9); n = len(g)
        zp, mr, zt = g.z_plugin.to_numpy(), g.margin_raw.to_numpy(), g.z_true.to_numpy()
        a, b, c = auc(zp, rel), auc(mr, rel), auc(zt, rel)
        row = dict(cell=cell, dataset=ds, d=d, model=mo, model_seed=ms, explainer=ex, budget_m=bm, budget_mult=bmult, k=k, n_inst=n,
                   n_unreliable=int((~rel).sum()), auc_zplugin=a, auc_margin=b, auc_ztrue=c,
                   diff_zplugin_margin=a - b, diff_ztrue_zplugin=c - a)
        if min(rel.sum(), (~rel).sum()) >= 3:
            bs = []
            for _ in range(B):
                ix = rng.integers(0, n, n)
                bs.append((auc(zp[ix], rel[ix]), auc(mr[ix], rel[ix]), auc(zt[ix], rel[ix])))
            bs = np.array(bs)
            for nm, v in (("zplugin", bs[:, 0]), ("margin", bs[:, 1]), ("ztrue", bs[:, 2]), ("zplugin_margin", bs[:, 0] - bs[:, 1]),
                          ("ztrue_zplugin", bs[:, 2] - bs[:, 0])):
                lo, hi = np.nanpercentile(v, [2.5, 97.5]) if np.isfinite(v).sum() > B / 2 else (np.nan, np.nan)
                row[f"auc_{nm}_lo" if "_" not in nm else f"diff_{nm}_lo"] = lo
                row[f"auc_{nm}_hi" if "_" not in nm else f"diff_{nm}_hi"] = hi
        rows.append(row)
    pd.DataFrame(rows).to_csv(f"{SUM}/c1_cells.csv", index=False)
    print("c1_cells rows", len(rows))


if __name__ == "__main__":
    what = sys.argv[1:] or ["cells_cis", "e2", "e3", "e6"]
    D = load_stats()
    if "cells_cis" in what: cells_cis(D)
    if "e2" in what: e2(D)
    if "e3" in what: e3(D)
    if "e6" in what: e6(D)
    if "c1" in what: c1(D)
    if "c1cells" in what: c1_cells(D)
