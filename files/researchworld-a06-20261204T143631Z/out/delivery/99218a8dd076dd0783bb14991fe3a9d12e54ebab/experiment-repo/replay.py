#!/usr/bin/env python3
"""Paired finite-frame replays: tune -> lock -> allocate -> reports -> reveal."""
import argparse
import gzip
from functools import lru_cache
import json
from pathlib import Path
import time

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from threadpoolctl import threadpool_limits

from stats_core import (allocate, bbc_style, design_variance, exact_interval, feasible_budgets,
                        multiplier_crit, normal_interval, shrink)

REAL = 'mmlu_pro_qwen'
PRIMARY_SEED = 358091025
GRID_SEED = 447523821
ORDERS_SEED = 9752248
HALF_SEEDS = {'half_a': 382165409, 'half_b': 382165410}
TUNE_GRID = (2,4,8,16,32)
K_GRID = (1,4,8,16,32)


def replay_seeds(master,n):
    return np.random.default_rng(master).integers(0,2**63-1,size=n,dtype=np.int64)


class Writer:
    def __init__(self, path):
        self.path, self.buffer, self.out = path, [], None

    def write(self, rows):
        self.buffer.extend(rows)
        if len(self.buffer) >= 4096:
            self.flush()

    def flush(self):
        if self.buffer:
            if self.out is None:
                table = pa.Table.from_pylist(self.buffer)
                self.out = pq.ParquetWriter(self.path,table.schema,compression='zstd')
            else:
                table = pa.Table.from_pylist(self.buffer,schema=self.out.schema)
            self.out.write_table(table)
            self.buffer.clear()

    def close(self):
        self.flush()
        if self.out:
            self.out.close()


def load_frame(path):
    raw = gzip.open if str(path).endswith('.gz') else open
    with raw(path,'rt') as f:
        rows = sorted(map(json.loads,f),key=lambda r:r['panel_i'])
    assert [r['panel_i'] for r in rows] == list(range(len(rows)))
    assert len({(r['category'],r['question_id']) for r in rows}) == len(rows)
    categories = sorted(set(r['category'] for r in rows))
    counts = [sum(r['category']==h for r in rows) for h in categories]
    assert len(categories) == 14 and len(set(counts)) == 1
    columns = rows[0]['candidate_ids']
    assert columns[0] == 0 and sorted(set(columns)) == columns
    assert all(r['candidate_ids'] == columns and len(r['completions'])==len(columns) for r in rows)
    scores = np.array([[c['pred']==r['answer'] and not c['malformed'] for c in r['completions']]
                       for r in rows],dtype=np.int8)
    return scores.reshape((len(categories),counts[0],len(columns))),np.asarray(columns),categories


def fraction_gt(numerator,denominator,delta_pp=1):
    return 100*numerator>delta_pp*denominator


def transfer(tune_sums, ref_sums, j, n, N, ids):
    """Compute point targets using (integer) numerators of macro means."""
    a,b = int(tune_sums[j]),int(ref_sums[j])
    td,rd = int(tune_sums[j]-tune_sums[0]), int(ref_sums[j]-ref_sums[0])
    return dict(winner=int(ids[j]),default_lock=j==0, tune_acc=a/n,fresh_acc=b/N,
                tune_uplift=td/n,fresh_uplift=rd/N, acc_error=a/n-b/N,uplift_error=td/n-rd/N,
                tune_uplift_num=td,tune_uplift_den=n,fresh_uplift_num=rd,fresh_uplift_den=N,
                tune_gt1=fraction_gt(td,n),fresh_gt1=fraction_gt(rd,N),
                tune_gt0=td>0,fresh_gt0=rd>0,
                fresh_best_acc=float(ref_sums.max()/N),regret=float((ref_sums.max()-b)/N))


@lru_cache(maxsize=32)
def proportional(H,N,m):
    return allocate(np.ones(H),np.full(H,1/H),np.full(H,N),m)


def allocations(tune, j, w, R, budgets):
    contrasts = tune-tune[:,:,:1]
    v = contrasts.var(axis=1,ddof=1)
    n = tune.shape[1]
    sd = shrink(v[:,j],n)
    pool = shrink(v[:,1:].mean(axis=1),n) if tune.shape[2]>1 else sd
    return {(m,method):arr for m in budgets for method,arr in [
                ('proportional',proportional(len(w),int(R[0]),m)),
                ('learned',allocate(sd,w,R,m)),('pooled',allocate(pool,w,R,m))]}


