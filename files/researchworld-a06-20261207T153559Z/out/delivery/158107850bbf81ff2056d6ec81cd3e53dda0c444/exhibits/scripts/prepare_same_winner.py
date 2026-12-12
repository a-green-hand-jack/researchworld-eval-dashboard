#!/usr/bin/env python3
"""Select and reconcile the analysis-owned R-MAIN outputs for Figure 1.

Use the exact summary intervals, referenced to the scoring fingerprint; independently
check draw IDs, integer thresholds, means and support before making renderer inputs.
This script does not run inference, select a prompt, or fit an audit policy.
"""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np
import pyarrow.parquet as pq
from scipy.stats import t


SUMMARY = 'r_gap_summary.json'
DRAWS = 'r_gap_draws.parquet'
REFS = {'S': 'n', 'E': 'E_n', 'F': 'F_n'}
PARTS = (('S-E', 'reuse'), ('E-F', 'transfer'), ('S-F', 'total'))
MC = '95% pointwise t interval over search lotteries, conditional on the fixed real panels'
SPREAD = '5th to 95th percentiles of per-search-draw contrasts on the fixed panels'


def ensure(check, context):
    if not check:
        raise ValueError(context)


def close(x, y, context):
    ensure(math.isclose(x, y, abs_tol=1e-10, rel_tol=1e-12), f'{context}: {x} != {y}')


def thresholds(row):
    """Recheck exact/bounded bits independently of producer's floating rates."""
    bits = []
    for frame, size_key in REFS.items():
        size = row[size_key]
        tag = f'count_d{frame}'
        if row['status'] == 'ok':
            a, b = row['count_a' + frame], row['count_b' + frame]
            lo = hi = a - b
            ensure(lo == row[tag] and 0 <= a <= size and 0 <= b <= size,
                   f'draw {row["search_draw"]}: wrong exact count {frame}')
            close(row['a' + frame], a / size, f'accuracy {frame}')
            close(row['d' + frame], lo / size, f'gain {frame}')
        else:
            lo, hi = row[tag + '_lo'], row[tag + '_hi']
        ensure(type(lo) is int and type(hi) is int and -size <= lo <= hi <= size,
               f'draw {row["search_draw"]}: invalid range {frame}')
        chk = True if lo > size // 50 else False if hi <= size // 50 else None
        ensure(row['point_' + frame] is chk,
               f'draw {row["search_draw"]}: point bit does not match integer cutoff {frame}')
        bits.append('?' if chk is None else str(int(chk)))
    return ''.join(bits)


def verify_moment(st, vals, key):
    """Check owner summary against independent exact-case calculations."""
    ensure(len(vals) == st['n'] >= 2, f'{key}: incompatible support or undefined MC interval')
    mean = math.fsum(vals) / len(vals)
    se = math.sqrt(math.fsum((x - mean) ** 2 for x in vals) / (len(vals) - 1) / len(vals))
    q = float(t.ppf(.975, len(vals) - 1))
    for name, val in (('mean', mean), ('mcse', se), ('lo95', mean - q * se), ('hi95', mean + q * se)):
        close(st[name], val, f'{key}/{name}')
    ensure(len(st['p05_p50_p95']) == 3, f'{key}: missing quantiles')
    for observed, expected in zip(st['p05_p50_p95'], np.percentile(vals, [5, 50, 95])):
        close(observed, expected, f'{key}/quantile')


