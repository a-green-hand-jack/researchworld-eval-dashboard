"""H3: frontier density vs initial rank as predictors of I*_1. Standardised OLS, block-bootstrap CIs (blocks of 10 status-quo ranks)."""
import sys
import numpy as np, pandas as pd
from common import *

DENS_SCALE = {"0.5": 0.5, "0.25": 0.25, "1": 1.0}


def feats(ar, ts, scale=0.5):
    off = ar.official
    sd = off[ar.order[:50]].std()
    lead = off[ar.order[0]]
    rows = []
    for t in ts:
        above = off > off[t]
        dens = int(np.sum(above & (off <= off[t] + scale * sd)))
        gap = float(lead - off[t]) if ar.status_rank[t] > 1 else float(off[t] - off[ar.order[1]])
        rows.append(dict(target=int(t), gap=gap, density=dens, rank=int(ar.status_rank[t])))
    return pd.DataFrame(rows).set_index("target")


def std_ols(X, y):
    Xs = (X - X.mean(0)) / X.std(0, ddof=0); ys = (y - y.mean()) / y.std()
    A = np.c_[np.ones(len(ys)), Xs]
    return np.linalg.lstsq(A, ys, rcond=None)[0][1:]


def run(d, F, cols=("gap", "density", "rank"), log=False, B=1000, seed=SEED):
    d = d.join(F, how="inner").dropna()
    d = d[np.isfinite(d.cost)]
    y = np.log(np.maximum(d.cost.values, 1e-9)) if log else d.cost.values
    X = d[list(cols)].values.astype(float)
    if np.any(X.std(0) == 0):
        return None
    b = std_ols(X, y)
    rng = np.random.default_rng(seed)
    blk = rank_blocks(d["rank"].values); ub = np.unique(blk); groups = [np.where(blk == k)[0] for k in ub]
    bs = []
    for _ in range(B):
        idx = np.concatenate([groups[i] for i in rng.integers(0, len(ub), len(ub))])
        if np.any(X[idx].std(0) == 0):
            continue
        bs.append(std_ols(X[idx], y[idx]))
    bs = np.array(bs)
    out = dict(n=len(d))
    for i, c in enumerate(cols):
        out[f"beta_{c}"] = b[i]; out[f"{c}_ci"] = tuple(np.percentile(bs[:, i], [2.5, 97.5]).round(3))
    di, ri = cols.index("density"), cols.index("rank")
    diff = np.abs(bs[:, di]) - np.abs(bs[:, ri])
    out["abs_dens_minus_abs_rank"] = abs(b[di]) - abs(b[ri])
    out["diff_ci"] = tuple(np.percentile(diff, [2.5, 97.5]).round(3))
    out["dens_wins"] = bool(out["diff_ci"][0] > 0)
    return out


def variance_decomp(W):
    """share of variance of log I*_1 (rules x targets table) explained by rule and by target main effects."""
    L = np.log(np.maximum(W.values, 1e-9))
    L = L[np.isfinite(L).all(1)]
    gm = L.mean(); rm = L.mean(0); tm = L.mean(1)
    ss_tot = ((L - gm) ** 2).sum(); ss_r = L.shape[0] * ((rm - gm) ** 2).sum(); ss_t = L.shape[1] * ((tm - gm) ** 2).sum()
    return dict(rule=ss_r / ss_tot, target=ss_t / ss_tot, interaction=1 - (ss_r + ss_t) / ss_tot, n=L.shape[0])


if __name__ == "__main__":
    tag = sys.argv[1] if len(sys.argv) > 1 else "main"
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50)
    rows, vd = [], []
    for bn in ("oll", "helm"):
        try:
            d = results(tag, bn)
        except ValueError:
            continue
        ar = arena(bn)
        d = d[(d.space == "score") & (d.r == 1) & d.feasible.astype(bool)]
        settings = [("top", d[d.target_set == "top"])]
        if (d.target_set == "rand").any():
            settings.append(("rand", d[d.target_set == "rand"]))
        for sname, dd in settings:
            for rule in ("mean", "median", "official"):
                for g in (1.0, 2.0):
                    x = dd[(dd.rule == rule) & (dd.gamma == g)].set_index("target")[["cost"]]
                    if len(x) < 15:
                        continue
                    for sc in ("0.5", "0.25", "1"):
                        F = feats(ar, x.index.values, DENS_SCALE[sc])
                        for lg in (False, True):
                            o = run(x, F, log=lg)
                            if o:
                                rows.append(dict(board=bn, setting=sname, rule=rule, gamma=g, dens_scale=sc, log=lg, **o))
        top = d[(d.target_set == "top") & (d.gamma == 2.0)]
        fam = ["mean", "geomean", "pm-1", "min", "median", "borda", "copeland"]
        W = top.pivot_table(index="target", columns="rule", values="cost", aggfunc="first")
        W = W[[c for c in fam if c in W.columns]].dropna()
        if len(W) > 5:
            vd.append(dict(board=bn, **variance_decomp(W)))
    df = pd.DataFrame(rows)
    df.to_csv(f"{ROOT}/results/tables/h3_{tag}.csv", index=False)
    pd.DataFrame(vd).to_csv(f"{ROOT}/results/tables/h3_variance_{tag}.csv", index=False)
    print(df[(df.dens_scale == "0.5") & (df.log == False)].drop(columns=["dens_scale", "log"])); print(pd.DataFrame(vd))
