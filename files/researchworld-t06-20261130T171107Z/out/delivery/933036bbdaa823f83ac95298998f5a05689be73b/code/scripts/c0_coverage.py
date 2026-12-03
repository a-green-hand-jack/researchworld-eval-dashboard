"""C0d: coverage of the confidence procedures on SYNTHETIC BT data (declared; truth known).
Per setting (m items, n battles, sd of true scores): REPS boards; for (a) the pair fixed by the TRUTH (true best vs true
second best) and (b) the pair chosen by the DATA (fitted best vs fitted second best, the situation of every leaderboard):
the 95% Wald interval of Delta (model SE) and the 95% percentile vote-bootstrap interval cover the true Delta?
Also: P(fitted top == true top).  usage: c0_coverage.py [ncpu]"""
import os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/hutian/repo")
import numpy as np, pandas as pd
from multiprocessing import Pool
from lbstab import bt, data

REPS, NB = 150, 80


def task(a):
    m, n, sd, rep = a
    rng = np.random.default_rng(777 + 1000 * m + n + 7 * rep + int(100 * sd))
    th = np.sort(rng.normal(0, sd, m))[::-1]
    i = rng.integers(0, m, n); j = (i + rng.integers(1, m, n)) % m
    y = np.where(rng.random(n) < 1 / (1 + np.exp(-(th[i] - th[j]))), 2, 0)
    ds = data.build("syn", i, j, y, np.arange(n), items_all=list(range(m)))
    d = ds.design
    cnt = ds.counts(); beta, H = bt.fit(d, cnt)
    # item index in the fitted design = original index (all items present); verify
    assert d.m == m
    order = np.argsort(-beta)
    pairs = {"truth": (0, 1), "data": (int(order[0]), int(order[1]))}
    bs = []
    for _ in range(NB):
        k = rng.integers(0, n, n)
        cb = np.bincount(ds.cell[k] * 3 + ds.y[k], minlength=ds.C * 3).reshape(ds.C, 3)
        bs.append(bt.fit(d, cb, beta)[0])
    bs = np.array(bs)
    out = []
    for nm, (t, c) in pairs.items():
        D = th[t] - th[c]
        delta, var, I, z = bt.delta_info(d, beta, H, t, c)
        w = 1.96 * np.sqrt(var)
        bd = bs[:, t] - bs[:, c]
        lo, hi = np.percentile(bd, [2.5, 97.5])
        out.append(dict(m=m, n=n, sd=sd, rep=rep, pair=nm, delta_hat=delta, delta_true=D, z=z, wald_cover=bool(abs(delta - D) <= w),
                        boot_cover=bool(lo <= D <= hi), boot_se_over_model_se=float(bd.std(ddof=1) * np.sqrt(I)), top_correct=bool(order[0] == 0)))
    return out


if __name__ == "__main__":
    ncpu = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    T = [(m, n, sd, r) for m in (6, 30) for n in (1000, 5000) for sd in (0.3, 0.6) for r in range(REPS)]
    t0 = time.time(); res = []
    with Pool(ncpu) as p:
        for k, r in enumerate(p.imap_unordered(task, T, chunksize=4)):
            res += r
            if k % 100 == 0: print(k, len(T), f"{time.time()-t0:.0f}s", flush=True)
    df = pd.DataFrame(res); df.to_csv("/hutian/repo/results/raw/c0_coverage.csv.gz", index=False)
    g = df.groupby(["m", "n", "sd", "pair"]).agg(wald=("wald_cover", "mean"), boot=("boot_cover", "mean"), se_ratio=("boot_se_over_model_se", "median"),
                                              top_correct=("top_correct", "mean"), reps=("rep", "count")).round(3)
    print(g)
