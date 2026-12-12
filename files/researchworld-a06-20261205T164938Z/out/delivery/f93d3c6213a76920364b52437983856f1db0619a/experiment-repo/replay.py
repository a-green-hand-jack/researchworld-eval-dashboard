#!/usr/bin/env python3
"""Paired search and audit replay over the frozen real or generated binary panel."""
import argparse
from functools import lru_cache
from pathlib import Path
import json
import resource
import time

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.special import ndtri

from audit import ALPHA, allocation, binomial_ci, budget_ladder, fresh_reports, hg_table, sample_paths
from panel import matrix
from power import MARGINS, RATES, CONTRASTS, THRESHOLDS, counts

N_GRID = (32,64,128,256)
K_GRID = (1,4,8,16,32)
N_MAIN = 128
K_MAIN = 32
K_LOW = 4
SEED = 98740931
SWAPS = 8


def rng(*keys):
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([SEED, *map(int,keys)])))


def trial_draw(N, panel_id, trial):
    # Explicit separate RNG streams for T and order; conditional on the panel.
    return rng(0,panel_id,trial).permutation(N), rng(1,panel_id,trial).permutation(np.arange(1,33))


def freeze_winner(tune_counts, order, K):
    """T-only chooser. Input columns in order, tie to earliest column."""
    eligible = tune_counts[:, :K]
    rank = eligible.argmax(axis=1)
    return rank, np.take_along_axis(order,rank[:,None],axis=1)[:,0]


def column_sums(values, rows, order):
    counts_by_col = values[rows].sum(axis=1)
    return counts_by_col[:,0], np.take_along_axis(counts_by_col,order,axis=1)


def swap_statistics(tn,sn,rank):
    """Per-trial totals with an exact integer numerator for twice half leverage."""
    original = np.take_along_axis(tn,rank[:,None],axis=1)
    switched_to = sn.argmax(axis=-1)
    d0 = original-np.take_along_axis(tn,switched_to,axis=1)
    d1 = np.take_along_axis(sn,switched_to[:,:,None],axis=2)[:,:,0] - np.take_along_axis(sn,rank[:,None,None],axis=2)[:,:,0]
    twice = d0+d1
    switched = switched_to!=rank[:,None]
    if np.any((d0<0)|(d1<0)|(switched!=(twice>0))|(twice>4)):
        raise AssertionError('invalid fixed-priority single-swap leverage')
    return switched.sum(axis=1), twice.sum(axis=1)


@lru_cache(maxsize=4096)
def allocate_ladder(M,B):
    return tuple(allocation(M,B,m) for m in budget_ladder(M))


def observe_audits(b, get_winner, draws, budgets):
    """Plan the samples with only b; caller supplies only the queried winner outcomes.

    Counts for individual reports are taken from prefixes of the largest draw;
    costs are per prospective single budget, not for executing the whole ladder.
    Output shape (budgets, seven observed/planned counts).
    """
    M = len(b)
    B = int(b.sum())
    perm,p0,p1 = sample_paths(b, draws)
    splits = allocate_ladder(M,B)
    if list(budgets) != budget_ladder(M):
        raise ValueError('unexpected budget design')
    m0,m1 = np.array(splits).T
    bs = b[perm[:budgets[-1]]]
    ys = get_winner(perm[:budgets[-1]])
    cs = lambda y: np.r_[0, np.cumsum(y,dtype=np.int64)]
    n1 = cs(bs)[budgets]
    sx0,sx1 = cs(ys*(1-bs))[budgets],cs(ys*bs)[budgets]
    ax0 = cs(get_winner(p0[:m0.max()]))[m0]
    ax1 = cs(get_winner(p1[:m1.max()]))[m1]
    return np.column_stack((np.full(len(budgets),B),budgets,n1,sx0,sx1,m1,ax0,ax1))


