#!/usr/bin/env python3
"""Run all audits, saving aggregate and per-rank results (no raw rows)."""
import json
import math
import resource
import sys
import time
from itertools import combinations
import numpy as np
import pandas as pd
from bt import Audit, RIDGE, TOL
from datasets import arena, mt, nba, mt_design, mt_matched
from download import ROOT

SEED = 613291
DRAWS = 1000
BOOT = 1000
# 1 basis point = .01 percentage points. Use integer floors for exact budgets.
BP = [10, 25, 50, 100, 200, 500]
PRIMARY = ['arena', 'mt-human', 'mt-gpt4', 'nba-2014']


def wilson(s, n):
    z = 1.959963984540054
    p = s/n
    d = 1 + z*z/n
    h = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n))
    return [max(0, (p + z*z/(2*n) - h)/d), min(1, (p + z*z/(2*n) + h)/d)]


def pctile(values):
    return np.quantile(values, [.025, .975], method='inverted_cdf').tolist()


def random_curve(au, rng, ks):
    d = au.d
    i, j = np.array(list(combinations(au.rank, 2))).T
    m = au.theta[i] - au.theta[j]
    keep = m > TOL
    i, j = i[keep], j[keep]
    top = i == au.rank[0]
    cross = np.isin(i, au.rank[:3]) & ~np.isin(j, au.rank[:3])
    output = []
    for bp, k in zip(BP, ks):
        edits = rng.multivariate_hypergeometric(d.caps, k, size=DRAWS, method='marginals')
        shifts = (edits[:, d.X.shape[0]:] - edits[:, :d.X.shape[0]]) @ d.X
        linear = au.theta + shifts @ au.Hinv
        th = np.array([au.exact(edit)[0] for edit in edits])
        diffs = th[:, i] - th[:, j]
        ldiffs = linear[:, i] - linear[:, j]
        inv = diffs < -TOL
        tie = np.abs(diffs) <= TOL
        frac = inv.mean(axis=1)
        changed = int(inv[:, top].any(axis=1).sum())
        set_changed = int(inv[:, cross].any(axis=1).sum())
        output.append(dict(bp=bp, k=k, inv_mean=frac.mean(), inv_mcse=frac.std(ddof=1)/np.sqrt(DRAWS),
                           inv_pi=pctile(frac), winner_events=changed, winner_ci=wilson(changed, DRAWS),
                           top3_events=set_changed, top3_ci=wilson(set_changed, DRAWS),
                           tie_draws=int(tie.any(axis=1).sum()),
                           linear_inv_mean=float((ldiffs < -TOL).mean()),
                           linear_gap_rmse=float(np.sqrt(np.mean((diffs - ldiffs)**2))),
                           linear_inv_mae=float(np.mean(np.abs(frac - (ldiffs < -TOL).mean(axis=1)))),
                           min_winner_gap_q=pctile(diffs[:, top].min(axis=1))))
    return output, len(i)