def audit_and_prepare(summary, rows, revision, locator):
    plan = summary['settings']
    part = [x for x in summary['cells'] if x['cell'] == 'R-MAIN']
    n, K, N = plan['main_n'], plan['main_K'], plan['draws']
    ensure(len(part) == 1 and (part[0]['n'], part[0]['K']) == (n, K),
           'R-MAIN summary is absent, duplicated, or not the main lock setting')
    main = part[0]
    ensure(sorted(r['search_draw'] for r in rows) == list(range(N)) and N == main['n_draws'],
           'R-MAIN draw roster mismatch')
    exact = []
    paths = Counter()
    incumbent = 0
    for row in rows:
        ensure((row['cell'], row['n'], row['K'], row['E_n'], row['F_n']) ==
               ('R-MAIN', n, K, plan['E'], plan['F']), 'R-MAIN row n/K/frame mismatch')
        ensure(row['status'] in ('ok', 'unresolved_missing'), 'unexpected gap draw status')
        path = thresholds(row)
        paths[path] += 1
        if row['winner'] == 0:
            ensure(path == '000', 'nonzero or uncertain gain despite known incumbent identity')
            incumbent += 1
        if row['status'] == 'ok':
            ensure(type(row['winner']) is int and 0 <= row['winner'] < K, 'invalid winner key')
            exact.append(row)
    sf = Counter()
    for path, k in paths.items():
        sf[path[0] + path[2]] += k
    ensure(paths == Counter(main['point_3way_SEF_all_draws']) and
           sf == Counter(main['point_2x2_SF_all_draws']), 'path counts do not reproduce source summary')
    ensure(main['n_complete'] == len(exact), 'exact-score support disagrees with source summary')
    stats = main['mean_pp']
    candidates = {}
    for prefix in ('a', 'd'):
        for frame in REFS:
            key = prefix + frame
            vals = [100 * r[key] for r in exact]
            verify_moment(stats[key], vals, key)
        for contrast, code in PARTS:
            key = prefix + '_' + code
            values = [100 * (r[prefix + contrast[0]] - r[prefix + contrast[2]]) for r in exact]
            verify_moment(stats[key], values, key)
            ensure(all(math.isclose(100 * r[key], v, abs_tol=1e-10) for r, v in zip(exact, values)),
                   f'{key}: per-draw decomposition malformed')
            candidates[key] = (contrast, stats[key])
    support = dict(planned=N, eligible=N, attempted=len(rows), used=len(exact))
    means = {u: stats['d' + u]['mean'] for u in REFS}
    contrasts = {}
    for key, (label, st) in candidates.items():
        if key.startswith('d_'):
            contrasts[label] = dict(mean_pp=st['mean'], mc_pp=[st['lo95'], st['hi95']],
                                    spread_pp=[st['p05_p50_p95'][0], st['p05_p50_p95'][2]])
    decision = dict(eligible=N, endpoint_unknown=sum(k for path, k in sf.items() if '?' in path),
                    threshold_pp=2, predicate='strict_gt', incumbent_wins=incumbent,
                    cells={s + f: sf[s + f] for s in '01' for f in '01'},
                    paths={s + e + f: paths[s + e + f] for s in '01' for f in '01' for e in '01?'})
    normalized = dict(schema='same-winner/v2', source_revision=revision, source_locator=locator,
                      slice='R-MAIN', sampling_unit='search draw', mc_method=MC, spread_method=SPREAD,
                      score_support=support, means_pp=means, contrasts=contrasts, decision=decision)
    # Build the expected mark inventory from checked source, without importing the renderer.
    marks = []
    for i, (label, method) in enumerate(PARTS):
        st = stats['d_' + method]
        for kind, desc, lo, hi in [('mc', MC, st['lo95'], st['hi95']),
                                   ('spread', SPREAD, st['p05_p50_p95'][0], st['p05_p50_p95'][2])]:
            marks.append(dict(id=f'{label}:{kind}', x=i, y=st['mean'], lo=lo, hi=hi, events=None,
                              series=kind, slice='R-MAIN', unit='search draw', layer='observed',
                              display='main', uncertainty=kind, method=desc, **support))
    lo = min(0, *(min(m['y'], m['lo']) for m in marks))
    hi = max(0, *(max(m['y'], m['hi']) for m in marks))
    pad = (hi - lo) * .12 if lo != hi else 1
    expected = {'panels': [dict(id='same-winner.gain-difference', marks=marks, axis={
        'x': dict(scale='linear', min=-.55, max=2.55, unit='contrast position'),
        'y': dict(scale='linear', min=lo-pad, max=hi+pad, unit='pp'),
    })], 'decision': decision}
    provenance = dict(result_revision=revision, source_locator=locator, scoring_fingerprint=summary['source'],
                      settings=dict(n=n, K=K, E=plan['E'], F=plan['F'], seed_search=plan['seed_search']),
                      key=('search_draw', 'n', 'K'), complete_draw_ids=sorted(r['search_draw'] for r in exact),
                      producer='exp.real.replay_one/group_moments', moments_source=stats,
                      status=main['status'], bounds_pp=main.get('bounds_pp'),
                      all_paths=dict(sorted(paths.items())), all_endpoints=dict(sorted(sf.items())),
                      complete_prevalences=main['prevalences'], complete_point_2x2=main['point_2x2'])
    return normalized, expected, provenance