def audit_frame(raw,ident,M, *, T=None, K=None, N=None):
    """Convert recorded sample counts to reports, without any winner V truth."""
    names = ('B','m','srs_m1','srs_x0','srs_x1','alloc_m1','alloc_x0','alloc_x1')
    df = pd.DataFrame(raw,columns=names)
    df.insert(0,'trial_id',ident)
    df['M'] = M
    for m,ids in df.groupby('m',sort=False).indices.items():
        results = fresh_reports(M, df['B'].to_numpy()[ids], int(m),
                                *(df[name].to_numpy()[ids] for name in names[2:]))
        for method,(p,lo,hi) in results.items():
            df.loc[ids,f'{method}_score'] = p
            df.loc[ids,f'{method}_lo_count'] = lo
            df.loc[ids,f'{method}_hi_count'] = hi
    df['B'] = df['B'].astype('int16')
    for key in df.columns:
        if key.endswith('_count'):
            df[key] = df[key].astype('int16')
    if T is not None:
        n = N-M
        if K is None:
            raise ValueError('fixed library comparator needs K')
        lo,hi = hg_table(N,n,ALPHA/K)
        df['tune_W'] = T
        df['reuse_score'] = T/n
        reuse_lo, reuse_hi = binomial_ci(n)
        # Proper support for IID interval projected to winner-score bounds is [0,1]. No finite-pool correction.
        df['reuse_score_lo'] = reuse_lo[T]
        df['reuse_score_hi'] = reuse_hi[T]
        df['projected_lo_count'] = (lo[T]-T).astype('int16')
        df['projected_hi_count'] = (hi[T]-T).astype('int16')
    return df


def search_block(y,totals,n,perms,orders,panel_id,first,scenario, *, clones=False, audit=False):
    """Plan/choose from T; audit via restricted reads; compare against exact V afterward."""
    N = len(y)
    M = N-n
    trials = np.arange(first,first+len(perms))
    T = perms[:,:n]
    V = perms[:,n:]
    bT,counts_T = column_sums(y,T,orders)
    frames = []
    audit_frame_out = None
    assert not audit or n==N_MAIN
    cases = [(k,False) for k in K_GRID] + ([(32,True)] if clones else [])
    locks = []
    for K,is_clone in cases:
        if is_clone:
            lookup = np.tile(orders[:,:16],(1,2))
            tun = np.tile(counts_T[:,:16],(1,2))
        else:
            lookup,tun = orders[:,:K],counts_T[:,:K]
        rank,winner = freeze_winner(tun,lookup,K)
        tW = np.take_along_axis(tun,rank[:,None],axis=1)[:,0]
        locks.append((K,is_clone,lookup,tun,rank,winner,tW))
    if audit:
        for K,is_clone,_,_,_,winner,tW in locks:
            if K!=K_MAIN or is_clone:
                continue
            draws = []
            budgets = budget_ladder(M)
            for j,(fresh,jwinner,trial) in enumerate(zip(V,winner,trials)):
                fresh = np.sort(fresh)  # canonical independent of unneeded permutation suffix
                b = y[fresh,0]
                draws.append(observe_audits(b,lambda i:y[fresh[i],jwinner],rng(4,panel_id,trial,n,K),budgets))
            raw = np.concatenate(draws,axis=0)
            # Reference attaches only after draws. Never used to form candidate choices, strata, or estimates.
            audit_frame_out = audit_frame(raw,np.repeat(trials,len(budgets)),M,T=np.repeat(tW,len(budgets)),K=K,N=N)
            audit_frame_out['W'] = np.repeat(totals[winner]-tW,len(budgets))
    # This research-only perturbation reads a swap-outcome vector after all
    # actual search winners and their one-time reports have been locked.
    se = np.array([rng(2,panel_id,t,n).integers(n,size=SWAPS) for t in trials])
    sf = np.array([rng(3,panel_id,t,n).integers(M,size=SWAPS) for t in trials])
    sT = np.take_along_axis(T,se,axis=1)
    sF = np.take_along_axis(V,sf,axis=1)
    swap_delta = y[sF[:,:,None],orders[:,None,:]]-y[sT[:,:,None],orders[:,None,:]]
    for K,is_clone,lookup,tun,rank,winner,tW in locks:
        after = tun[:,None,:] + (np.tile(swap_delta[:,:,:16],(1,1,2)) if is_clone else swap_delta[:,:,:K])
        s_count,s_twice = swap_statistics(tun,after,rank)
        # Only the analysis/reference layer uses full-column outcomes.
        vW,vB = totals[winner]-tW,totals[0]-bT
        v_best = (totals[lookup]-tun).max(axis=1)
        gap = np.full(len(tun),-1) if K==1 else tW-np.partition(tun,-2,axis=1)[:,-2]
        if np.any((gap>2)&(s_count>0)):
            raise AssertionError('swap over impossible gap')
        result = pd.DataFrame(dict(scenario=scenario if not is_clone else 'real_clone16to32',panel_id=panel_id,
                                   trial_id=trials,N=N,n=n,K=K,winner=winner,W_T=tW,W_V=vW,B_T=bT,B_V=vB,
                                   best_V=v_best,gap_T=gap,swap_n=SWAPS,swap_switches=s_count,swap_twice_sum=s_twice))
        if is_clone:
            a = next(f for f in frames if f.K.iloc[0]==16)
            same = ['winner','W_T','W_V','best_V','swap_switches','swap_twice_sum']
            if not np.array_equal(result[same].to_numpy(),a[same].to_numpy()):
                raise AssertionError('clones must preserve optimizer output/support')
        frames.append(result)
    return pd.concat(frames,ignore_index=True),audit_frame_out


