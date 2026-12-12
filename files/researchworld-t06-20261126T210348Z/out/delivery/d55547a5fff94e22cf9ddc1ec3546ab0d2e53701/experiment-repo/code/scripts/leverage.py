"""Leverage / influence-tail diagnostic for H2b (why d may differ from 1/2).

For a z-stratified sample of pair conclusions per dataset slice, the first-order effect of deleting one
vote of each class on Delta (oriented Delta>0), in units  g = |effect| * sqrt(n_eff) / sigma_Delta.
Theory (balanced p, leverage ~ 1/n_eff): g ~ 1/a for every helpful vote.  Reported over *helpful* votes
(those whose deletion lowers Delta), vote-weighted: quantiles, the max, and the mean over the top 1% votes
(what a greedy attack consumes first).  Also the E6 validity quantity: first-order estimate amip_k vs
the refit k_found is done in analyze.py from E1 output.
usage: leverage.py DATASET [--npairs 60] [--seasons A:B]      writes results/leverage_<dataset>.csv
"""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
import btlib as B, data

ap = argparse.ArgumentParser()
ap.add_argument("dataset"); ap.add_argument("--npairs", type=int, default=60)
ap.add_argument("--seasons", default="1990:2015"); args = ap.parse_args()


def run(v, label):
    P = v.problem(); b0 = P.fit(); iu, dl, se = P.all_deltas(b0)
    z = np.abs(dl) / se; n = min(args.npairs, len(z)); order = np.argsort(z)
    pick = [s for s in order[np.unique(np.linspace(0, len(z) - 1, n).astype(int))] if abs(dl[s]) > 1e-9]
    acts = [B.BUDGETS["delete"][k] for k in B.BUDGETS["delete"]]
    rows = []
    for s in pick:
        a, b = int(iu[0][s]), int(iu[1][s])
        if dl[s] < 0: a, b = b, a
        E = P.effects(b0, a, b, acts, P.C)            # (K, A): effect of deleting one vote of each outcome
        w = P.C[:, :3]; g = -E[:, :3] * np.sqrt(4 / se[s] ** 2) / se[s]    # helpful if E<0 -> g>0
        m = (g > 0) & (w > 0)
        gv, wv = g[m], w[m]
        o = np.argsort(-gv); gv, wv = gv[o], wv[o]; cw = np.cumsum(wv) / wv.sum()
        q = lambda p: float(gv[min(np.searchsorted(cw, p), len(gv) - 1)])      # vote-weighted quantile of g
        top = max(1, int(round(0.01 * wv.sum()))); ct = np.cumsum(wv)
        j = np.searchsorted(ct, top); mean_top = float(np.average(gv[: j + 1], weights=np.minimum(wv[: j + 1], top)))
        rows.append(dict(dataset=v.meta["name"], slice=label, a=v.items[a], b=v.items[b], z=z[s],
                         n_eff=4 / se[s] ** 2, N=P.N, g_max=float(gv[0]), g_top1pct=mean_top,
                         g_p50=q(0.5), g_p90=q(0.1), helpful_votes=float(wv.sum())))
    return rows


if __name__ == "__main__":
    rows = []
    if args.dataset == "nba":
        a, b = args.seasons.split(":")
        for yr, v in sorted(data.nba_seasons(int(a), int(b)).items()):
            if int(yr) % 3: continue
            rows += run(v, str(yr))
    else:
        v = {"arena": data.arena55k, "mth": data.mtbench_human, "mtg": data.mtbench_gpt4}[args.dataset]()
        rows += run(v, args.dataset)
    out = os.path.join(os.path.dirname(__file__), "..", "..", "results", f"leverage_{args.dataset}.csv")
    pd.DataFrame(rows).to_csv(out, index=False); print("wrote", out, len(rows))