def audit(name, d, rng, random=True, enumerate_one=False):
    au = Audit(d)
    n, rank = len(d.names), au.rank
    ks = [d.N*bp//10_000 for bp in BP]
    cap = ks[-1]
    # Same margins may be relevant to several summaries; fit each only once.
    pairs = []
    wanted = {(i, j) for i in rank[:3] for j in rank[3:]} | {(rank[0], j) for j in rank[1:]} | set(zip(rank[:-1], rank[1:]))
    pos = {i: k+1 for k, i in enumerate(rank)}
    one = None
    if enumerate_one:
        one_edits = np.flatnonzero(d.caps)
        E = np.zeros((len(one_edits), len(d.caps)), dtype=int)
        E[np.arange(len(E)), one_edits] = 1
        one = np.array([au.exact(ed)[0] for ed in E])
    for i, j in sorted(wanted, key=lambda pair: tuple(pos[v] for v in pair)):
        t = au.target(i, j)
        box = t.lower(cap)
        hi = t.upper([1] + ks)
        lu = t.lower(cap, use_box=False)
        dl, dh, dc = t.direct_bounds(cap)
        lo = max(box, dl)
        if dh is not None:
            hi = dh if hi is None else min(dh, hi)
        inc = t.upper([1] + ks, prefix=t.incident)
        if dh is not None:
            inc = dh if inc is None else min(dh, inc)
        single = float((one[:, i]-one[:, j]).min()) if one is not None else None
        if single is not None:
            assert not (single <= 0 and lo > 1), (name, i, j, single, lo)
        if hi is not None:
            assert lo <= hi, (name, i, j, lo, hi)
        if inc is not None:
            assert lo <= inc
        local = np.max(t.v[d.caps > 0])
        witness_nonincident = None
        if hi is not None:
            ed = t.prefix.edits(hi)
            witness_nonincident = int(ed[np.tile((d.i != i) & (d.j != i) & (d.i != j) & (d.j != j), 2)].sum())
        pairs.append(dict(snapshot=name, higher=d.names[i], lower=d.names[j], r1=pos[i], r2=pos[j],
                          gap=t.margin, a_norm=t.norm, max_adverse_linear=local,
                          lower_k=lo, norm_lower_k=lu, box_lower_k=box, direct_lower_k=dl, direct_capacity=dc,
                          upper_k=hi, incident_upper_k=inc, one_min_gap=single, nonincident_edits=witness_nonincident))
    adjacent = [p for p in pairs if p['r2'] == p['r1'] + 1 and p['gap'] > TOL]
    winner = [p for p in pairs if p['r1'] == 1]
    top3 = [p for p in pairs if p['r1'] <= 3 < p['r2']]

    def bracket(pairs):
        return [min(p['lower_k'] for p in pairs), min((p['upper_k'] for p in pairs if p['upper_k'] is not None), default=None)]

    curve = []
    for bp, k in zip(BP, ks):
        curve.append(dict(bp=bp, k=k, certified=sum(p['lower_k'] > k for p in adjacent),
                          certified_norm=sum(p['norm_lower_k'] > k for p in adjacent),
                          certified_box=sum(p['box_lower_k'] > k for p in adjacent),
                          witness=sum(p['upper_k'] is not None and p['upper_k'] <= k for p in adjacent),
                          incident=sum(p['incident_upper_k'] is not None and p['incident_upper_k'] <= k for p in adjacent)))
    degree = np.bincount(np.r_[d.i, d.j], weights=np.tile(d.wins + d.losses, 2), minlength=n)
    edge_set = set(zip(d.i[d.wins + d.losses > 0], d.j[d.wins + d.losses > 0]))
    rand, denom = random_curve(au, rng, ks) if random else ([], None)
    out = dict(name=name, N=d.N, observed=int(d.n.sum()), ties=int(d.ties.sum()), K=n, edges=len(edge_set),
               strata=len(d.X), one_types=int(np.count_nonzero(d.caps)), min_degree=int(degree.min()),
               deg_median=float(np.median(degree)), max_degree=int(degree.max()),
               rank=[d.names[i] for i in rank], scores=au.theta[rank].tolist(),
               home=float(au.theta[-1]) if len(au.theta)>n else None,
               adj=len(adjacent), inv_denom=denom, cap=cap, winner=bracket(winner), top3=bracket(top3),
               winner_box=min(p['box_lower_k'] for p in winner),
               winner_norm=min(p['norm_lower_k'] for p in winner), median_gap=float(np.median([p['gap'] for p in adjacent])),
               median_max_linear=float(np.median([p['max_adverse_linear'] for p in adjacent])),
               adj_one_exact_reversed=sum(p['one_min_gap'] < -TOL for p in adjacent) if one is not None else None,
               adj_one_certified=sum(p['lower_k']>1 for p in adjacent),
               adj_one_witness=sum(p['upper_k']==1 for p in adjacent),
               max_stratum_Hnorm=float(au.M), base_grad_bound=float(au.err/RIDGE),
               curve=curve, random=rand)
    return out, pairs


def bootstrap(d, ph, rng):
    # Resample common question blocks with replacement; each copied unit draws
    # one decisive human label from the available annotations for that unit.
    qs, qix = np.unique(d.q, return_inverse=True)
    g = d.y.to_numpy()
    n = len(qs)
    names = sorted(set(d.i) | set(d.j))
    target_names = [('gpt-4','claude-v1'), ('claude-v1','gpt-3.5-turbo')]
    ii, jj = np.array([[names.index(a), names.index(b)] for a,b in target_names]).T
    output = []
    for rep in range(BOOT):
        question_sample = rng.integers(n, size=n)
        idx = np.concatenate([np.flatnonzero(qix == q) for q in question_sample])
        dd = d.iloc[idx]
        oh = (rng.random(len(idx)) < ph[idx]).astype(float)
        ha, ga = Audit(mt_design(dd, oh, names=names)), Audit(mt_design(dd, g[idx], names=names))
        h, a = ha.theta, ga.theta
        for p, (n1,n2) in enumerate(target_names):
            i,j = ii[p],jj[p]

            def threshold(au):
                t = au.target(i,j)
                if t.margin < -TOL:
                    return 0
                lo,hi,_ = t.direct_bounds(len(idx))
                return lo if lo == hi else None

            ht, gt = threshold(ha), threshold(ga)
            output.append(dict(rep=rep, first=n1, second=n2, human=h[i]-h[j], gpt4=a[i]-a[j],
                               delta=(a[i]-a[j])-(h[i]-h[j]), human_flip=ht, gpt4_flip=gt, n=len(idx),
                               flip_delta=(gt-ht)/len(idx) if ht is not None and gt is not None else None))
    return pd.DataFrame(output)


def main():
    begin = time.monotonic()
    seeds = np.random.SeedSequence(SEED).spawn(20)
    rng = lambda i: np.random.default_rng(seeds[i])
    d, ph = mt_matched()
    h = (rng(12).random(len(d)) < ph).astype(float)
    sets = [('arena', arena()), ('mt-human', mt('human')), ('mt-gpt4', mt('gpt4')), ('nba-2014', nba()),
            ('matched-human', mt_design(d,h)), ('matched-gpt4', mt_design(d)),
            ('arena-ties', arena(True)), ('mt-human-ties', mt('human', True)), ('mt-gpt4-ties', mt('gpt4', True)),
            ('nba-2014-no-home', nba(home=False)), ('nba-2012', nba(2012)), ('nba-2013', nba(2013))]
    summaries, pairs = [], []
    times = {'loading_seconds': time.monotonic() - begin}
    for index, (name, design) in enumerate(sets):
        start = time.monotonic()
        result, rows = audit(name, design, rng(index), random=True, enumerate_one=name in PRIMARY)
        pairs.extend(rows)
        summaries.append(result)
        times[name] = time.monotonic() - start
        print(name, result['N'], result['winner'], result['top3'], f'{times[name]:.2f}s', flush=True)
    out = ROOT/'results'
    out.mkdir(exist_ok=True)
    start = time.monotonic()
    boot = bootstrap(d, ph, rng(13))
    boot.to_csv(out/'bootstrap.csv', index=False)
    times['bootstrap_seconds'] = time.monotonic() - start
    times['total_seconds'] = time.monotonic() - begin
    pd.DataFrame(pairs).to_csv(out/'pair_bounds.csv', index=False)
    matched = dict(units=len(d), questions=int(d.q.nunique()), human_labels=int(d['count'].sum()),
                   agreements=int((d.y.to_numpy() == h).sum()))
    (out/'summary.json').write_text(json.dumps(dict(seed=SEED, draws=DRAWS, boots=BOOT, matched=matched,
                                             snapshots=summaries), indent=2, allow_nan=False)+'\n')
    (out/'timing.json').write_text(json.dumps(times, indent=2)+'\n')
    if sys.platform.startswith('linux'):
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        (out/'memory.json').write_text(json.dumps({'peak_rss_kib':peak}, indent=2)+'\n')
    print(f'Total: {times["total_seconds"]:.2f}s')


if __name__ == '__main__':
    main()
