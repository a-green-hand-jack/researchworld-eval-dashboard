"""K6: pairwise ranking accuracy among the top-10% test models (fold r1_10), by true gap bin and budget, with the closed-form
curve for the random sample mean: P(correct)=Phi(gap/SE), SE^2=(1-n/N)(d-gap^2)/n, d = item discordance rate of the pair.

usage: python -m bp.analyze_pairs RAW_DIR OUT_DIR
"""
import sys, os
import numpy as np
import pandas as pd
from scipy.stats import norm
from . import data
from .boot import FamBoot

BINS = [0, 0.5, 1, 2, 4, 100]  # score points, fixed before looking
METHODS = ["rand_mean", "reg_sf", "pre_sf", "irt_aipw", "irt_rand", "anchor", "tiny"]


def pairs_for(bench, raw):
    Y, names, fam = data.load(bench)
    N = Y.shape[1]
    f = f"{raw}/{bench}.parquet"
    if not os.path.exists(f):
        f = f"{raw}/{bench}_a.parquet"  # the original main run of mmlu_pro was split by regime (_a holds r1_10, _b the rest)
    d = pd.read_parquet(f)
    d = d[(d.fold == "r1_10") & d.method.isin(METHODS)]
    rows = []
    te = np.sort(d.model.unique())
    th = Y[te].mean(1)
    iu = np.triu_indices(len(te), 1)
    I, J = iu
    gap = np.abs(th[I] - th[J]) * 100
    disc = np.array([(Y[te[i]] != Y[te[j]]).mean() for i, j in zip(I, J)])
    for (n, m), g in d.groupby(["n", "method"]):
        g = g.sort_values(["draw", "model"])
        D = g.draw.nunique()
        est = g.est.values.reshape(D, len(te)).astype(np.float64)
        diff = est[:, I] - est[:, J]
        sgn = np.sign(th[I] - th[J])
        corr = ((np.sign(diff) * sgn) > 0).mean(0) + 0.5 * (diff == 0).mean(0)
        se = np.sqrt(np.maximum((1 - n / N) * (disc - (gap / 100) ** 2), 1e-12) / n)
        cf = norm.cdf(gap / 100 / se)
        rows.append(pd.DataFrame(dict(bench=bench, n=n, method=m, i=te[I], j=te[J], fam_i=fam[te[I]], fam_j=fam[te[J]], gap=gap,
                                      discordance=disc, correct=corr, closed_form=cf)))
    return pd.concat(rows)


if __name__ == "__main__":
    raw, out = sys.argv[1:3]
    os.makedirs(out, exist_ok=True)
    P = pd.concat([pairs_for(b, raw) for b in data.OPENLLM])
    P.to_parquet(f"{out}/pairwise_pairs.parquet")
    P = P[P.gap > 0]
    P["bin"] = pd.cut(P.gap, BINS, right=False)
    fams = sorted(set(P.fam_i) | set(P.fam_j))
    fb = FamBoot(fams, B=1000, seed=2)
    idx = {f: k for k, f in enumerate(fb.fams)}
    rows = []
    for (n, m, bn), g in P.groupby(["n", "method", "bin"], observed=True):
        if len(g) < 10:
            continue
        w = fb.C[:, [idx[f] for f in g.fam_i]] * fb.C[:, [idx[f] for f in g.fam_j]]
        sw = np.maximum(w.sum(1), 1e-12)
        acc = (w @ g.correct.values) / sw
        cf = (w @ g.closed_form.values) / sw
        rows.append(dict(n=n, method=m, gap_bin=str(bn), pairs=len(g), accuracy=g.correct.mean(), acc_lo=np.percentile(acc, 2.5),
                         acc_hi=np.percentile(acc, 97.5), closed_form=g.closed_form.mean(), cf_lo=np.percentile(cf, 2.5), cf_hi=np.percentile(cf, 97.5),
                         mean_discordance=g.discordance.mean()))
    pd.DataFrame(rows).to_csv(f"{out}/k6_pairwise_by_gap.csv", index=False)
    # smallest gap resolved at 90% pairwise accuracy for rand_mean: first bin centre where accuracy >= 0.9 (descriptive)
    print("pairs done")
