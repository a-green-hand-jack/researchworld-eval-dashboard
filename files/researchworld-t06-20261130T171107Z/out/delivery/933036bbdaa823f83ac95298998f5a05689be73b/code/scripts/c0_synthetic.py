"""C0: validity of greedy / local search against exhaustive exact k* on tiny SYNTHETIC BT instances.
Synthetic data (declared): true theta ~ N(0, 0.5^2) sorted, votes from the BT model.  Seeds fixed."""
import sys, json, time
import numpy as np, pandas as pd
sys.path.insert(0, '/hutian/repo')
from lbstab import bt, data, search, exact

rows = []
t0 = time.time()
for m, n_range, ninst in [(3, (30, 60), 60), (4, (24, 40), 40)]:
    rng = np.random.default_rng(1000 + m)
    for inst in range(ninst):
        th = np.sort(rng.normal(0, 0.5, m))[::-1]
        n = int(rng.integers(*n_range))
        a = rng.integers(0, m, n); b = (a + rng.integers(1, m, n)) % m
        y = np.where(rng.random(n) < 1 / (1 + np.exp(-(th[a] - th[b]))), 2, 0)
        ds = data.build('syn', a, b, y, np.arange(n), items_all=list(range(m)))
        if ds.design.m < m:
            continue
        cnt = ds.counts(); d = ds.design
        beta, H = bt.fit(d, cnt)
        order = np.argsort(-beta); t = order[0]
        for c in order[1:3]:
            for arm in ['RM', 'FL', 'INS']:
                g = search.greedy(d, cnt, t, c, arm)
                l = search.local_search(d, cnt, t, c, arm, g) if g else None
                ex = exact.exact_k(d, cnt, t, c, arm, kmax={('RM',3):12,('RM',4):9,('FL',3):9,('FL',4):6,('INS',3):12,('INS',4):9}[(arm,m)])
                rows.append(dict(m=m, n=n, inst=inst, rank=int(np.where(order == c)[0][0]) + 1, arm=arm, delta=float(beta[t] - beta[c]),
                                 greedy=g.k if g else None, ls=l.k if l else None, exact=ex))
    print(m, 'done', round(time.time() - t0), flush=True)
df = pd.DataFrame(rows)
df.to_csv('/hutian/repo/results/raw/c0_synthetic_exact.csv.gz', index=False)
ok = df.dropna(subset=['exact', 'greedy', 'ls']).copy()
ok['gap_greedy'] = ok.greedy / ok.exact; ok['gap_ls'] = ok.ls / ok.exact
print(len(df), 'rows;', len(ok), 'with exact')
print(ok.groupby(['m', 'arm'])[['gap_greedy', 'gap_ls']].agg(['median', 'mean', 'max']).round(3))
print('exact==greedy frac', (ok.greedy == ok.exact).mean(), 'exact==ls', (ok.ls == ok.exact).mean(), 'violations (ls<exact):', (ok.ls < ok.exact).sum())
