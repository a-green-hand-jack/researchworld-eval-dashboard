"""Separate exact-k random corruption and sampling-bootstrap analyses."""
import argparse
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.stats import beta, t
from bt import Schedule, baseline
from ingest import MT, arena
from common import integer_budgets, write_json
from fetch_data import verify
from intervals import down, up

SEED=372781
RANDOM_KEYS={'arena':31,'mt_common_human':52,'mt_common_gpt':52}
SIGN_LEGEND={'positive':1,'negative':-1,'tie':0,'unknown':2}


def tails(definite,possible,draws):
    """Pointwise exact binomial confidence envelope; ambiguity increases the span."""
    lo = 0. if definite==0 else float(beta.ppf(.025,definite,draws-definite+1))
    hi = 1. if possible==draws else float(beta.ppf(.95 if possible==0 else .975,possible+1,draws-possible))
    return {'definite':int(definite),'possible':int(possible),'draws':draws,
            'p_lo':float(definite/draws),'p_hi':float(possible/draws),'mc_lo':lo,'mc_hi':hi}


def mean_band(x,y,minimum=0.):
    n=len(x)
    a,b=float(x.mean()),float(y.mean())
    se_a=float(x.std(ddof=1)/np.sqrt(n)) if n>1 else None
    se_b=float(y.std(ddof=1)/np.sqrt(n)) if n>1 else None
    z=float(t.ppf(.975,n-1)) if n>1 else None
    radius=(1-minimum)*np.sqrt(np.log(40)/(2*n))
    return dict(mean_lo=a,mean_hi=b,mc_se_lo=se_a,mc_se_hi=se_b,
                mc_lo=max(minimum,a-z*se_a) if n>1 else None,mc_hi=min(1.,b+z*se_b) if n>1 else None,
                hoeffding_lo=max(minimum,a-radius),hoeffding_hi=min(1.,b+radius))


def random_alloc(sc,k,rng):
    cap=sc.counts[:,[0,2]].ravel()
    if sc.view.name=='arena':
        return rng.multivariate_hypergeometric(cap,k).reshape(-1,2)
    ids=rng.permutation(len(sc.view.y))
    ids=ids[sc.view.y[ids]!=0][:k]
    return np.bincount(sc.eidx[ids]*2+(sc.view.y[ids]>0),minlength=2*sc.E).reshape(-1,2)


def bootstrap_counts(sc,mode,rng):
    if mode=='row':
        n=sc.counts.sum()
        return rng.multinomial(n,sc.counts.ravel()/n).reshape(sc.counts.shape)
    if mode=='stratified':
        n=sc.graph.n
        neg=rng.binomial(n,sc.counts[:,0]/n)
        den=n-sc.counts[:,0]
        pos=rng.binomial(n-neg,np.divide(sc.counts[:,2],den,out=np.zeros_like(den,dtype=float),where=den!=0))
        return np.column_stack((neg,n-neg-pos,pos))
    if mode=='question':
        _,idx=np.unique(sc.view.question,return_inverse=True)
        q=idx.max()+1
        num=rng.multinomial(q,np.full(q,1/q))
        return np.bincount(sc.group,num[idx],minlength=sc.E*3).reshape(-1,3).astype(int)
    raise ValueError(mode)


