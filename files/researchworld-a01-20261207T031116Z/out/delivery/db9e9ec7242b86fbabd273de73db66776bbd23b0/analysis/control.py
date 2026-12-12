"""Uniform fixed-breadth control with exact and paired Monte Carlo evidence."""
import argparse
from itertools import combinations
import json
from math import comb, log, sqrt
from pathlib import Path
from time import process_time

import numpy as np
import pyarrow.parquet as pq

from panel import PLAN, PLAN_PATH, digest, describe, envelope, pq_write, write_json
from source import load
from solvers import RULES, baselines, rivals_and_ranks


def hypergeom(d, can_cross, chosen, deficit):
    denom = comb(d,chosen)
    need = max(deficit,0)
    lo = max(need, chosen-(d-can_cross)); hi = min(chosen,can_cross)
    return sum(comb(can_cross,i)*comb(d-can_cross,chosen-i) for i in range(lo,hi+1)), denom


def masks(d,k,seed,draws):
    exact = k == 1 or d <= 6
    if exact:
        combos = np.array(list(combinations(range(d),k)))
    else:
        rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed)))
        combos = rng.permuted(np.broadcast_to(np.arange(d),(draws,d)),axis=1)[:,:k]
    z = np.zeros((len(combos),d),dtype=np.int32)
    z[np.arange(len(combos))[:,None],combos] = 1
    return z, exact


