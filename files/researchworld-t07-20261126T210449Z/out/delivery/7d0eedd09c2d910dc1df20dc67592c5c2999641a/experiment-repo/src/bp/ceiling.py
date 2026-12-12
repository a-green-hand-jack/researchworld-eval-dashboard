"""K9 ceiling: best FIXED item subset (one subset for all test models), selected on one half of the
fold's test models (family-wise split) and evaluated on the other half. Non-deployable: it uses
test-model labels. Greedy forward selection + swap passes minimising sum_i (mean_I y_i - theta_i)^2
over the selection half.

usage: python -m bp.ceiling BENCH OUT.parquet --budgets 10,25,50,100,200
"""
import argparse
import numpy as np
import pandas as pd
from . import data


def select(Z, n, swaps=2, rng=None):
    """Z (t,N) = y - theta for selection models; return n item indices minimising ||mean_I Z||^2."""
    t, N = Z.shape
    v = np.zeros(t)
    chosen = []
    avail = np.ones(N, bool)
    for _ in range(n):
        score = ((v[:, None] + Z) ** 2).sum(0)
        score[~avail] = np.inf
        j = int(np.argmin(score))
        chosen.append(j); avail[j] = False; v += Z[:, j]
    for _ in range(swaps):
        for pos in rng.permutation(n):
            j0 = chosen[pos]
            v0 = v - Z[:, j0]
            score = ((v0[:, None] + Z) ** 2).sum(0)
            score[~avail] = np.inf
            j = int(np.argmin(score))
            if score[j] < ((v0 + Z[:, j0]) ** 2).sum():
                avail[j0] = True; avail[j] = False; chosen[pos] = j; v = v0 + Z[:, j]
    return np.array(chosen)


def family_halves(fam_te, seed):
    rng = np.random.default_rng(seed)
    fams = list(dict.fromkeys(fam_te[rng.permutation(len(fam_te))]))
    sizes = {f: int((fam_te == f).sum()) for f in fams}
    a, b = [], []
    la = lb = 0
    for f in sorted(fams, key=lambda f: -sizes[f]):
        if la <= lb:
            a.append(f); la += sizes[f]
        else:
            b.append(f); lb += sizes[f]
    return np.isin(fam_te, a)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("bench"); ap.add_argument("out")
    ap.add_argument("--budgets", default="10,25,50,100,200")
    ap.add_argument("--regimes", default="r1_10,r0,r2,r1_5,r1_20,thin_top,thin_rand,r3")
    a = ap.parse_args()
    Y, names, fam = data.load(a.bench)
    N = Y.shape[1]
    rows, seen = [], set()
    for reg in a.regimes.split(","):
        for fname, src, te in data.folds(Y, fam, reg):
            key = frozenset(te.tolist())
            if key in seen or len(te) < 4:
                continue
            seen.add(key)
            Yt = Y[te]; th = Yt.mean(1)
            half = family_halves(fam[te], 0)
            if half.all() or (~half).all():
                continue
            for n in [int(x) for x in a.budgets.split(",")]:
                if n >= N:
                    continue
                for sel_mask in (half, ~half):
                    rng = np.random.default_rng(n)
                    I = select(Yt[sel_mask] - th[sel_mask, None], n, rng=rng)
                    ev = ~sel_mask
                    est_ev = Yt[ev][:, I].mean(1)
                    est_in = Yt[sel_mask][:, I].mean(1)
                    rows.append(pd.DataFrame(dict(
                        bench=a.bench, fold=fname, n=n, model=np.concatenate([te[ev], te[sel_mask]]),
                        split=["heldout"] * ev.sum() + ["selection"] * sel_mask.sum(),
                        err=np.concatenate([est_ev - th[ev], est_in - th[sel_mask]]))))
            print(a.bench, fname, flush=True)
            pd.concat(rows).to_parquet(a.out)
