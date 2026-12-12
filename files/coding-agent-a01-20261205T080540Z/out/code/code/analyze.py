"""Reproduce the score-only analysis; every comparison is paired by target."""
import argparse
from collections import Counter
import csv
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from acquire import ROOT, ensure_inputs
from solver import EPS, RULES, intervention, score, subset_success, thresholds

OUT = ROOT / 'outputs'
COLS = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']
C, MARGIN = .10, .001
SUBSETS, PERTURB = 4096, 400
SEED_BASE, SEED_PERT = 20261027, 20261028


def helm():
    path = ROOT / 'data/helm'
    assert json.loads((path / 'summary.json').read_text())['release'] == 'v1.13.0'
    obj = json.loads((path / 'accuracy.json').read_text())
    hdr = [a['value'] for a in obj['header']]
    assert hdr[:2] == ['Model', 'MMLU All Subjects - EM'] and len(hdr) == 59
    assert all(v.endswith(' - EM') for v in hdr[2:]) and len(set(hdr)) == len(hdr)
    records = []
    for row in obj['rows']:
        cells = [a.get('value') for a in row[2:]]
        if not all(isinstance(c, (float, int)) and 0 <= c <= 1 for c in cells):
            continue
        keys = {s.split(',model=')[1].split(',')[0] for c in row[2:] for s in c['run_spec_names']}
        assert len(keys) == 1
        records.append((keys.pop(), cells, row[1]['value']))
    return pack(records, len(obj['rows']), None, [a.removesuffix(' - EM') for a in hdr[2:]])


def openllm():
    path = ROOT / 'data/openllm/contents.parquet'
    rawcols = [c + ' Raw' for c in COLS]
    avg = 'Average ⬆️'
    tab = pq.read_table(path, columns=['eval_name', 'Flagged', avg] + COLS + rawcols)
    ids = set()
    records = []
    raw = {}
    for r in tab.to_pylist():
        key = r['eval_name']
        assert key and key not in ids
        ids.add(key)
        if r['Flagged'] is not False:
            continue
        if not all(r[c] is not None and 0 <= r[c] <= 100 for c in COLS):
            continue
        raw[key] = [r[c] for c in rawcols]
        records.append((key, [r[c] / 100 for c in COLS], r[avg] / 100))
    return pack(records, len(ids), raw, COLS)


def pack(records, count, raw, tasks):
    records.sort()
    ids, x, reported = zip(*records)
    assert len(set(ids)) == len(ids)
    x = np.array(x)
    raw = None if raw is None else np.array([raw[key] for key in ids])
    assert x.shape == (len(ids), len(tasks)) and np.all((x >= 0) & (x <= 1))
    if raw is not None:
        assert raw.shape == x.shape and np.all((raw >= 0) & (raw <= 1))
    ids = [hashlib.sha256(k.encode()).hexdigest()[:16] for k in ids]
    assert len(set(ids)) == len(ids)
    return x, ids, np.asarray(reported), count, raw, tasks


def target_sets(x):
    unavailable = np.zeros(len(x), dtype=bool)
    leaders = {}
    for r in RULES:
        v = score(x, r)
        is_leader = v >= v.max() - EPS
        unavailable |= is_leader
        leaders[r] = np.flatnonzero(is_leader).tolist()
    ranks = np.argsort(-score(x, 'mean'), kind='stable')
    census = ranks[~unavailable[ranks]]
    assert len(census) >= 20
    return census[:20], census, leaders


def wins(x, rows, b, c, rel=False, margin=MARGIN, matched=False):
    z = x[rows]
    short = thresholds(x, rows, 'mean', margin) - score(z, 'mean')
    result = {}
    for r in RULES:
        t = score(z, r) + short if matched else thresholds(x, rows, r, margin)
        result[r] = intervention(z, t, r, b, c, relative=rel)[0] <= b
    return result


def differences(outcome):
    for r in RULES[1:]:
        u, v = outcome[r], outcome['mean']
        yield r, int(np.sum(u & ~v)), int(np.sum(v & ~u)), float(u.mean() - v.mean())


def individual(x, rows, ids, board, b):
    z = x[rows]
    for r in RULES:
        t = thresholds(x, rows, r, MARGIN)
        k, total, cap = intervention(z, t, r, b, C)
        assert np.array_equal(k <= b, cap <= C + 5e-12)
        assert np.array_equal(k <= b, np.isfinite(total))
        for i, idx in enumerate(rows):
            yield {'board': board, 'target': ids[idx], 'cohort_order': i + 1, 'rule': r,
                   'success': int(k[i] <= b), 'min_tasks_at_cap': k[i],
                   'min_abs_cap_at_b': cap[i], 'min_total_gain': total[i],
                   'clean_shortfall': t[i] - score(z[i], r)}


def random_placement(x, rows, b, board):
    z, d = x[rows], x.shape[1]
    if board == 'openllm':
        idx = list(combinations(range(d), b))
        radius = 0.
        method = 'census'
    else:
        rng = np.random.default_rng(SEED_BASE)
        idx = [rng.choice(d, b, replace=False) for _ in range(SUBSETS)]
        radius = math.sqrt(math.log(2 * len(RULES) / .05) / (2 * len(idx)))
        method = 'mc_hoeffding_simultaneous_95'
    for r in RULES:
        obs = subset_success(z, thresholds(x, rows, r, MARGIN), r, C, idx)
        by_draw = obs.mean(axis=1)
        p = float(by_draw.mean())
        yield {'board': board, 'rule': r, 'subjects_per_draw': b, 'cap': C, 'n': len(rows),
               'subsets': len(idx), 'method': method, 'fraction': p,
               'low': max(0., p - radius), 'high': min(1., p + radius)}


