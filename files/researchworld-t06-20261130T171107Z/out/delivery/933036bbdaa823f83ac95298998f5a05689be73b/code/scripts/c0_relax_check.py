"""C0c: LP-relaxation lower estimate vs exhaustive exact k* on the tiny SYNTHETIC instances of c0_synthetic.py (same seeds).
Checks LB <= exact <= greedy and the tightness of the bracket."""
import os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, '/hutian/repo')
from multiprocessing import Pool
import numpy as np, pandas as pd
from lbstab import bt, data, search, exact, relax

ex = pd.read_csv('/hutian/repo/results/raw/c0_synthetic_exact.csv.gz')


def inst_rows(a_):
    m, n_range, inst_target = a_
    rng = np.random.default_rng(1000 + m)
    rows = []
    for inst in range(inst_target + 1):
        th = np.sort(rng.normal(0, 0.5, m))[::-1]
        n = int(rng.integers(*n_range))
        a = rng.integers(0, m, n); b = (a + rng.integers(1, m, n)) % m
        y = np.where(rng.random(n) < 1 / (1 + np.exp(-(th[a] - th[b]))), 2, 0)
        if inst < inst_target:
            continue
        ds = data.build('syn', a, b, y, np.arange(n), items_all=list(range(m)))
        if ds.design.m < m:
            return rows
        cnt = ds.counts(); d = ds.design
        beta, H = bt.fit(d, cnt)
        order = np.argsort(-beta); t = order[0]
        for c in order[1:3]:
            for arm in ['RM', 'FL', 'INS']:
                g = search.greedy(d, cnt, t, c, arm)
                lb, lbi, viol = relax.lower_estimate(d, cnt, t, c, arm, g, starts=6, maxiter=150)
                rk = int(np.where(order == c)[0][0]) + 1
                e = ex[(ex.m == m) & (ex.inst == inst) & (ex.arm == arm) & (ex['rank'] == rk)]
                rows.append(dict(m=m, inst=inst, arm=arm, rank=rk, lb=lb, lb_int=lbi, viol=viol,
                                 greedy=g.k if g else np.nan, exact=float(e.exact.iloc[0]) if len(e) else np.nan))
    return rows


if __name__ == "__main__":
    ncpu = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    T = [(3, (30, 60), i) for i in range(60)] + [(4, (24, 40), i) for i in range(40)]
    rows = []; t0 = time.time()
    with Pool(ncpu) as p:
        for i, r in enumerate(p.imap_unordered(inst_rows, T)):
            rows += r
            if i % 10 == 0: print(i, len(T), f"{time.time()-t0:.0f}s", flush=True)
    df = pd.DataFrame(rows)
    df.to_csv('/hutian/repo/results/raw/c0_relax_check.csv.gz', index=False)
    ok = df.dropna(subset=['exact', 'greedy'])
    ok = ok[ok.viol < 1e-6]
    print(len(df), 'rows,', len(ok), 'with exact and feasible LB')
    print('LB_int > exact (violations):', int((ok.lb_int > ok.exact).sum()), ' LB_int==exact frac', float((ok.lb_int == ok.exact).mean()))
    print((ok.exact / ok.lb_int).groupby([ok.m, ok.arm]).agg(['median', 'mean', 'max']).round(3))