def sample_moments(y, x, m):
    mask = np.arange(y.shape[1])[None,:] < m[:,None]
    wins = np.sum((x==1)&mask,axis=1)
    losses = np.sum((x==-1)&mask,axis=1)
    correct = np.sum(y*mask,axis=1)
    return correct,wins,losses


def counts_variance(correct,wins,losses,m):
    acc = correct/m
    upl = (wins-losses)/m
    adj = np.divide(m,m-1,out=np.zeros_like(m,dtype=float),where=m>1)
    return acc,upl,np.maximum(0,acc*(1-acc))*adj,np.maximum(0,(wins+losses)/m-upl**2)*adj


def tune_reports(tune,j,w,N,R,rng,multipliers):
    H,n,K = tune.shape
    nh = np.full(H,n)
    coeff = w**2*(1/nh+1/R)
    uplift = tune-tune[:,:,:1]
    sample = (tune,uplift)
    normal_draws = rng.standard_normal((multipliers,K))
    out = []
    for X,endpoint in zip(sample,('accuracy','uplift')):
        paired = endpoint=='uplift'
        s = paired and j==0
        data = X[:,:,j]
        est = float(w@data.mean(axis=1))
        v = float(coeff@data.var(axis=1,ddof=1))
        for interval in ('wald','max_t','exact'):
            if s:
                bounds = (0.,0.,0.)
            elif interval=='wald':
                bounds = normal_interval(est,v,paired)
            elif interval=='max_t':
                Z = X[:,:,1:] if paired else X
                crit = multiplier_crit(Z-Z.mean(axis=1,keepdims=True),coeff,normal_draws)
                bounds = normal_interval(est,v,paired,crit)
            else:
                wins = (data==1).sum(axis=1)
                losses = (data==-1).sum(axis=1) if paired else None
                bounds = exact_interval(wins,losses,nh,N,w,complement=True,candidates=K-int(paired))
            out.append(('tune',interval,endpoint,0,est,v,bounds))
    return out


def audit_reports(y,x, m_h, w, R, structural, m, method):
    correct,wins,losses = sample_moments(y,x,m_h)
    acc,upl,sv_acc,sv_upl = counts_variance(correct,wins,losses,m_h)
    coeff = w*w*(1/m_h-1/R)
    census = np.array_equal(m_h,R)
    out = []
    for endpoint, means, sv, c, l in [('accuracy',acc,sv_acc,correct,None),
                                      ('uplift',upl,sv_upl,wins,losses)]:
        paired = endpoint=='uplift'
        est,v = float(w@means),float(coeff@sv)
        e = (0.,0.,0.) if paired and structural else exact_interval(c,l,m_h,R,w)
        a = normal_interval(est,v,paired,structural=paired and structural,census=census)
        out.extend((method,interval,endpoint,m,est,v,bounds) for interval,bounds in [('wald',a),('exact',e)])
    return out


