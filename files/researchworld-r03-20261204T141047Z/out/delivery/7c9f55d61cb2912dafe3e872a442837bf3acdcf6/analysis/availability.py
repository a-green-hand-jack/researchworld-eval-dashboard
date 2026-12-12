"""Post-lock common-target comparison of modeled returns at fixed conditional-variance risk."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from panels import Gaussian, transfer_path
from run import load
from splits import task_rotations
from summarize import Bootstrap, ci, div, macro, nan_avg


MODES=('variance_all','variance_mask','mask_row','pooled')


def no_query_weights(x,groups,inner,target,tau=.02):
    """Element weights for family-equal target/row risk divided by empirical no-query MSE."""
    y=x[:,target]
    seen=np.isfinite(y)
    assert tau>0
    n=seen.sum(axis=1)
    g=np.unique(groups,return_inverse=True)[1]
    error=np.full(len(x),np.nan)
    checked=np.zeros(len(x),int)
    for va,dec in inner:
        error[va]=div(np.nansum((y[va]-dec.mu[target])**2,axis=1),n[va])
        checked[va]+=1
    assert np.all(checked==1)
    nonempty=n>0
    ng=np.bincount(g[nonempty],minlength=g.max()+1)
    baseline=div(np.bincount(g[nonempty],weights=error[nonempty],minlength=len(ng)),ng)
    G=np.count_nonzero(ng)
    if G==0:
        raise ValueError('there is no recorded target in historical validation')
    w=div(1, G*ng[g]*(baseline[g]+tau**2)*n)
    return np.where(seen,w[:,None],0.)


def conditional(C,O):
    if len(O)==0:
        return C
    s=C[:,O]
    r=C-s@np.linalg.solve(C[np.ix_(O,O)],s.T)
    return (r+r.T)/2


def expected_path(x,groups,inner,candidates,target,kmax,use_masks):
    """One Schur solve per validation subset, then batched weighted gains for remaining probes."""
    cand=np.asarray(candidates,dtype=int)
    target=np.asarray(target,dtype=int)
    assert len(cand)>=kmax and not set(cand)&set(target) and np.all(np.diff(cand)>0)
    weight=no_query_weights(x,groups,inner,target)
    avail=np.isfinite(x) if use_masks else np.ones(x.shape,dtype=bool)
    S=[]
    hist=[]
    for step in range(kmax):
        rem=cand[~np.isin(cand,S)]
        gains=np.zeros(len(rem))
        parent=0.
        num_masks=0
        for va,dec in inner:
            if step:
                masks,classes=np.unique(avail[np.ix_(va,S)],axis=0,return_inverse=True)
            else:
                masks=np.zeros((1,0),dtype=bool)
                classes=np.zeros(len(va),int)
            for m,realized in enumerate(masks):
                rows=va[classes==m]
                O=np.asarray(S,dtype=int)[realized]
                C=conditional(dec.cov,O)
                relevant=weight[rows]
                parent+=float(relevant.sum(axis=0)@C.diagonal()[target])
                # Entry (t,j): total target weight in this prefix-mask stratum
                # for validation cases in which candidate j would be returned.
                returned_weight=relevant.T@avail[np.ix_(rows,rem)]
                decrement=C[np.ix_(target,rem)]**2/C.diagonal()[rem]
                gains+=(returned_weight*decrement).sum(axis=0)
                num_masks+=1
        best=0
        for i in range(1,len(rem)):
            if gains[i]>gains[best]+1e-12:
                best=i
        S.append(int(rem[best]))
        hist.append(dict(queries=step+1,probe=S[-1],parent_normalized_variance=float(parent),
            normalized_variance=float(parent-gains[best]),normalized_marginal_gain=float(gains[best]),prefix_mask_states=num_masks))
    return S,hist


def unit_check():
    rng=np.random.default_rng(611904)
    x=rng.uniform(.1,.8,(29,9))
    groups=np.repeat(np.arange(10),3)[:len(x)]
    x[rng.random(x.shape)<.4]=np.nan
    f=np.arange(len(x))%4
    inner=[(np.flatnonzero(f==j),Gaussian.fit(x[f!=j])) for j in range(4)]
    a=np.arange(6)
    t=np.arange(6,9)
    w=no_query_weights(x,groups,inner,t)
    fits={k:dec for va,dec in inner for k in va}
    for with_masks in (False,True):
        p,hist=expected_path(x,groups,inner,a,t,4,with_masks)
        moved=x.copy()
        moved[:,:6]=np.where(np.isfinite(moved[:,:6]),.999-moved[:,:6],np.nan)
        assert expected_path(moved,groups,inner,a,t,4,with_masks)==(p,hist)
        for k,j in enumerate(p):
            def expected(j):
                v=0.
                for i in range(len(x)):
                    O=[h for h in p[:k]+[j] if not with_masks or np.isfinite(x[i,h])]
                    C=fits[i].cov
                    D=C[np.ix_(t,t)] if not O else C[np.ix_(t,t)]-C[np.ix_(t,O)]@np.linalg.solve(C[np.ix_(O,O)],C[np.ix_(O,t)])
                    v+=D.diagonal()@w[i]
                return v
            e={int(j0):expected(int(j0)) for j0 in a if j0 not in p[:k]}
            assert np.isclose(hist[k]['normalized_variance'],e[j],rtol=1e-10,atol=1e-12)
            assert abs(e[j]-min(e.values()))<=1e-12


def scan(work,outer,cohort,case_root):
    label,x,info,tasks,kinds=load(work,cohort)
    families=info.family.to_numpy()
    rots=task_rotations(tasks,kinds,label)
    k=4 if label=='mteb' else 2
    nb=defaultdict(lambda:np.zeros(x.shape,dtype=int))
    err=defaultdict(lambda:np.full(x.shape,np.nan))
    fcount=defaultdict(lambda:np.zeros(len(x),dtype=int))
    # same score/blind cohort, splits, covariance hyperparameters and inner training samples.
    broad=info.groupby('family').broad_family.first()
    gs,fg=np.unique(families,return_inverse=True)
    boot=Bootstrap(gs,broad.reindex(gs))
    methods=MODES if label=='mteb' else MODES[:2]
    ret=defaultdict(lambda:np.zeros((2,len(x)),dtype=int))
    overlap=[]
    invariants=0
    paths=sorted((outer/cohort).glob('*/blocked/f*.json'))
    assert len(paths)==(15 if cohort==label else 5),len(paths)
    for fn in paths:
        meta=json.loads(fn.read_text())
        seed,fold=meta['seed'],meta['fold']
        assert meta['task']==tasks
        tr=meta['train']
        z=x[tr]
        g=families[tr]
        dec=Gaussian.fit(z)
        cm=[]
        output=[]
        with np.load(fn.with_suffix('.npz')) as source:
            test=source['test']
            assert not np.intersect1d(test,tr).size
            val=source['row']
            y=x[test]
            fcount[seed][test]+=1
            for v,tr0 in enumerate(meta['inner_train']['row']):
                iva=np.flatnonzero(val==v)
                assert not np.intersect1d(iva,tr0).size
                cm.append((iva, Gaussian.fit(z[tr0])))
            arrs=dict(test=test)
            for r,(candidate,target) in enumerate(rots):
                ps={}
                pred={}
                histories={}
                for nm,honor in [('variance_all',False),('variance_mask',True)]:
                    ps[nm],histories[nm]=expected_path(z,g,cm,candidate,target,k,honor)
                    pred[nm]=dec.predict(y,ps[nm])[:,target].astype(np.float32)
                if label=='oll':
                    assert np.isfinite(x).all()
                    assert ps['variance_all']==ps['variance_mask']
                    assert histories['variance_all']==histories['variance_mask']
                    assert np.array_equal(pred['variance_all'],pred['variance_mask'])
                    invariants+=1
                else:
                    for nm in ('mask_row','pooled'):
                        rr=[u for u in meta['records'] if (u['mode'],u['rotation'],u['method'],u['k'])==('common',r,nm,k)]
                        assert len(rr)==1
                        rr=rr[0]
                        assert np.array_equal(target,rr['target'])
                        ps[nm]=rr['panel']
                        pred[nm]=source[rr['name']]
                    audit,_=transfer_path(z,g,cm,candidate.tolist(),target,k,0.)
                    assert audit==ps['mask_row']
                    overlap.append(dict(variant=cohort,seed=seed,fold=fold,rotation=r,
                        all_mask_overlap=len(set(ps['variance_all'])&set(ps['variance_mask'])),
                        mask_empirical_overlap=len(set(ps['variance_mask'])&set(ps['mask_row']))))
                for nm in methods:
                    ix=np.ix_(test,target)
                    assert not np.isfinite(err[nm,seed][ix]).any()
                    err[nm,seed][ix]=np.abs(pred[nm]-y[:,target])
                    nb[nm,seed][ix]+=np.isfinite(y[:,target])
                    ret[nm,seed][0,test]+=np.isfinite(y[:,ps[nm]]).sum(axis=1)
                    ret[nm,seed][1,test]+=1
                    pkey=f'p{len(output)}'
                    arrs[pkey]=pred[nm]
                    output.append(dict(record=pkey,selector=nm,rotation=r,k=k,panel=ps[nm],target=target.tolist(),
                                       modeled_search=histories.get(nm,[])))
        if case_root is not None and label=='mteb':
            case_path=case_root/cohort/str(seed)/f'f{fold}'
            case_path.parent.mkdir(parents=True,exist_ok=True)
            np.savez_compressed(case_path.with_suffix('.npz'),**arrs)
            case_path.with_suffix('.json').write_text(json.dumps(dict(variant=cohort,seed=seed,fold=fold,
                base_bundle=str(fn.relative_to(outer)),tasks=tasks,records=output),sort_keys=True)+'\n')
    assert all((n==1).all() for n in fcount.values())
    for v in nb.values():
        assert np.array_equal(v,np.isfinite(x).astype(int))
    if label=='oll':
        return [],[],[],invariants
    seeds=sorted(fcount)
    ee={nm:np.stack([100*nan_avg(err[nm,s],axis=1) for s in seeds]) for nm in methods}
    assert all(np.isfinite(a).all() for a in ee.values())
    ff={nm:macro(nan_avg(v),fg,len(gs)) for nm,v in ee.items()}
    meta=dict(dataset=label,variant=cohort,replay='common',regime='blocked',k=k,seeds=len(seeds),
              rows=len(x),families=len(gs),target_cells=int(np.isfinite(x).sum()))
    returns={nm:sum(ret[nm,s][0].sum() for s in seeds) / sum(ret[nm,s][1].sum() for s in seeds) for nm in methods}
    means=[]
    for nm in methods:
        r=ff[nm]
        lo,hi=ci(boot.estimate(r))
        lo0,hi0=ci(boot.estimate(r,broad=True))
        sv=[macro(v,fg,len(gs)).mean() for v in ee[nm]]
        means.append(dict(**meta,method=nm,mae=float(np.mean(r)),lo=lo,hi=hi,broad_lo=lo0,broad_hi=hi0,
            split_min=float(min(sv)),split_max=float(max(sv)),mean_returned=float(returns[nm])))
    contrasts=[]
    for a,b in [('variance_all','variance_mask'),('variance_mask','mask_row'),('variance_all','mask_row')]:
        r=ff[a]-ff[b]
        lo,hi=ci(boot.estimate(r))
        lo0,hi0=ci(boot.estimate(r,broad=True))
        sv=[macro(v,fg,len(gs)).mean() for v in ee[a]-ee[b]]
        contrasts.append(dict(**meta,first=a,second=b,contrast='first_minus_second_MAE',estimate=float(np.mean(r)),
            lo=lo,hi=hi,broad_lo=lo0,broad_hi=hi0,split_min=float(min(sv)),split_max=float(max(sv)),
            mean_returned_second_minus_first=float(returns[b]-returns[a])))
    return means,contrasts,overlap,invariants


def main():
    ap=argparse.ArgumentParser(__doc__)
    ap.add_argument('--work',type=Path,default=Path('work'))
    ap.add_argument('--outer',type=Path,default=Path('outputs'))
    ap.add_argument('--out',type=Path,default=Path('results'))
    ap.add_argument('--cohort',nargs='+',choices=['mteb','mteb_version118','oll'],default=['mteb','mteb_version118','oll'])
    a=ap.parse_args()
    t=perf_counter()
    unit_check()
    rs=[]; cs=[]; os=[]; invariant=0
    for c in a.cohort:
        means,contrasts,overlap,n=scan(a.work,a.outer,c,a.outer/'availability')
        rs.extend(means);cs.extend(contrasts);os.extend(overlap);invariant+=n
        print(f'validated availability diagnostic for {c}',flush=True)
    a.out.mkdir(parents=True,exist_ok=True)
    if rs:
        df=pd.DataFrame(rs)
        locked=a.out/'curves.csv'
        if locked.exists():
            old=pd.read_csv(locked)
            for m in rs:
                if m['method'] in ('mask_row','pooled'):
                    p=old[(old.variant==m['variant'])&(old.k==m['k'])&(old.replay=='common')&(old.regime=='blocked')&(old.method==m['method'])]
                    assert len(p)==1
                    for col,old_col in [('mae','mae'),('mean_returned','returned_per_row_episode')]:
                        assert np.isclose(m[col],p.iloc[0][old_col],rtol=2e-10,atol=2e-10)
        df.to_csv(a.out/'availability_diagnostic.csv',index=False,float_format='%.10g')
        pd.DataFrame(cs).to_csv(a.out/'availability_contrasts.csv',index=False,float_format='%.10g')
        pd.DataFrame(os).to_csv(a.out/'availability_overlap.csv',index=False)
    (a.out/'availability_checks.json').write_text(json.dumps(dict(unit_direct_solve=True,oll_identical_fit_rotations=invariant),indent=2)+'\n')
    (a.out/'availability_runtime.json').write_text(json.dumps(dict(elapsed_seconds=perf_counter()-t),indent=2)+'\n')


if __name__=='__main__':
    main()
