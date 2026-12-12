"""Independent scientific checks of the first final candidate's saved cases.

Usage: python check_candidate_cases.py /path/to/materialized/analysis/results
Uses archived multiplier critical value, but not the authors' reducer, LP
wrapper, model class, plotting code or aggregate CSVs for the estimates.
For a revised candidate, checks the constant-sample band against the CSV only
*after* computing it from the saved cases and the stated error budget.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.special import betaln
from scipy.stats import beta as beta_dist, t

ROOT = Path(sys.argv[1])
LEVELS = [80, 85, 88, 90, 92, 94, 96]
PI = np.array([.66, .30, .04])
Q = .7 * PI + .3 * np.eye(3)
FACES = ['c0', 'c1', 'c2']
VOLUME = ['v0', 'v1', 'v2']


def shard(i, cols):
    return pd.read_parquet(ROOT / 'shards' / f'w{i}' / 'replicates.parquet', columns=cols)


def cell(rows, n, method, beta, rho=30):
    a = rows[(rows.n_cal == n) & (rows.method == method) & (rows.beta == beta)
             & (rows.rho_design == rho)].sort_values('rep')
    np.testing.assert_array_equal(a.rep, np.arange(2048))
    return a.set_index('rep')


def risk(c):
    return (np.asarray(c) @ Q.T).min(axis=-1)


def bounded_policy_band(z, complete):
    n = len(z)
    critical = complete['primary_critical']
    mean = z.mean(axis=0)
    rad = critical * z.std(axis=0, ddof=1) / np.sqrt(n)
    lo, hi = mean-rad, mean+rad
    if 'constant_sample_alpha' in complete:
        # 4 primary cells, 42 grid policies and 2 nominal-only policies
        # (9 coordinates each), and 3 paired contrasts (5 each) per cell.
        total = 4*((6*7+2)*9+3*5)
        assert complete['primary_family_coordinates'] == total
        assert complete['regular_alpha']+complete['constant_sample_alpha'] <= .05 + 1e-15
        tail = 1 - (complete['constant_sample_alpha']/total)**(1/(n-1))
        same = z.min(axis=0) == z.max(axis=0)
        mean[same] = z[0,same]
        lo[same] = mean[same]*(1-tail)
        hi[same] = mean[same]+(1-mean[same])*tail
    return np.clip([mean,lo,hi],0,1)


def frontier(rows, n, m, r, complete):
    col = []
    rho = -1 if m == 'strict' else 30
    for b in LEVELS:
        a = cell(rows, n, m, b, rho)
        z = np.column_stack([a[FACES], a[VOLUME].mean(axis=1)])
        col.append(bounded_policy_band(z, complete))
    p, lo, hi = np.array(col).transpose(1, 0, 2)
    ans = []
    for c, v in [(p, p), (hi, lo), (lo, hi)]:
        s = linprog(v[:, -1], A_ub=-(Q @ c[:, :3].T), b_ub=[-r]*3,
                    A_eq=[np.ones(len(LEVELS))], b_eq=[1.0], method='highs')
        assert s.success, s.message
        assert risk(s.x @ c[:, :3]) >= r-1e-8
        ans.append(s.fun)
    return np.array(ans)


def gap(a, b):
    return 100*np.array([a[0]-b[0], a[1]-b[2], a[2]-b[1]])


record = json.loads((ROOT / 'tables' / 'complete.json').read_text())
if 'constant_sample_alpha' in record:
    published_bands = pd.read_csv(ROOT/'tables'/'policy.csv')
for world in (0, 1):
    rows = shard(world, ['rep', 'n_cal', 'method', 'beta', 'rho_design', 't2', 'k2', 'n2', 'a2'] + FACES + VOLUME)
    assert len(rows) == 319488
    for n in (225, 800):
        offset = frontier(rows, n, 'weighted_offset', .90, record)
        raw = frontier(rows, n, 'weighted_raw', .90, record)
        print('offset minus raw, world', world, 'count', n, 'required .90:', gap(offset, raw))
    if world == 0:
        z = cell(rows, 225, 'pooled_density', 90, -1)[FACES].to_numpy()
        print('pooled density, world 0, count 225: c reference/rare/worst', [z.mean(0) @ PI, z[:, 2].mean(), risk(z.mean(0))])
        a = cell(rows, 800, 'pooled_density', 90, -1)
        assert np.count_nonzero(a.c2) == 0
        fit = pd.read_parquet(ROOT / 'shards/w0/fits.parquet').set_index('rep').loc[38]
        a0, b0 = fit.alpha[-8:-6]
        gate = fit.gate[-4]
        cutoff = a.loc[38].t2
        y0 = 1e-40
        score = -np.log(3*gate) + betaln(a0, b0) - (a0-1)*np.log(y0) - (b0-1)*np.log1p(-y0)
        assert score < cutoff
        print('all-zero rare test observations coexist with an open accepted rare slice: rep 38', a0, b0, gate, score, cutoff)
        if 'constant_sample_alpha' in record:
            region = bounded_policy_band(a[FACES].to_numpy(), record)
            csv = published_bands.query('world=="weak_diffuse" and n_cal==800 and method=="pooled_density" and beta==90 and rho_eval==30')
            assert len(csv) == 1 and csv.iloc[0].c2_constant_sample
            cols = ['c2','c2_lo','c2_hi','robust','robust_lo','robust_hi']
            np.testing.assert_allclose(csv.iloc[0][cols].to_numpy(dtype=float), np.r_[region[:,2],risk(region)], atol=2e-14)
            assert region[2,2] > 0
            print('bounded rare-face interval and projected risk, world 0 count 800:', region[:,2],risk(region))
    else:
        print('quota minus offset, world 1, count 225, required .92:', gap(
            frontier(rows, 225, 'quota', .92, record), frontier(rows, 225, 'weighted_offset', .92, record)))
        q = cell(rows, 225, 'quota', 90)
        l = cell(rows, 225, 'rank_lattice', 90)
        assert np.all(q.n2 == l.n2)
        qf, lf = q.k2 == q.n2+1, l.k2 == l.n2+1
        assert not (qf & (q.a2 == 1)).any()
        removed = (qf & ~lf).sum()
        added = (~qf & lf).sum()
        alpha = .05 / (2*13)
        conf = lambda k: (beta_dist.ppf(alpha, k, len(q)-k+1) if k else 0,
                          beta_dist.ppf(1-alpha, k+1, len(q)-k) if k < len(q) else 1)
        d = (l[VOLUME] - q[VOLUME]).mean(axis=1)
        regular_alpha = record.get('regular_alpha', .05)
        radius = t.ppf(1-regular_alpha/(2*13), df=len(q)-1)*d.std()/np.sqrt(len(q))
        print('rare full rates and discordant add/remove', qf.mean(), lf.mean(), added, removed)
        print('rare full gap with family adjustment (pp)', 100*np.array([lf.mean()-qf.mean(), conf(added)[0]-conf(removed)[1], conf(added)[1]-conf(removed)[0]]))
        print('rank lattice minus quota price (pp)', 100*np.array([d.mean(), d.mean()-radius, d.mean()+radius]))
