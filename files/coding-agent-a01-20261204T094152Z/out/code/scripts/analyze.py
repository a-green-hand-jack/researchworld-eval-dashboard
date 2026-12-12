"""Reproduce the experiments; output machine-readable summaries (no model-level attacks)."""
import csv
import itertools
import json
from pathlib import Path
import numpy as np

from boards import load_helm, load_open
from frontier import (EPS, RULES, critical_cap, frontier, headroom, midpoint_margins,
                      rank_index, rival, score, uniform_cost, weighted_cost)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results'
MARGIN = .1
SEED = 20261204
N_DELETE = 500
N_BLIND = 2000
ABS_CAPS = (1, 2, 5, 10, 20, 30, 50, 100)
DIAG = 10


def write_csv(filename, rows):
    with (OUT / filename).open('w') as handle:
        w = csv.DictWriter(handle, rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def decile(scores, eligible):
    order = np.argsort(-scores, kind='stable')  # sorted IDs are deterministic tie-breaks
    return order[eligible[order]][:int(np.ceil(len(scores) / 10))]


def board_context(x, rules=RULES):
    s = {r: score(x, r) for r in rules}
    opponents = {r: rival(s[r]) for r in rules}
    common = np.flatnonzero(np.logical_and.reduce([s[r] < opponents[r] - EPS for r in rules]))
    eligible = np.zeros(len(x), dtype=bool)
    eligible[common] = True
    return s, opponents, common, decile(s['mean'], eligible)


def med(a):
    return float(np.median(a)) if len(a) else None


def band(a, ends=(.25, .75)):
    return [float(v) for v in np.quantile(a, ends)] if len(a) else [None, None]


def stats(f, m):
    ok = f.feasible(m)
    return dict(n=len(ok), feasible=int(ok.sum()), half=int(f.feasible((m+1)//2).sum()),
                k_med=med(f.k[ok]), k_iqr=band(f.k[ok]),
                c_med=med(f.points[ok] / m), c_iqr=band(f.points[ok] / m))


def pairs(x, opp, ix, m, margin=MARGIN):
    v = x[ix]
    f = {r: frontier(v, r, opp[r][ix]+margin, headroom(v)) for r in RULES}
    mean, broad = f['mean'], {}
    half = (m+1)//2
    for r in RULES[1:]:
        alt = f[r]
        q_more = alt.k > mean.k
        q_cheaper = alt.points < mean.points - EPS
        q_costlier = alt.points > mean.points + EPS
        a = {s: frontier(v, s, opp[s][ix]+margin, headroom(v, DIAG)).feasible(half)
             for s in ('mean', r)}
        joint = q_more & q_cheaper
        critical_price = ((mean.points[joint] - alt.points[joint]) /
                          (alt.k[joint] - mean.k[joint]))
        broad[r] = dict(n=len(v), more_scope=int(q_more.sum()), cheaper=int(q_cheaper.sum()),
                        costlier=int(q_costlier.sum()), tradeoff=int(joint.sum()),
                        break_even_med=med(critical_price), break_even_iqr=band(critical_price),
                        less_scope=int((alt.k < mean.k).sum()),
                        diagnostic_gains=int((a[r] & ~a['mean']).sum()),
                        diagnostic_losses=int((~a[r] & a['mean']).sum()),
                        diagnostic_diff=float(a[r].mean()-a['mean'].mean()))
    return broad, f


def blind(v, r, t, m, masks):
    """Reachability using only a uniformly drawn k-subset and the same cap."""
    h = headroom(v, DIAG)
    if r == 'mean':
        required = np.maximum(0., (t - v.mean(1))*m)
        fractions = (masks @ h.T + EPS >= required[None, :]).mean(1)
    else:
        q = m - rank_index(r, m)
        d = t[:, None] - v
        need = q - (d <= EPS).sum(1)
        activatable = (d > EPS) & (d <= h + EPS)
        fractions = (masks @ activatable.T >= need[None, :]).mean(1)
    return float(fractions.mean()), float(fractions.std(ddof=1)/np.sqrt(len(fractions)))


def deletion(x, ix):
    m = x.shape[1]
    drop = max(1, m//5)
    rng = np.random.default_rng(SEED)
    if m == 6:
        removed = [(i,) for i in range(m)]
    else:
        removed = [rng.choice(m, size=drop, replace=False) for _ in range(N_DELETE)]
    records = []
    for it, gone in enumerate(removed):
        cols = np.setdiff1d(np.arange(m), gone)
        z = x[:, cols]
        opp = {r: rival(score(z, r)) for r in RULES}
        ps, _ = pairs(z, opp, ix, len(cols))
        records.append(dict(draw=it, removed=' '.join(map(str, sorted(gone))),
                            **{r+'_tradeoff': ps[r]['tradeoff']/len(ix) for r in RULES[1:]},
                            **{r+'_diag_diff': ps[r]['diagnostic_diff'] for r in RULES[1:]}))
    q = (0., 1.) if m == 6 else (.05, .95)
    bounds = {r: {c: band([z[r+'_'+c] for z in records], q) for c in ('tradeoff', 'diag_diff')}
              for r in RULES[1:]}
    return records, dict(retained=m-drop, draws=len(records), bands=bounds)


def calibration(v, s, opp, ix, m):
    cases = []
    for r in RULES:
        for d in (1., 3., 5.):
            t = s[r][ix] + d
            f = frontier(v, r, t, headroom(v))
            cases.append(dict(scenario=f'equal gap +{d:g}', rule=r, **stats(f, m)))
        for fraction in (.1, .25, .5):
            t = opp[r][ix] + MARGIN
            f = frontier(v, r, t, headroom(v, fraction, relative=True))
            cases.append(dict(scenario=f'headroom cap {fraction:g}', rule=r, **stats(f, m)))
        for e in (0., 1.):
            f = frontier(v, r, opp[r][ix]+e, headroom(v))
            cases.append(dict(scenario=f'win margin {e:g}', rule=r, **stats(f, m)))
    return cases


def analyze(board, grid, scatter, deleted):
    x = board.x
    n, m = x.shape
    s, opp, common, ix = board_context(x)
    v = x[ix]
    info = dict(n=n, m=m, near=len(ix), common=len(common), task_names=list(board.tasks),
                leader={r: float(max(s[r])) for r in RULES}, audit=board.audit)
    comparisons, fs = pairs(x, opp, ix, m)
    result = dict(info=info, near={}, all={}, matched={}, pairs=comparisons,
                  calibration=calibration(v, s, opp, ix, m))
    half = (m+1)//2
    if m == 6:
        selections = list(itertools.combinations(range(m), half))
    else:
        rng = np.random.default_rng(SEED+1)
        selections = [rng.choice(m, half, replace=False) for _ in range(N_BLIND)]
    masks = np.zeros((len(selections), m))
    masks[np.arange(len(selections))[:, None], selections] = 1.
    for r in RULES:
        t = opp[r][ix]+MARGIN
        f = fs[r]
        assert f.feasible(m).all()
        full = headroom(v)
        uc = uniform_cost(v, r, t, full)
        assert (uc+EPS >= f.points).all()
        weighted = weighted_cost(v, r, t, full, 100/np.maximum(full, 1e-6))
        reach10 = frontier(v, r, t, headroom(v, DIAG))
        sp = stats(f, m)
        q, se = blind(v, r, t, m, masks)
        result['near'][r] = dict(**sp, gap=med(t-s[r][ix]),
                                 ceiling_one=int(f.feasible(1).sum()),
                                 cap_all=med(critical_cap(v, r, t, m)),
                                 cap_half=(med(critical_cap(v, r, t, half))
                                           if np.isfinite(critical_cap(v, r, t, half)).sum() > len(ix)/2 else None),
                                 cheaper_uniform=med(1.-f.points/uc),
                                 price_med=med(weighted / m),
                                 diag_any=int(reach10.feasible(m).sum()),
                                 diag_half=int(reach10.feasible(half).sum()),
                                 blind=q, blind_se=se if m != 6 else 0.)
        a, target = x[common], opp[r][common]+MARGIN
        result['all'][r] = dict(full=stats(frontier(a, r, target, headroom(a)), m),
                                diag=stats(frontier(a, r, target, headroom(a, DIAG)), m))
        ids = decile(s[r], s[r] < opp[r]-EPS)
        a, target = x[ids], opp[r][ids]+MARGIN
        result['matched'][r] = dict(**stats(frontier(a, r, target, headroom(a)), m),
                                     overlap=int(np.intersect1d(ids, ix).size))
        for cap in range(0, 101):
            scenario = frontier(v, r, t, headroom(v, cap))
            for k in range(m+1):
                grid.append(dict(board=board.name, rule=r, cap=cap, k=k,
                                 fraction=float(scenario.feasible(k).mean())))
        result['near'][r]['caps'] = {str(c): stats(frontier(v, r, t, headroom(v, c)), m)
                                     for c in ABS_CAPS}
    for r in RULES[1:]:
        delta_k = (fs[r].k-fs['mean'].k)/m
        delta_c = (fs['mean'].points-fs[r].points)/m
        for dk, dc in zip(delta_k, delta_c):
            scatter.append(dict(board=board.name, rule=r, scope_change=float(dk), points_saved=float(dc)))
    draws, bounds = deletion(x, ix)
    deleted.extend(dict(board=board.name, **z) for z in draws)
    result['deletion'] = bounds
    return result


def open_variants(x, raw, unfiltered):
    rs = RULES + ('midpoint',)
    _, _, _, original_ix = board_context(x)
    m = x.shape[1]
    out = {}
    for label, a in (('display', x), ('raw', raw), ('all rows', unfiltered)):
        s, opp, _, _ = board_context(a, rs)
        if label == 'all rows':
            _, _, _, ix = board_context(a)
        else:
            assert len(a) == len(x)
            ix = original_ix
        v = a[ix]
        for r in rs:
            t = opp[r][ix]+MARGIN
            solve = (lambda h: midpoint_margins(v, t, h)) if r == 'midpoint' else (
                lambda h: frontier(v, r, t, h))
            f = solve(headroom(v))
            z = solve(headroom(v, DIAG))
            out.setdefault(label, {})[r] = dict(**stats(f, m), diag_any=int(z.feasible(m).sum()),
                                                   diag_half=int(z.feasible((m+1)//2).sum()),
                                                   leader=float(max(s[r])))
    return out


def main():
    OUT.mkdir(exist_ok=True)
    grid, scatter, deleted = [], [], []
    helm, op, raw, unfiltered = load_helm(), load_open(), load_open(raw=True), load_open(exclude_flagged=False)
    assert raw.ids == op.ids
    data = dict(settings=dict(margin=MARGIN, seed=SEED, blind_seed=SEED+1, diagnostic_cap=DIAG,
                              helm_delete_draws=N_DELETE, helm_blind_draws=N_BLIND),
                boards={b.name: analyze(b, grid, scatter, deleted) for b in (helm, op)},
                open_variants=open_variants(op.x, raw.x, unfiltered.x))
    (OUT / 'summary.json').write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')
    write_csv('reachability.csv', grid)
    write_csv('paired_changes.csv', scatter)
    write_csv('task_deletion.csv', deleted)


if __name__ == '__main__':
    main()
