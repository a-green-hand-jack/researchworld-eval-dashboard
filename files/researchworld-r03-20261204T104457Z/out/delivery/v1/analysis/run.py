"""Run one preregistered matrix replay; outputs are complete per-case arrays and audits."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
import pandas as pd

from panels import (Gaussian, average_columns, central_path, fold_in, gain_cells, pooled_path,
                    soft_factor_fit, target_indices, transfer_path)
from splits import (MTEB_BUDGET,MTEB_CONTROL,OLL_BUDGET,OLL_CONTROL,RANDOM_PANELS,SEEDS,
                    make_folds,matched_train,task_rotations)


def load(work,cohort):
    label=cohort.split('_')[0]
    m=pd.read_parquet(work/f'{label}_scores.parquet')
    info=pd.read_parquet(work/f'{label}_cohort.parquet').set_index('row').loc[m.index].copy()
    kinds=json.loads((work/f'{label}_kinds.json').read_text())
    if cohort.endswith('_version118'):
        v=pd.read_parquet(work/'mteb_cell_versions.parquet').loc[m.index,m.columns]
        m=m.mask(v.ne('1.18.0'))
        m=m.loc[m.notna().sum(axis=1)>=8]
    if cohort.endswith('_documented'):
        m=m.loc[info.status.eq('documented')]
    if cohort.endswith('_broader'):
        info['split_group']=info.broad_family
    else:
        info['split_group']=info.family
    info=info.loc[m.index].reset_index()
    return label,m.to_numpy(),info,list(m.columns),kinds


def inner_fits(x,groups,seed):
    f=make_folds(groups,4,seed)
    tr={key:[matched_train(fold,i,seed) for i in range(4)] for key,fold in f.items()}
    return f,tr,{key:[(np.flatnonzero(fold==i),Gaussian.fit(x[tr[key][i]])) for i in range(4)] for key,fold in f.items()}


def mse_mae_group(delta,groups):
    ids=np.unique(groups,return_inverse=True)[1]
    keep=np.isfinite(delta)
    n=np.bincount(ids[keep],minlength=ids.max()+1)
    return np.divide(np.bincount(ids[keep],weights=delta[keep],minlength=len(n)),n,
                     out=np.full(len(n),np.nan),where=n>0)


def random_paths(candidates,seed,rotation,mode):
    rng=np.random.default_rng(np.random.SeedSequence([44129,seed,rotation+1,mode]))
    return [rng.permutation(candidates).tolist() for _ in range(RANDOM_PANELS)]


def tune_decoder(x,family,folds,tr,rot,primary,seed):
    """History-only validation, at random virtual probes on the common endpoints.

    Tuning reuse is safe here: these random panels are independent of labels,
    and none of the outer rows or their reporting masks enter this function.
    """
    d=x.shape[1]
    ranks=sorted({min(d-1,r) for r in (1,2,4,8,16)})
    grid=list(product(ranks,(0.0,.06,.20),(.01,.10,1.0)))
    err=np.zeros((len(grid),len(x)))
    count=np.zeros(len(x))
    # Nested, mask-oblivious tuning over k=1, endpoint, and twice endpoint if distinct feasible.
    # Two nested panels per rotation; same four family validation folds for all settings.
    rng=np.random.default_rng(np.random.SeedSequence([426005,seed]))
    val=[]
    for a,t in rot:
        ks=sorted({1,primary,min(len(a),2*primary)})
        for _ in range(2):
            pp=rng.permutation(a).tolist()
            val.extend((pp[:k],t) for k in ks)
    trace=[]
    for fo in range(4):
        test=np.flatnonzero(folds==fo)
        xval=x[test]
        for _,t in val:
            count[test]+=np.isfinite(xval[:,t]).sum(axis=1)
        cache={}
        for g,(rank,penalty,noise) in enumerate(grid):
            if (rank,penalty) not in cache:
                cache[rank,penalty]=soft_factor_fit(x[tr[fo]],rank,penalty)
                it,rel=cache[rank,penalty][2]
                trace.append([fo,rank,penalty,it,rel])
            mu,v,_=cache[rank,penalty]
            dec=fold_in(mu,v,noise)
            for panel,t in val:
                yhat=dec.predict(xval,panel)[:,t]
                err[g,test]+=np.nansum(np.abs(yhat-xval[:,t]),axis=1)
    assert (count>0).all()
    score=np.array([np.nanmean(mse_mae_group(e/count,family)) for e in err])
    best=[np.argmin(score),np.argmin(score[:9])]
    res=[]
    for idx in best:
        rank,shrink,noise=grid[idx]
        mu,v,info=soft_factor_fit(x,rank,shrink)
        res.append(fold_in(mu,v,noise))
        trace.append(['outer',rank,shrink,*info])
    return res,dict(grid=[list(g) for g in grid],family_mae=score.tolist(),picked=[int(i) for i in best],convergence=trace)


class Bundle:
    def __init__(self,path,test,ntrain,sibs,doc_sibs,support,inner_ids,seed,regime,fold):
        self.path=path
        self.arr={'test':test,'support':support,'siblings':sibs,'documented_siblings':doc_sibs,**inner_ids}
        self.meta=dict(seed=seed,regime=regime,fold=fold,n_train=ntrain,records=[],gain=[],selector=[])

    def pred(self,dec,x,mode,rotation,method,repeat,panel,target,k,q=None):
        name=f'p{len(self.meta["records"])}'
        q=x if q is None else q
        p=dec.predict(q,panel)[:,target] if not isinstance(dec,np.ndarray) else np.broadcast_to(dec[target],(len(q),len(target)))
        actual=np.isfinite(q[:,panel]).sum(axis=1)
        mask=np.nonzero(np.isfinite(q[:,panel]))
        self.arr[name]=p.astype(np.float32)
        if q is not x:
            self.arr[name+'_available']=np.isfinite(q[:,panel])
        self.meta['records'].append(dict(name=name,mode=mode,rotation=rotation,method=method,repeat=repeat,k=k,
                panel=list(map(int,panel)),target=list(map(int,target)),returned_total=int(actual.sum()),
                zero_returns=int((actual==0).sum()),distinct_return_masks=int(len(np.unique(np.isfinite(q[:,panel]),axis=0)))))
        assert (actual<=k).all() and len(mask[0])==actual.sum()

    def gain(self,dec,x,rotation,panel,target):
        for k,j in enumerate(panel):
            rr,vals=gain_cells(dec,x,panel[:k],j,target)
            name=f'g{len(self.meta["gain"])}'
            self.arr[name+'_rows']=rr
            self.arr.update({name+'_'+metric:v for metric,v in vals.items()})
            self.meta['gain'].append(dict(name=name,k=k+1,rotation=rotation,query=int(j),panel=list(map(int,panel[:k+1])),target=target.tolist()))

    def write(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(self.path.with_suffix('.npz'),**self.arr)
        self.path.with_suffix('.json').write_text(json.dumps(self.meta,sort_keys=True,separators=(',',':'))+'\n')


def scope_methods(cohort):
    return 'main' if cohort in ('mteb','oll') else 'sensitivity'


def one_fit(args):
    work,cohort,out,seed,regime,fold,test,tr=args
    tt=perf_counter()
    label,x,info,task,kinds=load(work,cohort)
    exact=scope_methods(cohort)=='main'
    a=info.split_group.to_numpy()
    family=info.family.to_numpy()
    doc=info.documented_group.to_numpy()
    assert len(np.intersect1d(tr,test))==0
    if regime=='blocked':
        assert not set(a[tr])&set(a[test])
    z=x[tr]
    y=x[test]
    d=x.shape[1]
    dec=Gaussian.fit(z)
    sibs=np.array([np.sum(family[tr]==family[j]) for j in test])
    doc_sibs=np.array([np.sum(doc[tr]==doc[j]) if doc[j] else 0 for j in test])
    out=out/f'{cohort}'/str(seed)/regime/f'f{fold}'
    rot=task_rotations(task,kinds,label)
    primary=4 if label=='mteb' else 2
    control=MTEB_CONTROL if label=='mteb' else OLL_CONTROL
    budget=MTEB_BUDGET if label=='mteb' else OLL_BUDGET
    inners, inner_tr, decs = inner_fits(z,a[tr],seed+50*fold+26401) if regime=='blocked' else ({},{},{})
    bundle=Bundle(out,test,len(tr),sibs,doc_sibs,dec.support,{key:idx for key,idx in inners.items()},seed,regime,fold)
    bundle.meta.update(cohort=cohort, task=task, train=tr.tolist(),inner_train={key:[idx.tolist() for idx in seq] for key,seq in inner_tr.items()})
    lowrank=rankone=None
    if regime=='blocked' and exact:
        (lowrank,rankone),trace=tune_decoder(z,family[tr],inners['blocked'],inner_tr['blocked'],rot,primary,seed+fold)
        bundle.meta['decoder_cv']=trace
    model_time=perf_counter()-tt
    for mode,r,a_tasks,t in [('common',i,a_,t_) for i,(a_,t_) in enumerate(rot)]+([('operational',-1,np.arange(d),None)] if regime=='blocked' and exact else []):
        kk=control if mode=='common' else budget
        if not exact:
            kk=(0,primary)
        a_tasks=a_tasks.tolist()
        kmax=max(kk)
        assert kmax<=len(a_tasks)
        pooled=pooled_path(dec.cov,a_tasks,t,kmax)
        paths={'pooled':pooled}
        if regime=='blocked':
            if exact:
                paths['central']=central_path(dec.cov,a_tasks,t,kmax)
                paths['diverse']=central_path(dec.cov,a_tasks,t,kmax,diverse=True)
            for method,l,style in [('transfer_mean',0.,'blocked'),('transfer_tail',.5,'blocked'),('mask_row',0.,'row')]:
                paths[method],history=transfer_path(z,family[tr],decs[style],a_tasks,t,kmax,l)
                bundle.meta['selector'].append(dict(mode=mode,rotation=r,method=method,history=history))
        for k in kk:
            if k==0:
                t0=target_indices([],t,d)
                bundle.pred(dec,y,mode,r,'none',0,[],t0,0)
                if exact and regime=='blocked':
                    bundle.pred(average_columns(z,median=True),y,mode,r,'median',0,[],t0,0)
                continue
            for method,path in paths.items():
                pp=path[:k]
                t0=target_indices(pp,t,d)
                bundle.pred(dec,y,mode,r,method,0,pp,t0,k)
                if mode=='operational' and method=='transfer_tail':
                    bundle.pred(dec.mu,y,mode,r,'tail_no_query_same_cells',0,pp,t0,k)
                if exact and regime=='blocked' and method in ('pooled','transfer_tail'):
                    bundle.pred(lowrank,y,mode,r,method+'_lowrank',0,pp,t0,k)
                    bundle.pred(rankone,y,mode,r,method+'_rankone',0,pp,t0,k)
            for rep,path in enumerate(random_paths(a_tasks,seed,r,0 if mode=='common' else 1)):
                pp=path[:k]
                bundle.pred(dec,y,mode,r,'random',rep,pp,target_indices(pp,t,d),k)
        if mode=='common' and exact:
            bundle.gain(dec,y,r,pooled[:primary],t)
        if label=='mteb' and exact and mode=='common' and regime=='blocked':
            dense=np.isfinite(y).all(axis=1)
            types=np.array([kinds[u] for u in task])
            if dense.any():
                for method in ('pooled','transfer_tail'):
                    pp=paths[method][:primary]
                    rng=np.random.default_rng(np.random.SeedSequence([674251,seed,r+1]))
                    # Each pair removes exactly two returned queries, with the same anchor.
                    # Type rule removes another same-type probe where available; otherwise paired random.
                    for rep in range(16):
                        u=rng.random((len(y),len(pp)))
                        anchor=u.argmin(axis=1)
                        random2=np.argsort(u,axis=1)[:,1]
                        type_match=(types[np.array(pp)[anchor]][:,None]==types[pp])
                        type_match[np.arange(len(y)),anchor]=False
                        structured2=np.where(type_match.any(axis=1),np.where(type_match,u,np.inf).argmin(axis=1),random2)
                        for name,second in [('uniform_half',random2),('type_half',structured2)]:
                            q=y.copy()
                            q[np.arange(len(y)),np.array(pp)[anchor]]=np.nan
                            q[np.arange(len(y)),np.array(pp)[second]]=np.nan
                            # Non-dense cases are not an availability counterfactual: exclude in summarization.
                            bundle.pred(dec,y,'dense_'+name,r,method,rep,pp,t,primary,q)
    bundle.meta['fit_tune_seconds']=model_time
    bundle.meta['prewrite_seconds']=perf_counter()-tt
    bundle.write()
    elapsed=perf_counter()-tt
    print(f'{cohort}/{seed}/{regime}/{fold}: n_train={len(tr)} n_test={len(test)} tune={model_time:.2f} s total={elapsed:.2f} s',flush=True)
    return elapsed


def planning(work,label,out):
    """Historical-only training replay for the first matched blocked split; no final results."""
    label,x,info,tasks,kinds=load(work,label)
    a=info.split_group.to_numpy()
    doc=info.status.eq('documented').to_numpy()
    fam=info.family.to_numpy()
    G=len(np.unique(fam[doc]))
    seed=SEEDS[0]
    fo=make_folds(a,5,seed)['blocked']
    # This job will not score the held-out fold. This is a planning exercise, not a next-stage selector.
    train=fo!=0
    z=x[train]
    fg=fam[train]
    a=a[train]
    fits=make_folds(a,4,seed+7627)
    k=4 if label=='mteb' else 2
    ds={}
    for mode,f in fits.items():
        diff=np.full_like(z,np.nan)
        for i in range(4):
            xx=z[f==i]
            dec=Gaussian.fit(z[matched_train(f,i,seed+7627)])
            tmp=np.full_like(xx,np.nan)
            for j,(A,T) in enumerate(task_rotations(tasks,kinds,label)):
                p=pooled_path(dec.cov,A.tolist(),T,k)
                re=np.mean([np.abs(dec.predict(xx,p_[:k])[:,T]-xx[:,T]) for p_ in random_paths(A,seed,j,0)],axis=0)
                tmp[:,T]=re-np.abs(dec.predict(xx,p)[:,T]-xx[:,T])
            diff[f==i]=tmp
        ds[mode]=diff
    delta=ds['row']-ds['blocked']
    n=np.isfinite(delta).sum(axis=1)
    v=np.divide(np.nansum(delta,axis=1),n,out=np.full(len(z),np.nan),where=n!=0)
    assert np.isfinite(v).all()
    vals=mse_mae_group(v[doc[train]],fg[doc[train]])*100
    planning_out=dict(cohort=label,endpoint_k=k,history_rows=len(z),historical_documented_groups=len(vals),G=int(G),family_sd=float(vals.std(ddof=1)),naive_half_width=float(1.96*vals.std(ddof=1)/np.sqrt(G)))
    out.mkdir(parents=True,exist_ok=True)
    (out/f'{label}_planning.json').write_text(json.dumps(planning_out,indent=2)+'\n')
    print(planning_out,flush=True)


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('cohort',choices=['mteb','oll','mteb_broader','mteb_documented','mteb_version118','oll_broader','oll_documented'])
    p.add_argument('--work',type=Path,default=Path('work'))
    p.add_argument('--out',type=Path,default=Path('outputs'))
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--planning',action='store_true')
    args=p.parse_args()
    if args.planning:
        planning(args.work,args.cohort,args.out)
        return
    start=perf_counter()
    jobs=[]
    _,x,info,_,_=load(args.work,args.cohort)
    seeds=SEEDS if scope_methods(args.cohort)=='main' else SEEDS[:1]
    for seed in seeds:
        f=make_folds(info.split_group.to_numpy(),5,seed)
        for regime,fold in f.items():
            for i in range(5):
                jobs.append((args.work,args.cohort,args.out,seed,regime,i,np.flatnonzero(fold==i),matched_train(fold,i,seed)))
    if args.workers==1:
        times=list(map(one_fit,jobs))
    else:
        with ProcessPoolExecutor(args.workers) as pool:
            times=list(pool.map(one_fit,jobs))
    clock=dict(cohort=args.cohort,workers=args.workers,n_fits=len(times),elapsed_seconds=perf_counter()-start,
               total_fit_elapsed_seconds=sum(times),per_fit_seconds=times)
    (args.out/args.cohort/'runtime.json').write_text(json.dumps(clock,indent=2)+'\n')
    print(clock,flush=True)


if __name__=='__main__':
    main()
