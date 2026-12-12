"""C0b: SYNTHETIC BT data (declared): greedy vs local search at realistic sizes, and the reference constant c
when the data are exactly BT (no overdispersion, no dependence).  usage: c0_synthetic_large.py [ncpu]"""
import os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.path.insert(0, "/hutian/repo")
import numpy as np, pandas as pd
from multiprocessing import Pool
from lbstab import bt, data, search


def task(a):
    m, n, sd, rep = a
    rng = np.random.default_rng(555 + 1000 * m + n + rep)
    th = np.sort(rng.normal(0, sd, m))[::-1]
    # pairs sampled uniformly (balanced design); outcomes from BT, no ties
    i = rng.integers(0, m, n); j = (i + rng.integers(1, m, n)) % m
    y = np.where(rng.random(n) < 1 / (1 + np.exp(-(th[i] - th[j]))), 2, 0)
    ds = data.build("syn", i, j, y, np.arange(n), items_all=list(range(m)))
    cnt = ds.counts(); d = ds.design
    beta, H = bt.fit(d, cnt)
    order = np.argsort(-beta); t = order[0]
    rows = []
    for c in order[1:4]:
        delta, var, I, z = bt.delta_info(d, beta, H, t, c)
        for arm in ("RM", "FL", "INS"):
            g = search.greedy(d, cnt, t, c, arm)
            if g is None:
                continue
            l = search.local_search(d, cnt, t, c, arm, g, max_fits=800)
            rows.append(dict(m=m, n=n, sd=sd, rep=rep, rank=int(np.where(order == c)[0][0]) + 1, arm=arm, z=z, I=I, k_greedy=g.k, k_ls=l.k,
                             c_greedy=g.k / (z * np.sqrt(I)), c_ls=l.k / (z * np.sqrt(I)), true_top_is_top=bool(np.argmax(th) == t),
                             z_true_gap=float((th[order[0]] - th[order[np.where(order == c)[0][0]]]) * np.sqrt(I))))
    return rows


if __name__ == "__main__":
    ncpu = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    T = [(m, n, sd, r) for m in (6, 30) for n in (1000, 5000) for sd in (0.3, 0.6) for r in range(60)]
    t0 = time.time(); res = []
    with Pool(ncpu) as p:
        for i, r in enumerate(p.imap_unordered(task, T)):
            res += r
            if i % 40 == 0: print(i, len(T), f"{time.time()-t0:.0f}s", flush=True)
    df = pd.DataFrame(res); df.to_csv("/hutian/repo/results/raw/c0_synthetic_large.csv.gz", index=False)
    df["gap"] = df.k_greedy / df.k_ls
    print(df.groupby(["m", "n", "arm"])[["gap", "c_ls"]].agg(["median", "mean", "max"]).round(3))