def exact_replay_cases(b, x, us, i, z, gaps, ref):
    """Full recomputation, independent of the rank update, on selected support fixtures."""
    coef, gap = b.problem(i,us[i]); d = x.shape[1]
    from scipy.stats import rankdata
    for a, expect in zip(z,ref):
        updated = np.where(a,us[i],x[i]); mat = x.copy(); mat[i] = updated
        ranked = (2 * rankdata(mat,axis=0)-2).astype(np.int64).sum(axis=1)
        sorted_u = np.sort(updated)
        assert bool(expect[0]) == bool(updated.sum() > gaps[i,0])
        assert bool(expect[1]) == bool(sorted_u[(d-1)//2]+sorted_u[d//2]>gaps[i,1])
        assert bool(expect[2]) == bool(ranked[i] > np.delete(ranked,i).max())
        assert int((coef @ a-gap).min()) == int(ranked[i]-np.delete(ranked,i).max())


def run(cache, root, board_name):
    begin = process_time()
    primary = root/'primary'/board_name
    manifest = json.loads((primary/'manifest.json').read_text())
    assert manifest['files']['cases.parquet']==digest(primary/'cases.parquet')
    assert manifest['files']['targets.parquet']==digest(primary/'targets.parquet')
    dest = root/'control'/board_name
    assert not (dest/'manifest.json').exists()
    dest.mkdir(parents=True,exist_ok=True)
    board = load(cache,board_name)
    keep, cols, x, _, denominator, _, _ = describe(board,cache,'primary')
    ids = [board.ids[i] for i in keep]
    b, stats = baselines(x)
    rival, _, _ = rivals_and_ranks(stats)
    n,d = x.shape
    p = PLAN['uniform_control']; dose = p['caps_pp']; ks = sorted({1,(d+3)//4})
    case = {(r['target'], r['dose'], r['rule']):r['k'] for r in pq.read_table(primary/'cases.parquet').to_pylist()}
    base = {r['target']:r for r in pq.read_table(primary/'targets.parquet').to_pylist()}
    cohorts = {'all_eligible':np.ones(n,dtype=bool),
               'joint_three_rule': np.array([base[t]['joint_three_rule'] for t in ids]),
               'cardinal_pair': np.array([base[t]['cardinal_pair'] for t in ids])}
    cases, draw_records, summary = [], [], []
    spot_checks=0
    for k in ks:
        z, exact = masks(d,k,p['seed'],p['draws_when_not_exact'])
        serial_z = z @ (1 << np.arange(d,dtype=np.int64))
        assert np.all(z.sum(axis=1)==k)
        assert not exact or len(set(serial_z)) == len(serial_z) == comb(d,k)
        draws = len(z)
        for c in dose:
            u = envelope(x,c,denominator,'primary')
            total = np.zeros((len(cohorts),draws,3),dtype=np.int32)
            oracle = np.zeros((len(cohorts),3),dtype=np.int32)
            expected_med = np.zeros(len(cohorts),dtype=np.int64)
            nondegenerate = np.zeros((len(cohorts),3),dtype=np.int32)
            for i,t in enumerate(ids):
                can = [case[t,c,rule] is not None and case[t,c,rule] <= k for rule in RULES]
                already = [case[t,c,rule] == 0 for rule in RULES]
                s = np.broadcast_to(np.array(already,dtype=bool),(draws,3)).copy()
                certain = list(already)
                if can[0] and not already[0]:
                    lifts = u[i] - x[i]
                    certain[0] = bool(stats[i,0] + np.sort(lifts)[:k].sum() > rival[i,0])
                    s[:,0] = stats[i,0] + z @ lifts > rival[i,0]
                exact_med_num = exact_med_den = None
                if d % 2:
                    deficit = d//2+1 - int((2*x[i] > rival[i,1]).sum())
                    available = (2*x[i] <= rival[i,1]) & (2*u[i] > rival[i,1])
                    exact_med_num, exact_med_den = hypergeom(d,int(available.sum()),k,deficit)
                    assert can[1] == (exact_med_num>0)
                    certain[1] = exact_med_num == exact_med_den
                    if can[1] and not already[1]:
                        s[:,1] = z @ available.astype(np.int32) >= deficit
                    if exact:
                        assert int(s[:,1].sum()) * exact_med_den == exact_med_num * draws
                elif can[1] and not already[1]:
                    sm = np.sort(np.where(z,u[i][None,:],x[i][None,:]),axis=1)
                    s[:,1] = sm[:,(d-1)//2]+sm[:,d//2]>rival[i,1]
                if can[2] and not already[2]:
                    a,gap=b.problem(i,u[i]); pos=gap>=0
                    certain[2] = bool(np.all(np.sort(a[pos],axis=1)[:,:k].sum(axis=1)>gap[pos]))
                    s[:,2] = np.all(z @ a[pos].T>gap[pos],axis=1)
                assert np.all(s <= can) and np.all(s >= certain)
                assert not exact or list(s.any(axis=0)) == can
                if (i % 71==0 or i==n-1) and (can != [False,False,False] or i==0):
                    exact_replay_cases(b,x,u,i,z[:min(draws,5)],rival,s[:min(draws,5)])
                    spot_checks += min(draws,5)
                for j,rule in enumerate(RULES):
                    hits=int(s[:,j].sum())
                    num, den = (hits,draws) if exact else (
                        (exact_med_num,exact_med_den) if j==1 else ((int(certain[j]),1) if (certain[j] or not can[j]) else (None,None)))
                    cases.append(dict(target=t,dose=c,breadth=k,rule=rule,oracle_can_win=can[j],
                                      evaluated_supports=draws,winning_supports_or_draws=hits,
                                      uniform_exact_num=num,uniform_exact_den=den,
                                      uniform_exact_method=('enumeration' if exact else
                                          ('hypergeom' if j==1 else ('degenerate' if num is not None else None)))))
                for j,v in enumerate(cohorts.values()):
                    if v[i]:
                        total[j] += s; oracle[j] += can
                        if not exact:
                            nondegenerate[j] += [int(p and not q) for p,q in zip(can,certain)]
                        if exact_med_num is not None:
                            expected_med[j] += exact_med_num
            for j,(scope, cohort) in enumerate(cohorts.items()):
                size=int(cohort.sum())
                draw_counts=total[j]
                const=oracle[j]/size
                means=draw_counts.sum(axis=0)/(draws*size)
                se_denom = sqrt(draws)*size
                e=means.copy()
                if d % 2:
                    e[1]=int(expected_med[j]) / (comb(d,k) * size)
                sep = {}
                for tag,pair in [('median_minus_mean',(1,0)),('borda_minus_mean',(2,0)),('borda_minus_median',(2,1))]:
                    a,b2=pair; diffs=draw_counts[:,a]-draw_counts[:,b2]
                    plug_in = (draw_counts[:,a] if a!=1 else 0) - (draw_counts[:,b2] if b2!=1 else 0)
                    unknown_a = int(nondegenerate[j,a]); unknown_b = int(nondegenerate[j,b2])
                    width = (unknown_a + unknown_b) / size
                    sep[tag]=dict(paired_mc_or_exact_mean=int(diffs.sum())/(draws*size),
                                  conditional_mc_se=0.0 if exact else float(diffs.std(ddof=1)/se_denom),
                                  paired_mc_95_hoeffding_halfwidth=width * sqrt(log(40)/(2*draws)),
                                  uniform_summary_difference=float(e[a]-e[b2]),
                                  uniform_summary_difference_mc_se=0.0 if exact else float(plug_in.std(ddof=1)/se_denom),
                                  uniform_summary_difference_95_hoeffding_halfwidth=(
                                      (0 if a==1 else unknown_a)+(0 if b2==1 else unknown_b)) / size * sqrt(log(40)/(2*draws)))
                summary.append(dict(scope=scope,eligible=size,dose=c,breadth=k,draws=draws,
                                    mode='exhaustive' if exact else 'monte_carlo_with_exact_median_expectation',
                                    rule_rates={rule:dict(oracle_n=int(oracle[j,h]),oracle_rate=float(const[h]),
                                                          uniform_estimate=float(e[h]),
                                                          uniform_mc_or_exact_mean=float(means[h]),
                                                          uniform_mc_se=0.0 if exact else float(draw_counts[:,h].std(ddof=1)/se_denom),
                                                          nondegenerate_targets_for_support_draw=int(nondegenerate[j,h]),
                                                          oracle_minus_uniform=float(const[h]-e[h]),
                                                          oracle_minus_uniform_mc_se=0.0 if exact or h==1 else float(draw_counts[:,h].std(ddof=1)/se_denom),
                                                          oracle_minus_uniform_95_hoeffding_halfwidth=0.0 if h==1 else
                                                              int(nondegenerate[j,h]) / size * sqrt(log(40)/(2*draws)))
                                                for h,rule in enumerate(RULES)},
                                    paired_uniform_differences=sep))
            for draw in range(draws):
                draw_records.append(dict(dose=c,breadth=k,draw=draw,support_mask=int(serial_z[draw]),
                                         **{f'{scope}_{rule}_wins':int(total[j,draw,h])
                                            for j,scope in enumerate(cohorts) for h,rule in enumerate(RULES)}))
    pq_write(dest/'cases.parquet', cases)
    pq_write(dest/'draws.parquet', draw_records)
    write_json(dest/'summary.json',dict(board=board_name,n=n,d=d,seed=p['seed'],rng='NumPy PCG64',
                                      source_full_rerank_spot_checks=spot_checks, dose_unit='percentage_points',
                                      endpoint='sole_first',rows=summary))
    write_json(dest/'manifest.json',dict(plan_sha256=digest(PLAN_PATH), primary_manifest_sha256=digest(primary/'manifest.json'),
               files={f.name:digest(f) for f in sorted(dest.iterdir())}, case_rows=len(cases), draw_rows=len(draw_records)))
    print(dict(board=board_name,uniform_case_rows=len(cases),uniform_draw_rows=len(draw_records),
               spot_checks=spot_checks,cpu_seconds=round(process_time()-begin,3)),flush=True)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--board', required=True, choices=list(PLAN['primary']))
    a=p.parse_args(); run(a.cache,a.out,a.board)