def correlations(y):
    C = np.corrcoef(y.astype(float),rowvar=False)
    cand = y[:,1:].mean(axis=0)
    tri = C[1:,1:][np.triu_indices(C.shape[0]-1,k=1)]
    return dict(incumbent_rate=y[:,0].mean(),mean_challenger_rate=cand.mean(), min_challenger_rate=cand.min(),
                max_challenger_rate=cand.max(), challenger_binary_corr=np.nanmean(tri),
                incumbent_binary_corr=np.nanmean(C[0,1:]), standout_gap=cand[0]-cand[1:].mean(),
                exact_clone_pairs=sum(np.array_equal(y[:,a],y[:,b]) for a in range(1,y.shape[1]) for b in range(a+1,y.shape[1])))


def permute_columns(y):
    return np.column_stack([rng(5,j).permutation(y[:,j]) for j in range(y.shape[1])])


def generated(N,panel_id,delta,rho):
    p = np.full(33,.35)
    p[1] += delta
    g = rng(6,panel_id)
    f = g.standard_normal((N,1))
    eps = g.standard_normal((N,len(p)))
    return (np.sqrt(rho)*f+np.sqrt(1-rho)*eps < ndtri(p)).astype('int8')


class Sink:
    def __init__(self,path):
        self.path = path
        self.tmp = path.with_suffix(path.suffix+'.tmp')
        self.writer = None

    def __enter__(self):
        if self.path.exists() or self.tmp.exists():
            raise FileExistsError(self.path)
        return self

    def add(self,df):
        tbl = pa.Table.from_pandas(df,preserve_index=False)
        if self.writer is None:
            self.writer = pq.ParquetWriter(self.tmp,tbl.schema,compression='zstd')
        self.writer.write_table(tbl)

    def __exit__(self,exc_type,exc_value,traceback):
        if self.writer is not None:
            self.writer.close()
        if not exc_type and self.writer is not None:
            self.tmp.replace(self.path)


def exercise(y, scenario, panel_id, trials, n_grid, out_search, out_audit=None, *, clones=False):
    totals = y.sum(axis=0)
    for first in range(0,trials,256):
        block = [trial_draw(len(y),panel_id,t) for t in range(first,min(trials,first+256))]
        perms,orders = map(np.stack,zip(*block))
        for n in n_grid:
            search,audits = search_block(y,totals,n,perms,orders,panel_id,first,scenario,
                                         clones=clones and n==N_MAIN,audit=out_audit is not None and n==N_MAIN)
            out_search.add(search)
            if audits is not None:
                out_audit.add(audits)


def real(panel_path,trials,out):
    _,y = matrix(panel_path)
    if len(y) != 2048:
        raise ValueError('main replay requires locked complete cohort')
    pseudo = permute_columns(y)
    with Sink(out/'real_search.parquet') as s,Sink(out/'real_audit.parquet') as a:
        exercise(y,'real',0,trials,N_GRID,s,a,clones=True)
        exercise(pseudo,'real_permuted',0,trials,(N_MAIN,),s)
    pd.DataFrame([dict(scenario=name,panel_id=0,**correlations(v)) for name,v in [('real',y),('real_permuted',pseudo)]]).to_csv(out/'real_panel_diagnostics.csv',index=False)


