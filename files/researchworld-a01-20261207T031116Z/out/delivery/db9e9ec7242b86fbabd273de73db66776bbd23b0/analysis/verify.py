"""Independent keyed replay of exported frontiers, margins, minima and primary summaries."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
from time import process_time

import numpy as np
import pyarrow.parquet as pq
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.stats import rankdata

from panel import CATEGORIES, CAPS, PLAN, PLAN_PATH, REG_CAPS, RULES, describe, digest, envelope, registered
from source import load


def csvless_keys(records, fields, expected):
    result = {tuple(r[f] for f in fields): r for r in records}
    assert len(result) == len(records), f'duplicate key: {fields}'
    assert result.keys() == set(expected), f'key mismatch: {fields}'
    return result


def order_stat(row):
    d = row.shape[-1]; z = np.sort(row, axis=-1)
    return z[..., (d-1)//2] + z[..., d//2]


def validation_context(cache, board_name, scenario):
    board = load(cache, board_name)
    keep, cols, x, ds, denom, unit, audit = describe(board, cache, scenario)
    ids = tuple(board.ids[i] for i in keep)
    base_borda = ((2 * rankdata(x, axis=0, method='average') - 2).astype(np.int64)).sum(axis=1)
    v = np.column_stack((x.sum(axis=1), order_stat(x), base_borda))
    return ids, x, ds, denom, unit, audit, v


def assess_counts(av, bv):
    z = Counter(zip(av, bv))
    return {'plus_only': z[True, False], 'minus_only': z[False, True], 'both': z[True, True],
            'neither': z[False, False], 'unresolved': 0}


def replay_summaries(summary, K, x, ids, rows, rules_base):
    n, d = x.shape
    ds = tuple(summary['dose_values'])
    cp = np.array([rows[(i,)]['cardinal_pair'] for i in ids])
    cj = np.array([rows[(i,)]['joint_three_rule'] for i in ids])
    cn = np.array([rows[(i,)]['native_mean_top_decile'] for i in ids])
    unique_winners = (rules_base.max(axis=0) == rules_base)
    unique_winners[:, unique_winners.sum(axis=0) != 1] = False
    assert np.array_equal(cp, ~unique_winners[:, :2].any(axis=1))
    assert np.array_equal(cj, ~unique_winners.any(axis=1))
    cutoff = sorted(rows[(t,)]['mean_rank'] for t, eligible in zip(ids, cp) if eligible)[(int(cp.sum())+9)//10-1]
    assert np.array_equal(cn, cp & np.array([rows[(t,)]['mean_rank'] <= cutoff for t in ids]))
    assert summary['top_decile_native_mean_rank_cutoff'] == cutoff
    assert summary['native_focus_common_three_rule'] == min((t for t, z in zip(ids, cj) if z),
                                                            key=lambda t: (rows[(t,)]['mean_rank'], t))
    table = csvless_keys(summary['full_grid'], ('scope', 'rule', 'dose'),
                         product(('all_eligible', 'joint_three_rule'), RULES, ds))
    for scope, eligible in [('all_eligible', np.ones(n, dtype=bool)), ('joint_three_rule', cj)]:
        for j, rule in enumerate(RULES):
            assert summary['baseline_winners'][rule] == [t for i, t in enumerate(ids) if rules_base[i,j] == rules_base[:,j].max()]
            for ci, c in enumerate(ds):
                hist = Counter(K[eligible, ci, j])
                row = table[scope, rule, c]
                assert row['n'] == eligible.sum() and row['unresolved'] == 0
                assert row['already'] == hist[0] and row['impossible'] == hist[d+1]
                assert row['positive'] == sum(hist[k] for k in range(1, d+1))
                assert row['wins_by_breadth'] == [sum(hist[h] for h in range(k+1)) for k in range(d+1)]
    for label, plus, minus in [('median_mean', 1, 0), ('borda_mean', 2, 0), ('borda_median', 2, 1)]:
        pairs = summary['paired'][label]
        cohorts = {'pair': ~unique_winners[:, [plus, minus]].any(axis=1), 'joint_three_rule': cj}
        if label == 'median_mean':
            cohorts['native_mean_top_decile'] = cn
        assert set(pairs.keys()) == set(cohorts.keys())
        for scope, eligible in cohorts.items():
            s = pairs[scope]; m = int(eligible.sum())
            ks = registered(d); cs = tuple(c for c in ds if ds != CAPS or c in REG_CAPS)
            assert s['n'] == m and s['breadths'] == list(ks)
            cell_table = csvless_keys(s['cells'], ('dose','breadth'), product(cs, ks))
            mag_table = csvless_keys(s['magnitudes'], ('dose',), product(cs))
            up, down = np.zeros(m, dtype=bool), np.zeros(m, dtype=bool)
            for c in cs:
                u = K[eligible, ds.index(c), plus]; v = K[eligible, ds.index(c), minus]
                for k in ks:
                    a, b = u <= k, v <= k
                    row = cell_table[c, k]
                    assert {f: row[f] for f in assess_counts(a, b)} == assess_counts(a, b)
                    up |= a & ~b; down |= b & ~a
                a = u <= d; b = v <= d; t = mag_table[c,]
                assert {f: t[f] for f in assess_counts(a, b)} == assess_counts(a, b)
                delta = sorted((u[a & b] - v[a & b]).tolist())
                assert (t['negative'],t['zero'],t['positive']) == tuple(sum(f(z) for z in delta) for f in
                                                                         (lambda z: z < 0, lambda z: z == 0, lambda z: z > 0))
                q = [0.25,0.5,0.75]
                interp = np.interp(np.array(q)*(len(delta)-1), np.arange(len(delta)), delta).tolist() if delta else None
                assert t['q25_median_q75_linear'] == interp
            assert s['target_union'] == dict(d_plus=int(up.sum()), d_minus=int(down.sum()), d_both=int((up & down).sum()),
                                             at_least_five_percent=(m+19)//20, one_row_share=1/m if m else None)
    return cp


def feasible_med(row, u, k, pivot, weak):
    """Independent fixed-budget feasibility; optimize upper quota after lower quota."""
    d = len(row); goal = pivot + (not weak)
    if d % 2:
        enough = (2 * row >= goal)
        # Edit at most k of the remaining coordinates that can reach the pivot.
        return enough.sum() + min(k, np.count_nonzero(~enough & (2*u >= goal))) >= d//2+1
    for a in set(row) | set(u):
        # Buy the lower-middle quota first, prioritizing joint upper gains; any remaining upper
        # crossings cost one each. Tests fixed k, not the min-over-intersection formula.
        lower = (row >= a); upper = row >= goal - a
        al = (~lower & (u >= a)); au = (~upper & (u >= goal-a))
        lower_cost = max(0, d//2+1 - lower.sum())
        if lower_cost > min(k, al.sum()):
            continue
        joint = min(lower_cost, (al & au).sum())
        if upper.sum() + joint + min(k-lower_cost, au.sum()-joint) >= d//2:
            return True
    return False


def verify(cache, root, board_name, scenario):
    start = process_time()
    root = root / scenario / board_name
    manifest = json.loads((root / 'manifest.json').read_text())
    assert manifest['plan_sha256'] == digest(PLAN_PATH)
    actual = {p.name: digest(p) for p in root.iterdir() if p.name != 'manifest.json'}
    assert actual == manifest['files']
    def read(name):
        return pq.read_table(root / (name+'.parquet')).to_pylist()
    ids, x, ds, denom, unit, audit, base = validation_context(cache, board_name, scenario)
    n, d = x.shape
    summary = json.loads((root/'summary.json').read_text())
    assert (n, d, list(ds), denom, unit, audit) == (summary['n'], summary['d'], summary['dose_values'],
                                                 summary['score_denominator'], summary['dose_unit'], summary['matrix'])
    assert scenario != 'primary' or (n, d) == (PLAN['primary'][board_name]['eligible_rows'], PLAN['primary'][board_name]['tasks'])
    assert manifest['case_rows'] == n*len(ds)*len(RULES) and manifest['target_rows'] == n
    rows = csvless_keys(read('targets'), ('target',), product(ids))
    records = csvless_keys(read('cases'), ('target','dose','rule'), product(ids, ds, RULES))
    inverse = csvless_keys(read('dose_brackets'), ('target','rule'), product(ids,RULES))
    weak = scenario == 'cofirst'
    assert summary['endpoint'] == ('co_first' if weak else 'sole_first')
    jtarget = np.arange(n)
    rival_baselines = np.empty_like(base)
    for i, target in enumerate(ids):
        rivals = jtarget != i
        for j, rule in enumerate(RULES):
            others = base[rivals,j]
            h = int(others.max()); score = int(base[i,j])
            row = rows[target,]
            rank = int((others > score).sum())+1; ties = int((others == score).sum())+1
            rival_baselines[i,j] = h
            assert (row[rule+'_score'], row[rule+'_rival'], row[rule+'_rank'], row[rule+'_tie_size']) == (score, h, rank, ties)
    K = np.full((n,len(ds),3), d+1, dtype=np.int16)
    proofs = Counter()
    subset_binary = ((np.arange(2**d)[:,None] >> np.arange(d)) & 1).astype(bool) if d <= 6 else None
    suffix_solvers = Counter()
    direct_max = {}
    for ci, c in enumerate(ds):
        us = envelope(x, c, denom, scenario)
        for i, target in enumerate(ids):
            row, u = x[i], us[i]
            rivals = jtarget != i
            x_other = x[rivals]
            bas = base[rivals,2]
            gap = bas - base[i,2]
            req = gap + (not weak)
            # Update in intervals, without production sorted-insertion/pruning.
            pos_gain = ((x_other >= row) & (x_other < u)).astype(np.int16)
            pos_gain += ((x_other > row) & (x_other <= u)).astype(np.int16)
            coef = pos_gain.sum(axis=0) + pos_gain
            full_borda_margin = int((coef.sum(axis=1) - gap).min())
            if d <= 6:
                assert subset_binary is not None
                subset_sizes = subset_binary.sum(axis=1)
                subset_rows = np.where(subset_binary, u[None,:], row[None,:])
                med_scores = order_stat(subset_rows)
            for j, rule in enumerate(RULES):
                z = records[target,c,rule]
                k, mask = z['k'], z['support_mask']
                assert 0 <= mask < 1 << d
                chosen = [t for t in range(d) if (mask >> t) & 1]
                assert all(u[t] > row[t] for t in chosen)
                new = row.copy(); new[chosen] = u[chosen]
                h = rival_baselines[i,j]
                if j == 0:
                    margin = int(new.sum()) - h
                    full = int(u.sum()) - h
                    if k:
                        below = int(row.sum()) + sum(sorted((u-row).tolist(), reverse=True)[:k-1]) - h
                        assert below < (not weak)
                elif j == 1:
                    margin = int(order_stat(new)) - h
                    full = int(order_stat(u)) - h
                    if k:
                        if d <= 6:
                            assert int(med_scores[subset_sizes < k].max()) - h < (not weak)
                        else:
                            assert not feasible_med(row, u, k-1, h, weak)
                else:
                    margin = int((coef[:,chosen].sum(axis=1) - gap).min())
                    full = full_borda_margin
                    if k:
                        t = k-1
                        gt = req > 0
                        a, need = coef[gt], req[gt]
                        if np.any(np.sort(a,axis=1)[:,::-1][:,:t].sum(axis=1) < need):
                            suffix_solvers['borda_rival_lower'] += 1
                        elif d <= 6:
                            # Exhaustive sizes smaller than k against all initially blocking rivals.
                            assert not np.any(np.all(subset_binary[subset_sizes <= t] @ a.T >= need, axis=1))
                            suffix_solvers['borda_all_subsets'] += 1
                        else:
                            fit = milp(np.zeros(d), integrality=np.ones(d), bounds=Bounds(0,1),
                                       constraints=[LinearConstraint(a, need, np.inf),
                                                    LinearConstraint(np.ones(d), 0, t)],
                                       options={'mip_rel_gap': 0, 'time_limit': 30})
                            assert fit.status == 2, ('Borda minimality not independently verified',target,c,k,fit.message)
                            suffix_solvers['borda_independent_highs'] += 1
                    if board_name == 'helm113' or (i % 89 == 0 and scenario == 'primary'):
                        changed = x.copy(); changed[i] = new
                        total = (2 * rankdata(changed, axis=0, method='average') - 2).astype(np.int64).sum(axis=1)
                        assert margin == int(total[i] - total[rivals].max())
                        suffix_solvers['borda_from_scratch_reranks'] += 1
                assert z['margin'] == margin
                if k is None:
                    assert len(chosen) == np.count_nonzero(u > row) and margin == full < (not weak)
                    assert z['proof'] == 'full_support_failure'
                else:
                    assert len(chosen) == k and margin >= (not weak)
                    assert (k == 0) == (z['proof'] == 'baseline')
                    K[i,ci,j] = k
                proofs[rule,z['proof']] += 1
            if scenario == 'primary' and c in REG_CAPS and rows[target,]['cardinal_pair']:
                for k in registered(d):
                    a = int(row.sum()) + sum(sorted((u-row).tolist(), reverse=True)[:k])
                    if d <= 6:
                        h = int(med_scores[subset_sizes <= k].max())
                    else:
                        # Scan possible attained odd medians descending. At least d//2+1 values
                        # must pass; count remaining low entries after the best k crossings.
                        for h in sorted({*row,*u}, reverse=True):
                            low = row < h
                            if low.sum() - min(k,int((low & (u >= h)).sum())) <= d//2:
                                break
                        h = 2 * int(h)
                    direct_max[target,c,k] = (a, h)
    assert np.all(np.diff(K,axis=1) <= 0)
    for i, target in enumerate(ids):
        for j, rule in enumerate(RULES):
            assert inverse[target,rule]['first_passing_dose_index_by_breadth'] == [
                next((c for c in range(len(ds)) if K[i,c,j] <= k), None) for k in range(d+1)]
    assert {r:{p:v for (z,p),v in proofs.items() if r==z} for r in RULES} == summary['proof_counts']
    cp = replay_summaries(summary,K,x,ids,rows,base)
    if scenario == 'primary':
        expected = {}
        for i in np.flatnonzero(cp):
            t = ids[i]
            v = base[i]; rival = rival_baselines[i]
            gm = 2*int(rival[0]-v[0]); gh = d*int(rival[1]-v[1])
            for c in REG_CAPS:
                for k in registered(d):
                    a0, b0 = direct_max[t,c,k]
                    a, b = 2*int(a0-v[0]), d*int(b0-v[1])
                    own_a, own_b = (a0>rival[0], b0>rival[1]); ci = ds.index(c)
                    assert (bool(own_a),bool(own_b)) == (K[i,ci,0] <= k,K[i,ci,1] <= k)
                    if own_a == own_b:
                        continue
                    cross = a>gh,b>gm
                    labels = {(True,True):'both_crossed_win',(False,False):'both_crossed_lose',
                              (bool(own_a),bool(own_b)):'gain_preserves',
                              (bool(own_b),bool(own_a)):'gap_suffices'}
                    expected[t,c,k] = ('mean_only' if own_a else 'median_only',labels[cross],gm,gh,a,b,*cross)
        ledger = csvless_keys(read('crossed_gap'), ('target','dose','breadth'), expected.keys())
        for key, z in ledger.items():
            assert expected[key] == tuple(z[f] for f in ('actual','pattern','mean_gap','median_gap','mean_gain','median_gain',
                                                          'mean_wins_median_gap','median_wins_mean_gap'))
        gsum = summary['crossed_gap']
        for dr in ('median_only','mean_only'):
            subset = [z for z in ledger.values() if z['actual']==dr]
            stats = gsum[dr]
            assert stats['cells'] == len(subset) and stats['unique_ids'] == len({z['target'] for z in subset})
            for p in CATEGORIES:
                z = [t for t in subset if t['pattern']==p]
                assert stats['patterns'][p] == dict(cells=len(z),unique_ids=len({t['target'] for t in z}))
        assert gsum['diagonal_decisions_checked']==2*len(direct_max) and gsum['diagonal_disagreements']==0
    print(json.dumps(dict(board=board_name, scenario=scenario, case_rows=len(records), baseline_targets=n,
                          replayed_diagonal_decisions=2*len(direct_max), extra_borda_checks=suffix_solvers,
                          cpu_seconds=round(process_time()-start,3))), flush=True)


def test_keys():
    good = [{'id': 'A'},{'id':'B'}]
    csvless_keys(good, ('id',), [('B',),('A',)])
    for bad in [good[:-1], [good[0],good[0]], [good[0],{'id':'C'}]]:
        try:
            csvless_keys(bad, ('id',), [('A',),('B',)])
        except AssertionError:
            pass
        else:
            raise AssertionError('failed to detect missing/duplicate/extra key')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--board',choices=list(PLAN['primary']),required=True)
    p.add_argument('--scenario',default='primary')
    a=p.parse_args(); test_keys(); verify(a.cache,a.out,a.board,a.scenario)
