"""Compute the finite census and export auditable breadth/dose and paired ledgers."""
import argparse
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import platform
import re
import resource
import tempfile
from time import perf_counter, process_time

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from source import SCALE, SOURCES, checked, integer_matrix, load, matrix_audit
from solvers import RULES, baselines, max_cardinal, mean, median, rivals_and_ranks

PLAN_PATH = Path(__file__).with_name('plan.json')
PLAN = json.loads(PLAN_PATH.read_text())
CAPS = tuple(PLAN['primary_caps_pp'])
REG_CAPS = tuple(PLAN['registered_caps_pp'])
PAIR_DEFS = {'median_mean': (1, 0), 'borda_mean': (2, 0), 'borda_median': (2, 1)}
CATEGORIES = ('gain_preserves', 'gap_suffices', 'both_crossed_win', 'both_crossed_lose')

CASE_SCHEMA = pa.schema([('target', pa.string()), ('dose', pa.int16()), ('rule', pa.string()),
                         ('k', pa.int16()), ('support_mask', pa.int64()), ('margin', pa.int64()),
                         ('proof', pa.string()), ('search_nodes', pa.int32())])
GAP_SCHEMA = pa.schema([('target', pa.string()), ('dose', pa.int16()), ('breadth', pa.int16()),
                        ('actual', pa.string()), ('pattern', pa.string()),
                        ('mean_gap', pa.int64()), ('median_gap', pa.int64()),
                        ('mean_gain', pa.int64()), ('median_gain', pa.int64()),
                        ('mean_wins_median_gap', pa.bool_()), ('median_wins_mean_gap', pa.bool_()),
                        ('odd_median_deficit', pa.int16()), ('odd_median_can_cross', pa.int16())])


def slug(x):
    return re.sub(r'[^a-z0-9]+', '_', x.lower()).strip('_')


def domains(cache, tasks):
    # This is source data embedded in Python dictionaries; do not execute upstream code.
    tree = ast.parse(checked(cache, 'mmlu_categories.py').read_text())
    m = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)}
    cats = {'STEM': 'stem', 'humanities': 'humanities', 'social sciences': 'social_sciences',
            'other (business, health, misc.)': 'other'}
    keys = [slug(t) for t in tasks]
    assert set(keys) == set(m['subcategories'])
    by_sub = {v: cats[k] for k, subs in m['categories'].items() for v in subs}
    return [by_sub[m['subcategories'][k][0]] for k in keys]


