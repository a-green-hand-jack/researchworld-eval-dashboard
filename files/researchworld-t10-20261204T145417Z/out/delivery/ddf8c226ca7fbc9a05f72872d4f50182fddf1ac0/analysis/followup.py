"""Phase-2 sensitivity: conditional hard-disagreement and the two original orderings."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from functools import lru_cache
import json
from math import comb
from pathlib import Path
import time

import numpy as np

from counts import CENTERED, PRIORITY, clean_cutoffs, hg_table, solve_batch
from design import ALPHA, N_PUBLIC, N_SYNTHETIC, PUBLIC, SEED, SYNTHETIC, audited_rows, cohort, digest
from summarize import binomial_ci, mean_ci, with_ci


METHODS = ('priority', 'centered', 'conditional_disagreement')
PHASE = 2


@lru_cache(maxsize=16384)
def hypergeom_counts(M, m, errors):
    """The lower support, integer weights and prefix integer weights for D_g."""
    lo, hi = max(0, m-M+errors), min(m, errors)
    w = comb(errors, lo)*comb(M-errors, m-lo)
    mass, prefix = [w], [w]
    for i in range(lo, hi):
        w = (w*(errors-i)*(m-i))//((i+1)*(M-errors-m+i+1))
        mass.append(w)
        prefix.append(prefix[-1]+w)
    return lo, mass, prefix


def low_tail_count(M0, M1, m0, m1, A, B, d):
    """Integer numerator of P(D<=d | A,B,m0,m1)."""
    start0, mass, _ = hypergeom_counts(M0,m0,A)
    start1, _, prefix = hypergeom_counts(M1,m1,B)
    last = d-start0-start1
    return sum(v*prefix[min(last-i,len(prefix)-1)] for i,v in enumerate(mass[:max(0,last+1)]))


def supported_errors(M1, x0, m1, x1, t):
    observed_fp = m1-x1
    delta = t-M1
    A = max(x0, delta+observed_fp)
    return A, A-delta


def conditional_disagreement(M0, M1, m0, m1, x0, x1):
    """Invert profiled conditional inclusive lower tails at alpha=1/20."""
    den = comb(M0,m0)*comb(M1,m1)
    d = x0+m1-x1
    lo, hi = x0+x1, x0+x1+M0+M1-m0-m1
    center = M1+x0-m1+x1  # allocation with no additional discrepancies

    def accepted(t):
        A, B = supported_errors(M1,x0,m1,x1,t)
        return 20*low_tail_count(M0,M1,m0,m1,A,B,d) > den

    a, b = lo-1, center
    while b-a > 1:
        mid = (a+b)//2
        if accepted(mid):
            b = mid
        else:
            a = mid
    first = b
    a, b = center, hi+1
    while b-a > 1:
        mid = (a+b)//2
        if accepted(mid):
            a = mid
        else:
            b = mid
    return first, a


def run_followup_cell(args):
    name, n, reps, data, out = args
    start, cpu = time.perf_counter(), time.process_time()
    code, y, score = cohort(name,data)
    M = len(score)
    hard = (score >= .5).astype(np.int64)
    M0 = int((hard == 0).sum())
    M1 = M-M0
    audit = audited_rows(M,n,reps,code,PHASE)
    ya, ha = y[audit], hard[audit]
    m0 = np.sum(1-ha,axis=1,dtype=np.int64)
    m1 = n-m0
    x0 = np.sum((1-ha)*ya,axis=1,dtype=np.int64)
    x1 = np.sum(ha*ya,axis=1,dtype=np.int64)
    unique, idx = np.unique(np.column_stack((m0,x0,x1)),return_inverse=True,axis=0)
    idx = idx.reshape(-1)
    results = np.empty((len(unique),3,2),dtype=np.int64)
    fail = np.zeros((len(unique),3),dtype=bool)
    limits = np.r_[0,np.flatnonzero(np.diff(unique[:,0]))+1,len(unique)]
    for a,b in zip(limits[:-1],limits[1:]):
        s0 = int(unique[a,0])
        s1 = n-s0
        solved,failed = solve_batch(hg_table(M0,s0),hg_table(M1,s1),unique[a:b,1:],
                                    clean_cutoffs(M0,M1,s0,s1),ALPHA)
        results[a:b,:2] = solved[:,[PRIORITY,CENTERED]]
        fail[a:b,:2] = failed[:,[PRIORITY,CENTERED]]
    for j,(s0,u,v) in enumerate(unique.tolist()):
        results[j,2] = conditional_disagreement(M0,M1,s0,n-s0,u,v)
        if u == 0 and v == n-s0:
            assert np.array_equal(results[j,0],results[j,2])
    # Evaluation truth is computed after all interval fitting, never passed to any estimator.
    total = int(y.sum())
    k = results[idx]
    bounds = k/M
    covered = (k[:,:,0] <= total) & (k[:,:,1] >= total)
    stem = f'{name}-n{n}'
    partial = out/f'{stem}.partial.npz'
    path = out/f'{stem}.npz'
    np.savez_compressed(partial,methods=np.array(METHODS),bounds=bounds,covered=covered,fallback=fail[idx],
                        audit_ids=audit,m0=m0,m1=m1,x0=x0,x1=x1,clean=(x0 == 0)&(x1 == m1),
                        n=n,M=M,M0=M0,total=total,alpha=ALPHA,phase=PHASE,
                        seed_key=np.array([SEED,code,n,PHASE]))
    partial.replace(path)
    meta = dict(cell_id=stem,cohort=name,cohort_id=code,n=n,M=M,M0=M0,M1=M1,reps=reps,alpha=ALPHA,
                phase=PHASE,seed=SEED,total=total,truth=total/M,per_audit_file=f'per_audit/{path.name}',
                sha256=digest(path),wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu)
    (out/f'{stem}.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(f'Phase 2 {stem}: {reps} paired audits, {meta["cpu_seconds"]:.3f} seconds CPU',flush=True)


def summarize(runs,out):
    rows, ledger = [], []
    for name in list(PUBLIC)+list(SYNTHETIC):
        for n in (N_PUBLIC if name in PUBLIC else N_SYNTHETIC):
            stem = f'{name}-n{n}'
            meta = json.loads((runs/f'{stem}.json').read_text())
            ledger.append(meta)
            path = runs/f'{stem}.npz'
            assert digest(path) == meta['sha256']
            with np.load(path,allow_pickle=False) as run:
                assert run['phase'] == PHASE and list(run['methods']) == list(METHODS)
                clean,cov,fail = run['clean'],run['covered'],run['fallback']
                w = run['bounds'][:,:,1]-run['bounds'][:,:,0]
            R = meta['reps']
            for j,method in enumerate(METHODS):
                gain = w[:,j]-w[:,0]
                row = dict(cell_id=stem,cohort=name,study='public' if name in PUBLIC else 'synthetic',
                           n=n,M=meta['M'],M0=meta['M0'],M1=meta['M1'],reps=R,phase=PHASE,method=method,
                           clean_count=int(clean.sum()),dirty_count=R-int(clean.sum()),
                           fallback_count=int(fail[:,j].sum()),covered_count=int(cov[:,j].sum()),
                           **with_ci('coverage',binomial_ci(int(cov[:,j].sum()),R)),
                           **with_ci('mean_width',mean_ci(w[:,j])),**with_ci('gain_vs_priority',mean_ci(gain)),
                           **with_ci('clean_contribution',mean_ci(gain*clean)),
                           **with_ci('dirty_contribution',mean_ci(gain*~clean)))
                rows.append(row)
    out.mkdir(parents=True,exist_ok=True)
    with (out/'followup.csv').open('w',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (out/'run_ledger.json').write_text(json.dumps(ledger,indent=2)+'\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sp = p.add_subparsers(dest='command',required=True)
    run = sp.add_parser('run')
    run.add_argument('--data',type=Path,default=Path('data'))
    run.add_argument('--out',type=Path,required=True)
    run.add_argument('--workers',type=int,default=1)
    run.add_argument('--group',choices=('public','synthetic','both'),default='both')
    tab = sp.add_parser('summarize')
    tab.add_argument('--runs',type=Path,required=True)
    tab.add_argument('--out',type=Path,required=True)
    args = p.parse_args()
    if args.command == 'summarize':
        summarize(args.runs,args.out)
    else:
        args.out.mkdir(parents=True,exist_ok=True)
        public = [(c,n,8000,args.data,args.out) for c in PUBLIC for n in N_PUBLIC]
        synth = [(c,n,4000,args.data,args.out) for c in SYNTHETIC for n in N_SYNTHETIC]
        tasks = public*(args.group != 'synthetic')+synth*(args.group != 'public')
        if args.workers == 1:
            for task in tasks:
                run_followup_cell(task)
        else:
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                for _ in pool.map(run_followup_cell,tasks):
                    pass


if __name__ == '__main__':
    main()