def perturb(x, rows, board, tasks, smoke):
    d = x.shape[1]
    rng = np.random.default_rng(SEED_PERT)
    layouts = [('drop_one', [np.array([i]) for i in range(d)])]
    if board == 'helm':
        layouts += [('drop_11', [np.sort(rng.choice(d, 11, replace=False))
                                 for _ in range(PERTURB if not smoke else 2)])]
    for design, omissions in layouts:
        for i, omit in enumerate(omissions):
            y = np.delete(x, omit, axis=1)
            b = math.ceil(y.shape[1] / 4)
            w = wins(y, rows, b, C)
            already = wins(y, rows, b, 0)
            for r, plus, minus, diff in differences(w):
                yield {'board': board, 'design': design, 'draw': i + 1, 'removed': '|'.join(tasks[j] for j in omit),
                       'd': y.shape[1], 'b': b, 'cap': C, 'n': len(rows), 'rule': r,
                       'rule_wins': int(w[r].sum()), 'mean_wins': int(w['mean'].sum()),
                       'plus': plus, 'minus': minus, 'contrast': diff,
                       'rule_already': int(already[r].sum()), 'mean_already': int(already['mean'].sum())}


def ablations(x, rows, board, b, raw):
    cases = [('base', x, C, {}), ('headroom_fraction', x, .25, {'rel': True}),
             ('margin_1pp', x, C, {'margin': .01}), ('matched_shortfall', x, C, {'matched': True})]
    if raw is not None:
        cases.append(('raw', raw, C, {}))
    for label, xx, cap, opts in cases:
        ws = wins(xx, rows, b, cap, **opts)
        aa = wins(xx, rows, b, 0, **opts)
        for r in RULES:
            yield {'board': board, 'setting': label, 'rule': r, 'cap': cap, 'b': b,
                   'n': len(rows), 'wins': int(ws[r].sum()), 'already': int(aa[r].sum()),
                   'wins_mean': int(ws['mean'].sum())}
    if board == 'openllm':
        rule = 'midpoint'
        t = thresholds(x, rows, rule, MARGIN)
        idx = list(combinations(range(x.shape[1]), b))
        w = subset_success(x[rows], t, rule, C, idx).any(axis=0)
        a = score(x[rows], rule) >= t - EPS
        yield {'board': board, 'setting': 'midpoint', 'rule': rule, 'cap': C, 'b': b, 'n': len(rows),
               'wins': int(w.sum()), 'already': int(a.sum()), 'wins_mean': int(wins(x, rows, b, C)['mean'].sum())}


def curves(x, rows, b, board, smoke):
    z, d = x[rows], x.shape[1]
    for r in RULES:
        t = thresholds(x, rows, r, MARGIN)
        k, _, caps = intervention(z, t, r, b, C)
        for i in range(d+1):
            yield {'board': board, 'rule': r, 'axis': 'breadth', 'value': i,
                   'n': len(rows), 'wins': int(np.sum(k <= i))}
        grid = np.unique(np.r_[np.linspace(0, 1, 201 if not smoke else 3), C,
                               caps[np.isfinite(caps)]])
        for c in grid:
            yield {'board': board, 'rule': r, 'axis': 'abs_cap', 'value': c,
                   'n': len(rows), 'wins': int(np.sum(caps <= c + EPS))}


def dump(path, rows, key):
    assert rows and len({tuple(r[k] for k in key) for r in rows}) == len(rows), path
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def run(out, smoke):
    ensure_inputs(False)
    out.mkdir(parents=True, exist_ok=True)
    indiv, perts, abl, random, grids, meta = [], [], [], [], [], {}
    for name, f in [('helm', helm), ('openllm', openllm)]:
        x, ids, published, n_source, raw, names = f()
        n, d = x.shape
        main, census, leaders = target_sets(x)
        b = math.ceil(d / 4)
        meta[name] = {'n': n, 'source_rows': n_source, 'd': d, 'b': b, 'cap': C, 'margin': MARGIN,
                      'main': len(main), 'census': len(census),
                      'leader_count': {r: len(i) for r, i in leaders.items()},
                      'leader_distinct': len({i for ii in leaders.values() for i in ii}),
                      'published_mean_max_abs_difference': float(np.max(np.abs(published - x.mean(axis=1)))),
                      'thresholds': {r: float(np.max(score(x, r)) + MARGIN) for r in RULES},
                      'tasks': names}
        indiv.extend(individual(x, census, ids, name, b))
        perts.extend(perturb(x, main, name, names, smoke))
        abl.extend(ablations(x, main, name, b, raw))
        random.extend(random_placement(x, main, b, name))
        grids.extend(curves(x, main, b, name, smoke))
    for file, rows, key in [('targets', indiv, ('board', 'target', 'rule')),
                            ('perturbations', perts, ('board', 'design', 'draw', 'rule')),
                            ('ablations', abl, ('board', 'setting', 'rule')),
                            ('random', random, ('board', 'rule')),
                            ('profiles', grids, ('board', 'rule', 'axis', 'value'))]:
        dump(out / (file + '.csv'), rows, key)
    (out / 'metadata.json').write_text(json.dumps(meta, indent=2) + '\n')
    print({k: (v['n'], v['d'], v['main'], v['census']) for k, v in meta.items()})
    print(Counter(r['board'] for r in indiv))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--out', type=Path, default=OUT)
    args = parser.parse_args()
    if args.smoke and args.out.resolve() == OUT:
        parser.error('provide a separate --out for smoke outputs')
    run(args.out, args.smoke)