def trial(frame, ids, case, i, seed, n, budgets, multipliers=2048, bbc=False):
    H,N,K = frame.shape
    h = np.arange(H)[:,None]
    nh,NH,R = np.full(H,n),np.full(H,N),np.full(H,N-n)
    w = np.full(H,1/H)
    rng = np.random.default_rng(seed)
    perm = rng.permuted(np.broadcast_to(np.arange(N),(H,N)),axis=1)
    # Only these tuning outcomes enter the selection and allocations.
    t = frame[h,perm[:,:n],:]
    t_sums = t.sum(axis=(0,1))
    j = int(np.argmax(t_sums))
    base = dict(panel=case,replay=i,seed=int(seed),n=H*n,k=K)
    schedules = allocations(t,j,w,R,budgets)
    reports = tune_reports(t,j,w,NH,R,rng,multipliers)
    bbcrow = None
    if bbc:
        draw = bbc_style(t,rng)
        bbcrow = {**base,**draw,'winner':int(ids[j])}
    if schedules:
        widest = np.max(list(schedules.values()),axis=0)
        width = int(widest.max())
        # Load only the union of the audited rows, padding using the first audit row.
        rank = np.arange(width)[None,:]
        positions = n+np.where(rank<widest[:,None],rank,0)
        aidx = perm[h,positions]
        y = frame[h,aidx,j]
        x = y-frame[h,aidx,0]
        for (m,method), quota in schedules.items():
            reports.extend(audit_reports(y,x,quota,w,R,j==0,m,method))
    # Reference starts here, after all reports (including both interval families) freeze.
    ref = frame[h,perm[:,n:],:]
    ref_sums = ref.sum(axis=(0,1))
    row = {**base,**transfer(t_sums,ref_sums,j,int(nh.sum()),int(R.sum()),ids),
           'tune_indices':perm[:,:n].ravel().tolist()}
    ry,rx = ref[:,:,j],ref[:,:,j]-ref[:,:,0]
    acc_v,upl_v = ry.var(axis=1,ddof=1),rx.var(axis=1,ddof=1)
    row['ref_disagreement'] = float(np.abs(rx).mean())
    row['tune_disagreement'] = float(np.abs(t[:,:,j]-t[:,:,0]).mean())
    row['ref_disagreement_by_subject'] = np.abs(rx).mean(axis=1).tolist()
    row['ref_uplift_by_subject'] = rx.mean(axis=1).tolist()
    row['ref_uplift_var_by_subject'] = upl_v.tolist()
    row['tune_uplift_var_by_subject'] = (t[:,:,j]-t[:,:,0]).var(axis=1,ddof=1).tolist()
    row['ref_acc_var_by_subject'] = acc_v.tolist()
    allocrows = []
    for m in budgets:
        oracle = allocate(np.sqrt(upl_v),w,R,m)
        opt = design_variance(upl_v,oracle,R,w)
        prop = design_variance(upl_v,schedules[m,'proportional'],R,w)
        Hm = prop-opt
        for method in ('proportional','learned','pooled','oracle'):
            quota = oracle if method=='oracle' else schedules[m,method]
            av = design_variance(acc_v,quota,R,w)
            v = design_variance(upl_v,quota,R,w)
            assert Hm >= -1e-14 and v-opt >= -1e-14
            allocrows.append(dict(**base,m=m,method=method,winner=int(ids[j]),default_lock=j==0,
                                  allocation=quota.tolist(),uplift_variance=v,accuracy_variance=av,
                                  oracle_variance=opt,prop_variance=prop,headroom=Hm,
                                  allocation_error=v-opt,saving=prop-v))
    reportrows = [dict(**base,winner=int(ids[j]),default_lock=j==0,m=m,method=method,interval=interval,
                       endpoint=endpoint,estimate=est,variance_hat=v,lo95=b[0],hi95=b[1],lower95=b[2],
                       truth=row['fresh_acc' if endpoint=='accuracy' else 'fresh_uplift'],
                       fresh_uplift=row['fresh_uplift'],fresh_gt1=row['fresh_gt1'],fresh_gt0=row['fresh_gt0'])
                  for method,interval,endpoint,m,est,v,b in reports]
    return row,allocrows,reportrows,bbcrow


def run_primary(frame, ids, case, out, master, reps, n, frontier, shards=1, shard=0,
                multipliers=2048, bbc_limit=0, allnull=False):
    H,N,_ = frame.shape
    budgets = feasible_budgets(np.full(H,N-n),frontier)
    out.mkdir(parents=True,exist_ok=True)
    files = [Writer(out/f'{case}_{x}_{shard:02d}.parquet') for x in ('transfer','allocations','reports','bbc')]
    t0 = time.monotonic()
    seeds = replay_seeds(master,reps)
    for ri,i in enumerate(range(shard,reps,shards)):
        row,a,r,b = trial(frame,ids,case,i,seeds[i],n,budgets,multipliers,i<bbc_limit)
        if allnull:
            assert row['fresh_uplift_num'] <= 0
        files[0].write([row]); files[1].write(a); files[2].write(r)
        if b is not None:
            files[3].write([b])
        if (ri+1)%512==0:
            print(f'{case} shard {shard}/{shards}: {ri+1} replays in {time.monotonic()-t0:.1f}s',flush=True)
    for writer in files:
        writer.close()
    print(f'{case} shard {shard}/{shards} finished in {time.monotonic()-t0:.1f}s; m={budgets}',flush=True)