def run(view,mode,n,root):
    clock=perf_counter()
    sc=Schedule(view)
    f=sc.graph.fit(sc.s2)
    pairs,_=baseline(sc,f)
    base=sc.signs(f,sc.s2)
    strict=(base==1)|(base==-1)
    include=[p for p in pairs if p['families']]
    N=len(view.y)
    positive=int((view.y!=0).sum())
    cuts=integer_budgets(N)
    records,global_rows=[],[]
    root.mkdir(parents=True,exist_ok=True)
    ks=cuts[1:] if mode=='random' else [-1]
    for k in ks:
        if k>positive:
            global_rows.append(dict(k=k,status='unattainable',draws=0))
            continue
        arm={'random':0,'row':1,'stratified':2,'question':3}[mode]
        ss=[SEED,RANDOM_KEYS[view.name],arm,k+1]
        rng=np.random.default_rng(np.random.SeedSequence(ss))
        xs=np.empty((n,sc.graph.m))
        errs=np.empty(n)
        signs=np.empty((n,len(sc.i)),dtype=np.int8)
        iterations=np.empty(n,dtype=np.int16)
        raw=np.empty((n,sc.E,2 if mode=='random' else 3),dtype=np.int32)
        for d in range(n):
            if mode=='random':
                al=random_alloc(sc,k,rng)
                s2=sc.s2+2*sc.graph.reduce(al[:,0]-al[:,1])
                f1=sc.graph.fit(s2,f.x)
                z=sc.signs(f1,s2)
                raw[d]=al
            else:
                counts=bootstrap_counts(sc,mode,rng)
                g,s2,w=sc.reweighted(counts)
                f1=g.fit(s2,f.x)
                z=sc.signs(f1,s2,w)
                raw[d]=counts
            xs[d],errs[d],signs[d],iterations[d]=f1.x,f1.error,z,f1.iterations
        # NPZ stores all input allocations by unique edge, not raw conversations.
        dest=root/f'{view.name}_{mode}_{k}.npz'
        np.savez_compressed(dest, scores=xs, gap_errors=errs, signs=signs, fit_iterations=iterations,
                            counts=raw, pair_i=sc.i,pair_j=sc.j,edge_i=sc.graph.i,edge_j=sc.graph.j,seed=ss)
        if mode=='random':
            oriented=signs.copy()
            oriented[:,base==-1]=np.where(signs[:,base==-1]==2,2,-signs[:,base==-1])
            loss=(oriented==-1)|(oriented==0)
            reverse=oriented==-1
            unknown=signs==2
            g_loss=mean_band(loss[:,strict].mean(axis=1),(loss|unknown)[:,strict].mean(axis=1))
            g_reversal=mean_band(reverse[:,strict].mean(axis=1),(reverse|unknown)[:,strict].mean(axis=1))
            global_rows.append(dict(k=k,status='ok',draws=n,N=N,eligible=positive,strict_pairs=int(strict.sum()),
                                    unresolved_signs=int(unknown[:,strict].sum()),ties=int(((oriented==0)&strict).sum()),
                                    max_gap_error=float(errs.max()), file=dest.name,loss=g_loss,reversal=g_reversal))
            for p in include:
                q=p['pair']
                if strict[q]:
                    records.append(dict(pair=q,k=k,N=N,eligible=positive,loss=tails(loss[:,q].sum(),(loss[:,q]|unknown[:,q]).sum(),n),
                                        reversal=tails(reverse[:,q].sum(),(reverse[:,q]|unknown[:,q]).sum(),n),
                                        ties=int((oriented[:,q]==0).sum()), unknown=int(unknown[:,q].sum())))
        else:
            global_rows.append(dict(k=None,status='ok',draws=n,max_gap_error=float(errs.max()),file=dest.name,
                                    unresolved_signs=int((signs==2).sum()),ties=int((signs==0).sum())))
            for p in include:
                gap=xs[:,p['i']]-xs[:,p['j']]
                q=p['pair']
                angle=-1 if base[q]==-1 else 1
                report=np.quantile(gap,[.025,.5,.975])
                outer=[np.quantile(down(down(gap)-errs),.025),np.quantile(up(up(gap)+errs),.975)]
                good=(signs[:,q]==angle)
                indet=signs[:,q]==2
                records.append(dict(pair=q,N=N,draws=n,lo=report[0],median=report[1],hi=report[2],
                                    verified_outer_lo=outer[0],verified_outer_hi=outer[1],
                                    positive=int(good.sum()),unknown=int(indet.sum()),ties=int((signs[:,q]==0).sum())))
    if mode=='random':
        # Budget zero is the verified baseline, not an MC experiment.
        global_rows.insert(0,dict(k=0,status='baseline',draws=0,N=N,eligible=positive,strict_pairs=int(strict.sum())))
    payload=dict(view=view.name,mode=mode,N=N,eligible=positive,ridge=sc.graph.lam,pairs=records,global_rows=global_rows,
                 wall_seconds=perf_counter()-clock,sign_legend=SIGN_LEGEND)
    write_json(root/f'{view.name}_{mode}.json',payload)
    print(view.name,mode,f'{payload["wall_seconds"]:.2f}s',flush=True)


def paired_random(root,data):
    h='mt_common_human'; g='mt_common_gpt'
    import json
    he=json.loads((root/f'{h}_random.json').read_text()); ge=json.loads((root/f'{g}_random.json').read_text())
    def get(v,k):
        with np.load(root/f'{v}_random_{k}.npz') as x: return x['signs']
    mt=MT(data)
    ss=[Schedule(v) for v in mt.matched()]
    labels=[s.signs(s.graph.fit(s.s2),s.s2) for s in ss]
    strict=np.isin(labels[0],[-1,1])&np.isin(labels[1],[-1,1]); conc=strict&(labels[0]==labels[1])
    out=[]
    for row in he['global_rows']:
        k=row['k']
        if row['status']!='ok' or not any(r['k']==k and r['status']=='ok' for r in ge['global_rows']): continue
        zs=[get(h,k),get(g,k)]
        mins=[(z!=2)&(z!=l) for z,l in zip(zs,labels)]
        maxs=[m|(z==2) for z,m in zip(zs,mins)]
        a=mins[0].astype(float)-maxs[1]; b=maxs[0].astype(float)-mins[1]
        for name,mask in [('both_strict',strict),('concordant',conc)]:
            if mask.any():
                out.append(dict(k=k,family=name,n_pairs=int(mask.sum()),draws=len(a),**mean_band(a[:,mask].mean(axis=1),b[:,mask].mean(axis=1),minimum=-1.)))
    write_json(root/'mt_paired_random.json',out)


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--data',default='data'); p.add_argument('--out',type=Path,default=Path('work/resample'))
    p.add_argument('--draws',type=int,default=1000)
    p.add_argument('--task',required=True,choices=['arena-random','arena-row','arena-stratified','mt-random','mt-question'])
    args=p.parse_args(); verify(args.data)
    source,mode=args.task.split('-')
    for v in (arena(args.data)[0],) if source=='arena' else MT(args.data).matched():
        run(v,mode,args.draws,args.out)
    if args.task=='mt-random': paired_random(args.out,args.data)
