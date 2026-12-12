"""H6: practicality of the cheapest rank-1 attack on the observed fine-tune gain scale (OLL only).
(a) literal: cheapest attack under ceiling (a) has every delta_j <= q95 observed gain of task j;
(a') ceiling (c): an attack exists with every delta_j <= q95_j (u_j = s_tj + q95_j), from the sens_cc run.
Targets: status-quo top-10. CI: bootstrap over targets."""
import pickle, glob, sys
import numpy as np, pandas as pd
from common import *
from src import plausibility as P

FAM = ["mean", "geomean", "pm-1", "min", "median", "borda", "copeland"]


def gain_scale():
    b = board("oll")
    pairs = P.gain_pairs(b); G = P.gains(b, pairs)
    med_pos = np.array([np.median(G[G[:, j] > 0, j]) if np.any(G[:, j] > 0) else 1e-6 for j in range(G.shape[1])])
    return dict(pairs=len(pairs), q50=np.maximum(med_pos, 1e-6), q95=P.gain_quantile(G), G=G)


def load_deltas(tag):
    D = {}
    for f in sorted(glob.glob(f"{ROOT}/results/raw/{tag}_oll_s*.pkl")):
        D.update(pickle.load(open(f, "rb")))
    return D


def frac_ci(x, B=5000, seed=SEED):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    bs = x[rng.integers(0, len(x), (B, len(x)))].mean(1)
    return float(x.mean()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def spread(M, B=5000, seed=SEED):
    """M: targets x rules 0/1 matrix; max-min fraction difference between rules, bootstrap over targets."""
    rng = np.random.default_rng(seed)
    f = M.mean(0); est = f.max() - f.min()
    bs = []
    for _ in range(B):
        m = M.values[rng.integers(0, len(M), len(M))].mean(0); bs.append(m.max() - m.min())
    return float(est), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)), M.columns[f.argmax()] if hasattr(M, "columns") else None, M.columns[f.argmin()] if hasattr(M, "columns") else None


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    gs = gain_scale(); ar = arena("oll"); n = ar.n
    print("fine-tune/base pairs:", gs["pairs"], " median per-task q95 gain:", np.median(gs["q95"]).round(3))
    res = results("main", "oll"); D = load_deltas("main")
    rows = []
    for ntop in (10, 40):
        top = res[(res.status_rank <= ntop) & (res.space == "score") & (res.r == 1) & (res.target_set == "top")]
        for g in (1.0, 2.0, 4.0):
            for rn in FAM + ["official", "q_top", "q_low", "max", "pm0.5", "pm2"]:
                x = top[(top.rule == rn) & (top.gamma == g)]
                for _, r in x.iterrows():
                    d = D.get((int(r.target), rn, g, "score", 1))
                    if d is None or not r.feasible:
                        continue
                    mult95 = np.max(np.where(d > 1e-6, d / np.maximum(gs["q95"], 1e-9), 0))
                    mult50 = np.max(np.where(d > 1e-6, d / gs["q50"], 0))
                    avg = float(d.sum() / n)
                    obs = gs["G"].mean(1)                       # observed mean-over-tasks gain of each fine-tune over its base
                    rows.append(dict(ntop=ntop, rule=rn, gamma=g, target=int(r.target), mult95=mult95, mult50=mult50,
                                     avg_pts=avg, obs_frac_ge=float(np.mean(obs >= avg)),
                                     within95=bool(mult95 <= 1.0), total_pts=float(d.sum()), touched=int(r.touched)))
    A = pd.DataFrame(rows); A.to_csv(f"{ROOT}/results/tables/h6_ceilingA.csv", index=False)
    out = []
    for (ntop, g, rn), x in A.groupby(["ntop", "gamma", "rule"]):
        est, lo, hi = frac_ci(x.within95.values)
        out.append(dict(ntop=ntop, gamma=g, rule=rn, n=len(x), frac_within95=est, lo=lo, hi=hi, median_mult95=x.mult95.median(), median_avg_pts=x.avg_pts.median(), median_obs_frac_ge=x.obs_frac_ge.median(),
                        median_total_pts=x.total_pts.median()))
    T = pd.DataFrame(out); T.to_csv(f"{ROOT}/results/tables/h6_summary_a.csv", index=False)
    print(T[(T.gamma == 2.0)])
    # ceiling (c) from the sens run (feasible = an attack within q95 exists)
    try:
        c = results("sens_cc", "oll")
        c = c[(c.space == "score") & (c.r == 1) & (c.target_set == "top")]
        out = []
        for ntop in (10, 40):
            cc = c[c.status_rank <= ntop]
            for g in (1.0, 2.0, 4.0):
                M = cc[cc.gamma == g].pivot_table(index="target", columns="rule", values="feasible", aggfunc="first").astype(float)
                fam = [r for r in FAM if r in M.columns]
                for rn in M.columns:
                    est, lo, hi = frac_ci(M[rn].values)
                    out.append(dict(ntop=ntop, gamma=g, rule=rn, n=len(M), frac_feasible=est, lo=lo, hi=hi))
                sp = spread(M[fam]); out.append(dict(ntop=ntop, gamma=g, rule="SPREAD(F)", n=len(M), frac_feasible=sp[0], lo=sp[1], hi=sp[2], most=sp[3], least=sp[4]))
        C = pd.DataFrame(out); C.to_csv(f"{ROOT}/results/tables/h6_summary_c.csv", index=False)
        print(C[(C.gamma == 2.0)])
    except ValueError as e:
        print("no sens_cc", e)
