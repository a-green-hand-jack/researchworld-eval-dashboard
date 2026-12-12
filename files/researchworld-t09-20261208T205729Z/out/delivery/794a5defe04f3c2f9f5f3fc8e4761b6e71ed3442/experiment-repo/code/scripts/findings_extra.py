"""Extra uncertainty/robustness numbers for results/FINDINGS.md. Usage (repo root): python3 code/scripts/findings_extra.py
Writes results/summary/h5_auc_ci.csv, h5_robust_nrep10.csv, h6_div_vs_gcr.csv, h1_summary.csv, h4_summary.csv, real_graph_facts.csv."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "code/scripts"); sys.path.insert(0, "code")
import analyze as A
from analyze import FEATS, auc, fit_pred, load, ratio_ci, rmse_ci
OUT = A.OUT; rng = np.random.default_rng(1)

def setting_agg():
    return pd.read_csv(OUT + "h5_settings.csv", index_col=0)

def h5_auc_ci(B=500):
    d = A.h5_prep(); agg = setting_agg(); rows = []
    trd = d[d.split == "train"].assign(miss=lambda x: (~x.cov_hc).astype(int), bigerr=lambda x: (x.err.abs() > 0.1).astype(int))
    for test in ["heldout_ws", "real"]:
        te = d[d.split == test].assign(miss=lambda x: (~x.cov_hc).astype(int), bigerr=lambda x: (x.err.abs() > 0.1).astype(int)).reset_index(drop=True)
        cells = te.cell.unique(); idx = {c: np.where(te.cell.values == c)[0] for c in cells}
        for target in ["miss", "bigerr"]:
            sc = {k: fit_pred(trd, te, c, target, "logit") for k, c in FEATS.items()}
            pt = {k: auc(te[target], s) for k, s in sc.items()}
            for a_, b_ in [("B_+sandwich", "C_+gap,lev"), ("B_+sandwich", "D_+extrap-check"), ("A_trivial", "B_+sandwich")]:
                dif = []
                for _ in range(B):
                    ix = np.concatenate([idx[c] for c in rng.choice(cells, len(cells))])
                    y = te[target].values[ix]
                    if y.min() == y.max(): continue
                    dif.append(auc(y, sc[b_][ix]) - auc(y, sc[a_][ix]))
                rows.append(dict(level="replication", test=test, target=target, thr=np.nan, from_=a_, to=b_, auc_from=pt[a_], auc_to=pt[b_], dAUC=pt[b_] - pt[a_], lo=np.percentile(dif, 2.5), hi=np.percentile(dif, 97.5), n_settings=len(cells)))
    tr = agg[agg.split == "train"]
    for test in ["heldout_ws", "real"]:
        te = agg[agg.split == test]
        for thr in (0.05, 0.10):
            trt = tr.assign(big=(tr.abs_bias > thr).astype(int)); tet = te.assign(big=(te.abs_bias > thr).astype(int)).reset_index(drop=True)
            sc = {k: fit_pred(trt, tet, c, "big", "logit") for k, c in FEATS.items()}
            for a_, b_ in [("B_+sandwich", "C_+gap,lev"), ("B_+sandwich", "D_+extrap-check"), ("A_trivial", "B_+sandwich")]:
                dif = []
                for _ in range(B):
                    ix = rng.integers(0, len(tet), len(tet)); y = tet.big.values[ix]
                    if y.min() == y.max(): continue
                    dif.append(auc(y, sc[b_][ix]) - auc(y, sc[a_][ix]))
                rows.append(dict(level="setting", test=test, target="abs_bias>thr", thr=thr, from_=a_, to=b_, auc_from=auc(tet.big, sc[a_]), auc_to=auc(tet.big, sc[b_]), dAUC=auc(tet.big, sc[b_]) - auc(tet.big, sc[a_]),
                                 lo=np.percentile(dif, 2.5), hi=np.percentile(dif, 97.5), n_settings=len(tet)))
    t = pd.DataFrame(rows); t.to_csv(OUT + "h5_auc_ci.csv", index=False); print(t.round(3).to_string()); return t

def h5_robust(minrep=10, B=500):
    """Setting-level held-out R2 / increments when settings with fewer than `minrep` valid replications are removed (train and test)."""
    agg = setting_agg(); agg = agg[agg.nrep >= minrep]; tr = agg[agg.split == "train"]; rows = []
    print("settings kept by split:", agg.split.value_counts().to_dict(), "of", setting_agg().split.value_counts().to_dict())
    for test in ["heldout_ws", "real"]:
        te = agg[agg.split == test]; preds = {k: fit_pred(tr, te, c, "log_rmse") for k, c in FEATS.items()}; y = te.log_rmse.values
        r2 = {k: 1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum() for k, p in preds.items()}
        for a_, b_ in [("A_trivial", "B_+sandwich"), ("B_+sandwich", "C_+gap,lev"), ("B_+sandwich", "D_+extrap-check")]:
            dif = []
            for _ in range(B):
                ix = rng.integers(0, len(te), len(te)); yy = y[ix]; den = ((yy - yy.mean()) ** 2).sum()
                dif.append(((yy - preds[a_][ix]) ** 2).sum() / den - ((yy - preds[b_][ix]) ** 2).sum() / den)
            rows.append(dict(test=test, minrep=minrep, n_test=len(te), n_train=len(tr), from_=a_, to=b_, R2_from=r2[a_], R2_to=r2[b_], dR2=r2[b_] - r2[a_], lo=np.percentile(dif, 2.5), hi=np.percentile(dif, 97.5)))
    t = pd.DataFrame(rows); t.to_csv(OUT + "h5_robust_nrep10.csv", index=False); print(t.round(3).to_string()); return t

def h6_div():
    """Diversified GCR vs plain GCR at the same cluster count (same graphs, same seeds per cell name differ), and both vs Bernoulli, per mechanism x p x kc."""
    d = load("h6"); rows = []
    for (mech, p), g in d.groupby(["mech", "p"]):
        for kc in (25, 50):
            a = g[g.cell.str.endswith(f"_gcr{kc}")]; b = g[g.cell.str.endswith(f"_gcr_div{kc}")]
            for est in ["ols_frac", "oracle"]:
                ea, eb = (a[est] - a.truth).values, (b[est] - b.truth).values; q, lo, hi = ratio_ci(eb, ea)
                rows.append(dict(mech=mech, p=float(p), kc=kc, est=est, rmse_gcr=np.sqrt(np.nanmean(ea ** 2)), rmse_div=np.sqrt(np.nanmean(eb ** 2)), ratio_div_vs_gcr=q, lo=lo, hi=hi,
                                 gap_dist_gcr=a.gap_dist.mean(), gap_dist_div=b.gap_dist.mean(), share_treated_gcr=a.share_treated.mean(), share_treated_div=b.share_treated.mean()))
    t = pd.DataFrame(rows); t.to_csv(OUT + "h6_div_vs_gcr.csv", index=False)
    o = t[t.est == "ols_frac"]; print(o.round(3).to_string()); print("ratio div/gcr: CI excludes 1 in", int(((o.lo > 1) | (o.hi < 1)).sum()), "of", len(o), "; below 1:", int((o.hi < 1).sum()), "above 1:", int((o.lo > 1).sum()))
    return t

def h1_summary():
    """H1 in numbers: ratio band, pooled log-log slopes (cell fixed effects) with 95% CI."""
    from scipy import stats
    t = pd.read_csv(OUT + "h1_cells.csv"); sl = pd.read_csv(OUT + "h1_slopes.csv"); sn = sl[sl.kind == "n"]; rows = []
    def fe_slope(u, xcol, groups):
        cells = u.groupby(groups).ngroup(); X = np.c_[pd.get_dummies(cells).astype(float).values, xcol]; y = np.log(u.rmse).values
        b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ b; cov = e @ e / (len(u) - X.shape[1]) * np.linalg.inv(X.T @ X); return b[-1], 1.96 * np.sqrt(cov[-1, -1])
    sn_, hn = fe_slope(t, np.log(t.n.values), ["d_nominal", "p"]); u = t[t.d_nominal >= 20]; sd_, hd = fe_slope(u, np.log(1 + u.dbar.values), ["n", "p"])
    tc = stats.t.ppf(.975, 2); lo = sn.slope - tc * sn.se; hi = sn.slope + tc * sn.se
    rows = [dict(stat="cells", value=len(t)), dict(stat="ratio_in_[0.9,1.1]", value=int(t.ratio.between(.9, 1.1).sum())), dict(stat="ratio_CI_inside_[0.9,1.1]", value=int(((t.ratio_lo >= .9) & (t.ratio_hi <= 1.1)).sum())),
            dict(stat="ratio_CI_excludes_band", value=int(((t.ratio_lo > 1.1) | (t.ratio_hi < .9)).sum())), dict(stat="ratio_min", value=t.ratio.min()), dict(stat="ratio_median", value=t.ratio.median()), dict(stat="ratio_max", value=t.ratio.max()),
            dict(stat="slope_vs_n_FE", value=sn_, half_ci=hn), dict(stat="slope_vs_(1+dbar)_d>=20_FE", value=sd_, half_ci=hd),
            dict(stat="per_(d,p)_n-slopes_outside_-0.5+-0.05", value=int((abs(sn.slope + .5) > .05).sum()), of=len(sn)), dict(stat="per_(d,p)_n-slopes_whose_t95_CI_excludes_band", value=int(((lo > -.45) | (hi < -.55)).sum()), of=len(sn)),
            dict(stat="HC1_se_over_rmse_median", value=(t.hc1_se_mean / t.rmse).median()), dict(stat="max_abs_bias_over_se", value=(t.bias / t.bias_se).abs().max())]
    r = pd.DataFrame(rows); r.to_csv(OUT + "h1_summary.csv", index=False); print(r.round(4).to_string()); return r

def h4_summary():
    """H4 edge-prediction rule on boosting (gbm): cells with |bias|>2SE, sign and 25% agreement, by design."""
    h = pd.read_csv(OUT + "h4_cells.csv"); g = h[h.est == "gbm"].copy(); rows = []
    for des, s in g.groupby("design"):
        s2 = s[s.bias.abs() > 2 * s.bias_se]; sg = np.sign(s2.bias) == np.sign(s2.edge_pred); ok = sg & ((s2.bias - s2.edge_pred).abs() <= .25 * s2.bias.abs())
        rows.append(dict(design=des, cells=len(s), cells_gt_2se=len(s2), sign_agree=int(sg.sum()), within25pct=int(ok.sum()), corr=np.corrcoef(s.bias, s.edge_pred)[0, 1], median_abs_bias=s.bias.abs().median(),
                         median_ratio_meas_over_pred=(s2.bias / s2.edge_pred).median() if len(s2) else np.nan, min_ratio=(s2.bias / s2.edge_pred).min() if len(s2) else np.nan, max_ratio=(s2.bias / s2.edge_pred).max() if len(s2) else np.nan))
    r = pd.DataFrame(rows); r.to_csv(OUT + "h4_summary.csv", index=False); print(r.round(3).to_string()); return r

def real_facts():
    from netgate.sim import real_graph, Graph
    rows = []
    for nm in ("stanford3", "ego"):
        A_, cl = real_graph(nm); g = Graph(A_, cl); sz = np.bincount(g.cl)
        rows.append(dict(graph=nm, n=g.n, edges=int(A_.nnz // 2), mean_deg=g.deg.mean(), median_deg=float(np.median(g.deg)), max_deg=int(g.deg.max()), isolates=int((g.deg == 0).sum()), share_nonisolated=g.nz.mean(),
                         louvain_clusters=int(g.nc), cluster_size_min=int(sz.min()), cluster_size_max=int(sz.max()), cut_share=g.cut, units_deg_gt_200=int((g.deg > 200).sum())))
    r = pd.DataFrame(rows); r.to_csv(OUT + "real_graph_facts.csv", index=False); print(r.round(4).to_string()); return r

if __name__ == "__main__":
    for k in (sys.argv[1:] or ["h5_auc_ci", "h5_robust", "h6_div", "h1_summary", "h4_summary", "real_facts"]): print("=====", k); globals()[k]()