def registered(d):
    return tuple(sorted({1, (d + 9)//10, (d + 3)//4, (d + 1)//2}))


def describe(board, cache, scenario):
    keep = [i for i, flag in enumerate(board.flags) if not flag or scenario == 'include_flagged']
    cols = list(range(len(board.tasks)))
    scale = SCALE if scenario != 'precision9' else PLAN['sensitivity']['precision_scale']
    dose = CAPS
    unit = 'percentage_points'
    if scenario == 'dedup_fullname':
        seen = set()
        chosen = []
        for i in keep:
            m = board.names[i]
            if m is None or m not in seen:
                chosen.append(i)
            if m is not None:
                seen.add(m)
        keep = chosen
    if scenario.startswith('drop_'):
        groups = domains(cache, board.tasks) if board.name == 'helm113' else [slug(c) for c in board.tasks]
        cols = [j for j, g in enumerate(groups) if g != scenario.removeprefix('drop_')]
        assert 0 < len(cols) < len(board.tasks)
    raw = tuple(tuple(board.raw[i][j] for j in cols) for i in keep)
    x = integer_matrix(raw, scale)
    a = matrix_audit(board, keep, cols, scale, x)
    denominator = scale
    if scenario == 'headroom':
        dose = tuple(PLAN['sensitivity']['headroom_fraction_twentieths'])
        unit = 'fraction_of_remaining_headroom_in_twentieths'
        denominator = 20 * scale
        x *= 20
    return keep, cols, x, dose, denominator, unit, a


def envelope(x, dose, denominator, scenario):
    if scenario == 'headroom':
        return x + dose * ((denominator - x) // 20)
    ceiling = x.max(axis=0) if scenario == 'observed_best' else denominator
    return np.minimum(ceiling, x + dose * denominator // 100)


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def pq_write(path, rows, schema=None):
    t = pa.Table.from_pylist(rows, schema=schema)
    pq.write_table(t, path, compression='zstd', compression_level=9, use_dictionary=True)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def mask_value(js):
    return sum(1 << int(j) for j in js)


def _counter(wp, wm):
    return dict(plus_only=int((wp & ~wm).sum()), minus_only=int((~wp & wm).sum()),
                both=int((wp & wm).sum()), neither=int((~wp & ~wm).sum()), unresolved=0)


def pair_stats(K, ds, d, roster, plus, minus, kr=None):
    # Sentinel d+1 means full-support failure; all cases in this export are certified.
    cohort = K[roster]
    a, b = cohort[:, :, plus], cohort[:, :, minus]
    n = len(cohort)
    ai = np.zeros(n, dtype=bool); bi = np.zeros(n, dtype=bool)
    cells, magnitude = [], []
    kr = registered(d) if kr is None else kr
    for ci, c in enumerate(ds):
        if c not in REG_CAPS and ds == CAPS:
            continue
        av, bv = a[:, ci], b[:, ci]
        for k in kr:
            wa, wb = av <= k, bv <= k
            ai |= wa & ~wb; bi |= ~wa & wb
            cells.append(dict(dose=c, breadth=k, **_counter(wa, wb)))
        fa, fb = av <= d, bv <= d
        signed = av[fa & fb] - bv[fa & fb]
        q = None if not len(signed) else np.quantile(signed, [0.25, 0.5, 0.75]).tolist()
        magnitude.append(dict(dose=c, **_counter(fa, fb), negative=int((signed < 0).sum()),
                              zero=int((signed == 0).sum()), positive=int((signed > 0).sum()),
                              q25_median_q75_linear=q))
    return dict(n=n, breadths=list(kr), cells=cells, magnitudes=magnitude,
                target_union=dict(d_plus=int(ai.sum()), d_minus=int(bi.sum()), d_both=int((ai & bi).sum()),
                                  at_least_five_percent=(n + 19) // 20, one_row_share=1 / n if n else None))


def partitions(K, ds, d, ranks, ties):
    sole = (ranks == 1) & (ties == 1)
    joint = ~sole.any(axis=1)
    cardinal = ~sole[:, :2].any(axis=1)
    n = cardinal.sum()
    rank_cut = np.sort(ranks[cardinal, 0])[(int(n) + 9)//10 - 1]
    near = cardinal & (ranks[:, 0] <= rank_cut)
    paired = {}
    for tag, (plus, minus) in PAIR_DEFS.items():
        shared = ~(sole[:, plus] | sole[:, minus])
        cohorts = {'pair': shared, 'joint_three_rule': joint}
        if tag == 'median_mean':
            cohorts['native_mean_top_decile'] = near
        paired[tag] = {k: pair_stats(K, ds, d, z, plus, minus) for k, z in cohorts.items()}
    full = []
    for scope, z in [('all_eligible', np.ones(len(K), dtype=bool)), ('joint_three_rule', joint)]:
        for j, rule in enumerate(RULES):
            for ci, c in enumerate(ds):
                slab = K[z, ci, j]
                hist = np.bincount(slab, minlength=d + 2)
                full.append(dict(scope=scope, n=int(z.sum()), rule=rule, dose=c,
                                 already=int(hist[0]), positive=int(hist[1:-1].sum()),
                                 impossible=int(hist[-1]), unresolved=0,
                                 wins_by_breadth=np.cumsum(hist[:-1]).tolist()))
    return full, paired, cardinal, joint, near, int(rank_cut)


def crossed(x, us, values, rivals, K, cohort, ids):
    d = x.shape[1]
    kr = registered(d)
    out = []
    diagonal_count = 0
    for i in np.flatnonzero(cohort):
        row = x[i]
        m_gap = 2 * int(rivals[i, 0] - values[i, 0])
        h_gap = d * int(rivals[i, 1] - values[i, 1])
        for c in REG_CAPS:
            ci = CAPS.index(c)
            u = us[ci][i]
            mg, hg = max_cardinal(row, u, kr)
            mg = 2 * (mg - values[i, 0]); hg = d * (hg - values[i, 1])
            a = mg > m_gap; b = hg > h_gap
            assert np.array_equal(a, K[i, ci, 0] <= kr)
            assert np.array_equal(b, K[i, ci, 1] <= kr)
            diagonal_count += len(kr) * 2
            for j in np.flatnonzero(a ^ b):
                mw = bool(mg[j] > h_gap); hw = bool(hg[j] > m_gap)
                if mw and hw:
                    pattern = 'both_crossed_win'
                elif not mw and not hw:
                    pattern = 'both_crossed_lose'
                elif bool(a[j]) == mw:
                    pattern = 'gain_preserves'
                else:
                    pattern = 'gap_suffices'
                if d % 2:
                    thresh = int(rivals[i, 1])
                    above = 2 * row > thresh
                    deficit = d // 2 + 1 - int(above.sum())
                    pivots = int((~above & (2 * u > thresh)).sum())
                else:
                    deficit = pivots = None
                out.append(dict(target=ids[i], dose=c, breadth=kr[j],
                                actual='mean_only' if a[j] else 'median_only', pattern=pattern,
                                mean_gap=m_gap, median_gap=h_gap, mean_gain=int(mg[j]), median_gain=int(hg[j]),
                                mean_wins_median_gap=mw, median_wins_mean_gap=hw,
                                odd_median_deficit=deficit, odd_median_can_cross=pivots))
    summary = {}
    for direction in ('median_only', 'mean_only'):
        rows = [r for r in out if r['actual'] == direction]
        summary[direction] = dict(cells=len(rows), unique_ids=len({r['target'] for r in rows}), patterns={
            k: dict(cells=sum(r['pattern'] == k for r in rows),
                    unique_ids=len({r['target'] for r in rows if r['pattern'] == k})) for k in CATEGORIES})
    return out, dict(denominator_units='1/(2*d*scale) of normalized scores',
                     diagonal_decisions_checked=diagonal_count, diagonal_disagreements=0, **summary)


def build(cache, board_name, scenario, dest):
    start, cpu = perf_counter(), process_time()
    board = load(cache, board_name)
    keep, cols, x, ds, denom, unit, audit = describe(board, cache, scenario)
    ids = [board.ids[i] for i in keep]
    n, d = x.shape
    expectation = PLAN['primary'][board_name]
    assert board.audit['source_rows'] == expectation['source_rows']
    if scenario == 'primary':
        assert (n, d) == (expectation['eligible_rows'], expectation['tasks'])
    b, values = baselines(x)
    r, ranks, ties = rivals_and_ranks(values)
    weak = scenario == 'cofirst'
    us = [envelope(x, c, denom, scenario) for c in ds]
    K = np.empty((n, len(ds), len(RULES)), dtype=np.int16)
    cases = []
    count = Counter()
    for i, target in enumerate(ids):
        for ci, (dose, u) in enumerate(zip(ds, us)):
            a = (mean(x[i], u[i], int(r[i, 0]), weak), median(x[i], u[i], int(r[i, 1]), weak),
                 b.solve(i, u[i], weak))
            for j, (rule, ans) in enumerate(zip(RULES, a)):
                k, s = ans.k, ans.support
                assert k is None or len(s) == k
                assert len(set(s)) == len(s) and all(x[i, t] < u[i, t] for t in s)
                assert ((ans.margin >= 0 if weak else ans.margin > 0) == (k is not None))
                K[i, ci, j] = d + 1 if k is None else k
                count[(rule, ans.proof)] += 1
                cases.append(dict(target=target, dose=dose, rule=rule, k=k, support_mask=mask_value(s),
                                  margin=ans.margin, proof=ans.proof, search_nodes=ans.nodes))
    assert np.all(np.diff(K, axis=1) <= 0)
    full, paired, cardinal, joint, near, cutoff = partitions(K, ds, d, ranks, ties)
    targets, inverse = [], []
    for i, target in enumerate(ids):
        key = keep[i]
        targets.append(dict(target=target, fullname=board.names[key], source_runs=board.links[key] if board_name == 'helm113' else [board.links[key]],
                            flagged=board.flags[key], joint_three_rule=bool(joint[i]),
                            cardinal_pair=bool(cardinal[i]), native_mean_top_decile=bool(near[i]),
                            **{f'{rule}_{field}': int(array[i, j]) for j, rule in enumerate(RULES)
                               for field, array in [('score', values), ('rival', r), ('rank', ranks), ('tie_size', ties)]}))
        for j, rule in enumerate(RULES):
            k_win = K[i, :, j][:, None] <= np.arange(d + 1)
            first = [int(a) if b else None for a, b in zip(k_win.argmax(axis=0), k_win.any(axis=0))]
            inverse.append(dict(target=target, rule=rule, first_passing_dose_index_by_breadth=first))
    gap, g_summary = crossed(x, us, values, r, K, cardinal, ids) if scenario == 'primary' else ([], None)
    by_rule = {rule: {p: v for (z, p), v in sorted(count.items()) if z == rule} for rule in RULES}
    winners = {rule: [i for i, rk in zip(ids, ranks[:, j]) if rk == 1] for j, rule in enumerate(RULES)}
    native_focus = min((i for i in range(n) if joint[i]), key=lambda i: (ranks[i, 0], ids[i]))
    summary = dict(plan_id=PLAN['id'], board=board_name, scenario=scenario, n=n, d=d, dose_values=list(ds),
                   dose_unit=unit, score_denominator=denom, endpoint='co_first' if weak else 'sole_first',
                   source=board.audit, matrix=audit, roster_exclusions=sorted(set(board.ids) - set(ids)),
                   matrix_tasks=[board.tasks[j] for j in cols], baseline_winners=winners, proof_counts=by_rule,
                   top_decile_native_mean_rank_cutoff=cutoff,
                   native_focus_common_three_rule=ids[native_focus], full_grid=full, paired=paired,
                   crossed_gap=g_summary)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix='.stage-') as td:
        stage = Path(td)
        pq_write(stage/'targets.parquet', targets)
        pq_write(stage/'cases.parquet', cases, CASE_SCHEMA)
        pq_write(stage/'dose_brackets.parquet', inverse)
        if scenario == 'primary':
            pq_write(stage/'crossed_gap.parquet', gap, GAP_SCHEMA)
        write_json(stage/'summary.json', summary)
        scientific = {p.name: digest(p) for p in sorted(stage.iterdir())}
        write_json(stage/'manifest.json', dict(plan_sha256=digest(PLAN_PATH), files=scientific,
                   case_rows=len(cases), target_rows=n, dose_bracket_rows=len(inverse),
                   crossed_gap_rows=len(gap), python=platform.python_version(), numpy=np.__version__,
                   pyarrow=pa.__version__))
        for p in sorted(stage.iterdir(), key=lambda p: p.name == 'manifest.json'):
            p.replace(dest / p.name)
    print(json.dumps(dict(board=board_name, scenario=scenario, n=n, d=d, output=str(dest),
                          cpu_seconds=round(process_time()-cpu, 3), wall_seconds=round(perf_counter()-start, 3),
                          peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--board', choices=list(PLAN['primary']), required=True)
    p.add_argument('--scenario', default='primary')
    a = p.parse_args()
    assert a.scenario in ['primary', *PLAN['sensitivity']['both'], *PLAN['sensitivity'][a.board]]
    dest = a.out / a.scenario / a.board
    if (dest/'manifest.json').exists():
        raise SystemExit(f'Existing committed attempt: {dest}; select a clean output path')
    dest.mkdir(parents=True, exist_ok=True)
    build(a.cache, a.board, a.scenario, dest)


if __name__ == '__main__':
    main()