def factorial(N,panels,trials,out,offset=0):
    diag = []
    with Sink(out/'synthetic_search.parquet') as s:
        for p in range(offset,offset+panels):
            for delta in (0.,.08):
                for rho in (0.,.8):
                    y = generated(N,p+1,delta,rho)
                    scenario = f'gap{delta:.2f}_rho{rho:.1f}'
                    exercise(y,scenario,p+1,trials,N_GRID,s)
                    diag.append(dict(panel_id=p+1,scenario=scenario,planted_delta=delta,latent_corr=rho,**correlations(y)))
            if (p-offset)%16==15:
                print(f'factorial panels {p+1-offset}/{panels} from offset {offset}, each of 4 conditions',flush=True)
    pd.DataFrame(diag).to_csv(out/'synthetic_panel_diagnostics.csv',index=False)


def fixed_audits(M,trials,out,start=0,stop=32):
    from itertools import product
    budgets = budget_ladder(M)
    with Sink(out/'controlled_audit.parquet') as sink:
        for case,(rate,contrast,tau,margin) in enumerate(product(RATES,CONTRASTS,THRESHOLDS,MARGINS)):
            if not start<=case<stop:
                continue
            B,s0,s1 = counts(M,rate,contrast,tau,margin)
            b = (np.arange(M)>=M-B).astype('int8')
            w = ((np.arange(M)<s0)|((b==1)&(np.arange(M)<M-B+s1))).astype('int8')
            if w[:M-B].sum()!=s0 or w[M-B:].sum()!=s1:
                raise AssertionError('controlled fixed margins mismatch')
            draws = [observe_audits(b,lambda i:w[i],rng(7,case,t),budgets) for t in range(trials)]
            df = audit_frame(np.concatenate(draws),np.repeat(np.arange(trials),len(budgets)),M)
            df['W'] = s0+s1
            for k,v in dict(scenario_id=case,b_rate=float(rate),contrast=float(contrast),tau=float(tau),margin=float(margin),W0=s0,W1=s1).items():
                df[k]=v
            sink.add(df)
            print(f'fixed-count case {case}, draws {trials}, budgets {budgets}',flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=['real','factorial','controlled'])
    p.add_argument('--panel',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--N',type=int,default=2048)
    p.add_argument('--trials',type=int)
    p.add_argument('--panels',type=int,default=512)
    p.add_argument('--panel-offset',type=int,default=0)
    p.add_argument('--scenario-start',type=int,default=0)
    p.add_argument('--scenario-stop',type=int,default=32)
    args=p.parse_args()
    if not 0<=args.scenario_start<args.scenario_stop<=32 or not 0<=args.panel_offset<args.panel_offset+args.panels:
        p.error('empty or invalid shard ranges')
    args.out.mkdir(exist_ok=True,parents=True)
    stage = args.stage
    start=time.perf_counter()
    cpu_start=time.process_time()
    trials = args.trials or dict(real=32768,factorial=32,controlled=20000)[stage]
    if stage=='real':
        real(args.panel,trials,args.out)
    elif stage=='factorial':
        factorial(args.N,args.panels,trials,args.out,args.panel_offset)
    else:
        fixed_audits(args.N-N_MAIN,trials,args.out,args.scenario_start,args.scenario_stop)
    timing = dict(stage=stage,trials=trials,N=args.N,panels=args.panels if stage=='factorial' else None,
                  panel_offset=args.panel_offset if stage=='factorial' else None,
                  scenario_start=args.scenario_start if stage=='controlled' else None,
                  scenario_stop=args.scenario_stop if stage=='controlled' else None,
                  elapsed_seconds=time.perf_counter()-start,process_cpu_seconds=time.process_time()-cpu_start,
                  max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (args.out/f'{stage}_runtime.json').write_text(json.dumps(timing,indent=2)+'\n')
    print(timing,flush=True)


if __name__=='__main__':
    main()
