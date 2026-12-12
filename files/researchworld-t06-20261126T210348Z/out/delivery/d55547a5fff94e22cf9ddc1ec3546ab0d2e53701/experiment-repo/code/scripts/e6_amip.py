"""E6: validity of the first-order (AMIP) estimate against the exact refit, same conclusions, same budgets.

For a z-stratified sample of pair conclusions: the first-order plan of m deletions (the m votes with
the largest first-order effect on Delta, with the effect of a deletion taken once per vote, counts
respected) has predicted shift  sum(effects)  ; the refit applies exactly those deletions and measures the
realised shift of Delta.  m = fraction f of N, f in {0.1%, 0.3%, 1%, 3%}.  Also the sparse-item flag
(min votes of the two items) and the direct pair count.  Output: results/e6_<dataset>.csv
usage: e6_amip.py DATASET [--npairs 60] [--seasons A:B]
"""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
import btlib as B, data

ap = argparse.ArgumentParser()
ap.add_argument("dataset"); ap.add_argument("--npairs", type=int, default=60)
ap.add_argument("--seasons", default="1990:2015"); args = ap.parse_args()
FR = [0.001, 0.003, 0.01, 0.03]


def run(v, label):
    P = v.problem(); b0 = P.fit(); iu, dl, se = P.all_deltas(b0)
    z = np.abs(dl) / se; n = min(args.npairs, len(z)); order = np.argsort(z)
    pick = [s for s in order[np.unique(np.linspace(0, len(z) - 1, n).astype(int))] if abs(dl[s]) > 1e-9]
    acts = [B.BUDGETS["delete"][k] for k in B.BUDGETS["delete"]]
    nvotes = np.zeros(P.d); nd = np.zeros((P.d, P.d))
    for k in range(P.K):
        t = P.C[k].sum(); nvotes[P.I[k]] += t; nvotes[P.J[k]] += t; nd[P.I[k], P.J[k]] += t; nd[P.J[k], P.I[k]] += t
    rows = []
    for s in pick:
        a, b = int(iu[0][s]), int(iu[1][s])
        if dl[s] < 0: a, b = b, a
        d0 = b0[a] - b0[b]
        E = P.effects(b0, a, b, acts, P.C)[:, :3]
        flat = np.argsort(E, axis=None)               # most negative first
        for f in FR:
            m = int(round(f * P.N)); C = P.C.copy(); pred = 0.0; left = m
            for idx in flat:
                k, o = divmod(idx, 3)
                if E[k, o] >= 0 or left <= 0: break
                t = min(left, C[k, o]); C[k, o] -= t; pred += t * E[k, o]; left -= t
            used = m - left
            bb = P.fit(C=C, beta=b0); real = (bb[a] - bb[b]) - d0
            rows.append(dict(dataset=v.meta["name"], slice=label, a=v.items[a], b=v.items[b], z=z[s],
                             n_eff=4 / se[s] ** 2, N=P.N, direct=nd[a, b], min_item_votes=min(nvotes[a], nvotes[b]),
                             frac=f, m=used, delta0=d0, pred_shift=pred, refit_shift=real,
                             delta_after_refit=d0 + real, flipped_refit=bool(d0 + real < -B.EPS),
                             flipped_pred=bool(d0 + pred < -B.EPS)))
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
    out = os.path.join(os.path.dirname(__file__), "..", "..", "results", f"e6_{args.dataset}.csv")
    pd.DataFrame(rows).to_csv(out, index=False); print("wrote", out, len(rows))
