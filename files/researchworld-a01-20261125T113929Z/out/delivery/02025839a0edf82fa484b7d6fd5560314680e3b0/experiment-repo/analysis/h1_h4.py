"""H1 (rule x curvature breadth) and H4 (curvature compresses rule differences). Score space, ceiling (a), r=1, top targets."""
import json, sys
import numpy as np, pandas as pd
from common import *

FAMILY = ["mean", "geomean", "pm-1", "min", "median", "borda", "copeland"]


def kstar_mean(ar, t, w=None):
    """fewest tasks whose full headroom closes the weighted-mean gap (min-count attack, gamma->1 limit with ceiling a)."""
    w = np.full(ar.n, 1.0 / ar.n) if w is None else np.asarray(w)
    inst = ar.inst(t, 1.0, "score", 1)
    m = inst.threshold(("wm", tuple(w)))
    G = m - w @ inst.s
    if G <= 0:
        return 0
    hr = np.sort(w * (inst.u - inst.s))[::-1]
    c = np.cumsum(hr)
    return int(np.searchsorted(c, G) + 1) if c[-1] >= G else np.nan


def h1(tag="main", sigma_tag=None, out=None):
    rows = []
    for bn in ("oll", "helm"):
        try:
            d = results(tag, bn)
        except ValueError:
            continue
        d = d[(d.space == "score") & (d.r == 1) & (d.target_set == "top") & d.feasible.astype(bool)]
        ar = arena(bn)
        n = ar.n
        p = d.pivot_table(index="target", columns=["rule", "gamma"], values=["n_eff", "touched"], aggfunc="first")
        ts = p.index.values
        w = np.array(ar.w) if ar.w is not None else None
        kmean = np.array([kstar_mean(ar, t) for t in ts])
        rec = dict(board=bn, n=n, targets=len(ts))
        for rn in ("mean", "official"):
            if ("n_eff", rn, 2.0) not in p.columns:
                continue
            ne2 = p[("n_eff", rn, 2.0)].values
            k1 = kmean if rn == "mean" else np.array([kstar_mean(ar, t, w) for t in ts])
            rec[f"{rn}_kstar_med"] = float(np.nanmedian(k1))
            rec[f"{rn}_share_kstar_le_ceil_n4"] = float(np.nanmean(k1 <= np.ceil(n / 4)))
            rec[f"{rn}_touched_g1_med"] = float(np.nanmedian(p[("touched", rn, 1.0)]))
            rec[f"{rn}_neff_g2_med"] = float(np.nanmedian(ne2))
            rec[f"{rn}_share_neff_ge_n2"] = float(np.mean(ne2 >= n / 2))
            rec[f"{rn}_share_neff_lt_n4"] = float(np.mean(ne2 < n / 4))
            diff = (ne2 - k1) / n
            rec[f"{rn}_dbreadth_med"] = float(np.nanmedian(diff))
            rec[f"{rn}_dbreadth_ci"] = boot_ci(diff[~np.isnan(diff)], np.nanmedian, blocks=rank_blocks(p.index.map(lambda t: ar.status_rank[t])[~np.isnan(diff)]))[1:]
            if ("n_eff", "median", 2.0) in p.columns:
                rec[f"{rn}_share_median_neff_lt_mean"] = float(np.mean(p[("n_eff", "median", 2.0)].values < ne2))
        for rn in ("mean", "median", "borda", "copeland", "min", "max", "q_top", "q_low", "geomean"):
            for g in (1.0, 2.0, 4.0):
                if ("n_eff", rn, g) in p.columns:
                    rec[f"neff_{rn}_g{g:g}"] = float(np.nanmedian(p[("n_eff", rn, g)]))
                    rec[f"touched_{rn}_g{g:g}"] = float(np.nanmedian(p[("touched", rn, g)]))
        rows.append(rec)
    df = pd.DataFrame(rows)
    return df


def h4(tag="main"):
    rows = []
    for bn in ("oll", "helm"):
        try:
            d = results(tag, bn)
        except ValueError:
            continue
        d = d[(d.space == "score") & (d.r == 1) & (d.target_set == "top") & d.feasible.astype(bool) & d.rule.isin(FAMILY)]
        ar = arena(bn)
        W = d.pivot_table(index=["target", "gamma"], columns="rule", values="cost", aggfunc="first")
        W = W.dropna(subset=[c for c in FAMILY if c in W.columns])
        fam = [c for c in FAMILY if c in W.columns]
        floor = 1e-9
        lr = np.log(np.maximum(W[fam].max(1), floor) / np.maximum(W[fam].min(1), floor))
        lr = lr.unstack("gamma")
        for g2 in (1.5, 2.0, 3.0, 4.0):
            comp = (lr[1.0] - lr[g2]).dropna()   # log of (ratio at gamma=1 / ratio at gamma=g2)
            ts = comp.index.values
            est, lo, hi = boot_ci(comp.values, np.median, blocks=rank_blocks([ar.status_rank[t] for t in ts]))
            comp_r = (lr[1.0] - lr[g2] / g2).dropna()    # same on the root scale I^(1/gamma) (sigma-units of investment, comparable across gamma)
            er, lor, hir = boot_ci(comp_r.values, np.median, blocks=rank_blocks([ar.status_rank[t] for t in comp_r.index.values]))
            rows.append(dict(board=bn, gamma2=g2, targets=len(ts), family=",".join(fam),
                             compression_root_med=float(np.exp(er)), root_ci_lo=float(np.exp(lor)), root_ci_hi=float(np.exp(hir)),
                             ratio_g2_root_med=float(np.exp(np.median(lr[g2].dropna() / g2))),
                             ratio_g1_med=float(np.exp(np.median(lr[1.0].dropna()))),
                             ratio_g2_med=float(np.exp(np.median(lr[g2].dropna()))),
                             compression_med=float(np.exp(est)), ci_lo=float(np.exp(lo)), ci_hi=float(np.exp(hi)),
                             share_compressed=float((comp > 0).mean())))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50)
    tag = sys.argv[1] if len(sys.argv) > 1 else "main"
    a = h1(tag); b = h4(tag)
    a.T.to_csv(f"{ROOT}/results/tables/h1_{tag}.csv"); b.to_csv(f"{ROOT}/results/tables/h4_{tag}.csv", index=False)
    print(a.T); print(b)