def real_grid(frame, ids, case, out, reps, nvalues=TUNE_GRID):
    H,N,K = frame.shape
    h = np.arange(H)[:,None]
    orders_rng = np.random.default_rng(ORDERS_SEED)
    orders = [np.r_[0,orders_rng.permutation(np.arange(1,K))] for _ in range(4)]
    pools = [(j,ki,np.sort(o[:ki])) for j,o in enumerate(orders) for ki in K_GRID if ki<=K
             and (j==0 or ki not in (1,K))]
    out.mkdir(parents=True,exist_ok=True)
    (out/'real_library_orders.json').write_text(json.dumps([ids[o].tolist() for o in orders],indent=2)+'\n')
    writer = Writer(out/'real_grid.parquet')
    for i,seed in enumerate(replay_seeds(GRID_SEED,reps)):
        rng=np.random.default_rng(seed)
        perm=rng.permuted(np.broadcast_to(np.arange(N),(H,N)),axis=1)
        for n in sorted(set(nvalues)):
            if n>=N:
                continue
            tune=frame[h,perm[:,:n]].sum(axis=(0,1))
            # Freeze all winners at this tuning size before complement evaluation.
            ls = [(j,k,p,int(p[np.argmax(tune[p])]),'regular') for j,k,p in pools]
            ls.append((0,32,np.array([0]),0,'duplicate_default'))
            ref=frame[h,perm[:,n:]].sum(axis=(0,1))
            for order,k,p,j,control in ls:
                row = transfer(tune,ref,j,H*n,H*(N-n),ids)
                row['fresh_best_acc'] = float(ref[p].max()/(H*(N-n)))
                row['regret'] = row['fresh_best_acc'] - row['fresh_acc']
                writer.write([dict(panel=case,replay=i,seed=int(seed),n=H*n,k=k,order=order,control=control,**row)])
    writer.close()
    write_library_diagnostics(frame,ids,out)


def write_library_diagnostics(frame,ids,out):
    H,N,K=frame.shape
    flat=frame.reshape((-1,K)).astype(float)
    totals=flat.sum(axis=0).astype(int)
    means=totals/len(flat)
    disj=means[:,None]+means[None,:]-2*(flat.T@flat)/len(flat)
    # Winner maximizes tuning score including default => tuning uplift numerator >=0.
    # Therefore the winner's complement advantage in counts is no larger than the
    # best full-frame advantage in counts. The upper bound need not be attained.
    den=H*(N-8)
    cap=int(totals.max()-totals[0])
    data={"candidate_ids":ids.tolist(),"accuracy_by_candidate":means.tolist(),
          "paired_disagreement":np.clip(disj,0,1).tolist(),"subject_candidate_accuracy":frame.mean(axis=1).tolist(),
          "full_frame_correct_by_candidate":totals.tolist(),"best_full_frame_candidate":int(ids[totals.argmax()]),
          "primary_lock_complement_uplift_upper_bound":{"numerator":cap,"denominator":den,
              "fraction":cap/den,"rules_out_strict_plus_1pp":100*cap<=den}}
    (out/'real_library_diagnostics.json').write_text(json.dumps(data,indent=2)+'\n')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('predictions',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('task',choices=('primary','grid','half_a','half_b'))
    p.add_argument('--reps',type=int)
    p.add_argument('--shards',type=int,default=1)
    p.add_argument('--shard',type=int,default=0)
    a=p.parse_args()
    frame,ids,_=load_frame(a.predictions)
    with threadpool_limits(limits=1):
        if a.task=='primary':
            run_primary(frame,ids,REAL,a.out,PRIMARY_SEED,a.reps or 20_000,8,(224,896,1792),
                        a.shards,a.shard,bbc_limit=2048)
        elif a.task=='grid':
            real_grid(frame,ids,REAL,a.out,a.reps or 4096)
        else:
            cut=frame.shape[1]//2
            subframe=frame[:,:cut] if a.task=='half_a' else frame[:,cut:]
            run_primary(subframe,ids,f'{REAL}_{a.task}',a.out,HALF_SEEDS[a.task],a.reps or 8192,
                        8,(224,896,1792),a.shards,a.shard)


if __name__=='__main__':
    main()