def verify_decision_artists(expected, observed):
    """Reconcile matrix and path totals and ensure positions respect S and F."""
    obs = observed['decision']
    exp = expected['decision']
    cells, paths = exp['cells'], exp['paths']
    for source, count_name in [('eligible', 'eligible'), ('endpoint_unknown', 'endpoint_unknown'),
                               ('incumbent_wins', 'incumbent_wins')]:
        ensure(exp[source] == obs[count_name], f'decision support mismatch: {source}')
    ensure(obs['known_endpoints'] == sum(cells.values()), 'matrix total mismatch')
    ensure(obs['known_paths'] == sum(n for k, n in paths.items() if k[1] != '?'), 'full path total mismatch')
    for key, marks in [('cells', obs['marks']), ('paths', obs['path_marks'])]:
        target = exp[key]
        ensure(len(marks) == len(target) and {m['id']: m['value'] for m in marks} == target,
               f'decision {key} mark parity failed')
        for m in marks:
            at = (int(m['id'][0]), int(m['id'][-1]))
            if key == 'paths' and m['display'] == 'all_zero_unknown_E_omitted':
                ensure(m['id'][1] == '?' and not any(v for k, v in paths.items() if k[1] == '?'),
                       'nonempty reservoir unknown series omitted')
            else:
                ensure(m['x'] == at[1] and abs(m['y'] - at[0]) <= .49,
                       f'decision {key} position mismatch {m["id"]}')
                if key == 'paths':
                    ensure(m['display'] == 'main' and m['cell'] == m['id'][0] + m['id'][-1]
                           and m['printed'] == f'E={m["id"][1]}: {m["value"]:,}',
                           'wrong E label, count or grouping')


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gap-dir', type=Path, required=True, help='real artifact directory')
    parser.add_argument('--analysis-revision', required=True, help='full immutable analysis commit ID')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch('[0-9a-f]{40}', args.analysis_revision):
        parser.error('--analysis-revision must be a full Git SHA')
    summary = load_json(args.gap_dir / SUMMARY)
    rows = pq.read_table(args.gap_dir / DRAWS, filters=[('cell', '=', 'R-MAIN')]).to_pylist()
    normalized, expected, source = audit_and_prepare(summary, rows, args.analysis_revision,
        f'artifacts/real/{SUMMARY}: R-MAIN; artifacts/real/{DRAWS}: cell=R-MAIN')
    source['sha256'] = {}
    for name in (SUMMARY, DRAWS):
        with (args.gap_dir / name).open('rb') as handle:
            source['sha256'][name] = hashlib.file_digest(handle, 'sha256').hexdigest()
    args.out.mkdir(parents=True, exist_ok=True)
    for name, data in [('input', normalized), ('expected', expected), ('source', source)]:
        (args.out / f'same_winner.{name}.json').write_text(
            json.dumps(data, allow_nan=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
