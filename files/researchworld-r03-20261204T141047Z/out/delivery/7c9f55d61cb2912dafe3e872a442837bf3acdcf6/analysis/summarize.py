"""Independent aggregation of complete outer per-case predictions; writes figure-ready evidence."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from panels import cvar
from run import load, random_paths
from splits import SEEDS, RANDOM_PANELS, MTEB_BUDGET, OLL_BUDGET, task_rotations

B = 4999
BOOT_SEED = 82161
OPER = 'operational'
COMMON = 'common'
F2 = ['forecast','realized','alignment','cost']


def div(a,b):
    a,b=np.broadcast_arrays(a,b)
    return np.divide(a,b,out=np.full(a.shape,np.nan),where=b!=0)


def nan_avg(a,axis=0):
    return div(np.nansum(a,axis=axis),np.sum(np.isfinite(a),axis=axis))


def macro(x,fg,g):
    obs=np.isfinite(x)
    return div(np.bincount(fg[obs],weights=x[obs],minlength=g),np.bincount(fg[obs],minlength=g))


class Episode:
    """One seed/repeat, possibly spanning rotations. Each target can occur at most once per row."""
    def __init__(self,n,d):
        self.sum=np.zeros(n)
        self.sq=np.zeros(n)
        self.count=np.zeros(n,dtype=int)
        self.bits=np.zeros(n,dtype=np.uint64)
        self.target=np.zeros(d,dtype=int)
        self.queried=np.zeros(d,dtype=int)
        self.returned=np.zeros(d,dtype=int)
        self.zero=0
        self.row_episodes=0
        self.scored_episodes=0
        self.target_slots=0
        self.max_t=0

    def add(self,rows,target,panel,p,y,a):
        assert p.shape==y.shape and len(rows)==len(y) and len(target)==y.shape[1]
        assert a.shape==(len(rows),len(panel))
        assert np.isfinite(p).all() and ((p>=0)&(p<=1)).all()
        known=np.isfinite(y)
        diff=p-y
        self.sum[rows]+=np.nansum(np.abs(diff),axis=1)
        self.sq[rows]+=np.nansum(diff**2,axis=1)
        self.count[rows]+=known.sum(axis=1)
        bits=known@(np.uint64(1)<<np.array(target,dtype=np.uint64))
        assert not np.any(self.bits[rows]&bits), 'duplicate scored target in seed/repeat'
        self.bits[rows]|=bits
        self.target[target]+=known.sum(axis=0)
        self.queried[panel]+=len(rows)
        self.returned[panel]+=a.sum(axis=0)
        self.zero+=int(np.sum(a.sum(axis=1)==0))
        self.row_episodes+=len(rows)
        self.scored_episodes+=int(known.any(axis=1).sum())
        self.target_slots+=len(rows)*len(target)
        self.max_t=max(self.max_t,len(target))


def qtile(v,q):
    finite=v[np.isfinite(v)]
    return float(np.quantile(finite,q)) if len(finite) else np.nan


class Bootstrap:
    def __init__(self,fams,broad):
        self.n=len(fams)
        rng=np.random.default_rng(BOOT_SEED)
        self.draw=rng.integers(self.n,size=(B,self.n))
        self.clusters,idx=np.unique(broad,return_inverse=True)
        cdraw=rng.integers(len(self.clusters),size=(B,len(self.clusters)))
        self.broad_weights=np.stack([np.bincount(c,minlength=len(self.clusters))[idx] for c in cdraw],axis=0)

    def estimate(self,v,tail=False,broad=False):
        v=np.asarray(v)
        if not broad:
            d=v[self.draw]
            if not tail:
                return nan_avg(d,axis=1)
            if np.isfinite(v).all():
                return cvar(d,axis=1)
            # Missing episodic outcomes can remove families at some operational k.
            return np.array([cvar(u[np.isfinite(u)]) if np.isfinite(u).any() else np.nan for u in d])
        d=self.broad_weights
        have=np.isfinite(v)
        if not tail:
            return div(d[:,have]@v[have],d[:,have].sum(axis=1))
        desc=np.flatnonzero(have)[np.argsort(-v[have],kind='stable')]
        w=d[:,desc]
        mass=w.sum(axis=1)*.25
        before=np.cumsum(w,axis=1)-w
        effective=np.clip(mass[:,None]-before,0,w)
        return div(effective@v[desc],mass)


def ci(v):
    return qtile(v,.025),qtile(v,.975)


def fold_validate(x,info,n_test_times,seeds,regime,meta,z):
    t=z['test']; train=np.asarray(meta['train'],int)
    co=info.split_group.to_numpy()
    fam=info.family.to_numpy()
    doc=info.documented_group.to_numpy()
    assert len(train)==meta['n_train'] and len(np.intersect1d(t,train))==0
    assert len(np.unique(t))==len(t)
    assert regime==meta['regime']
    if regime=='blocked':
        assert not set(co[t])&set(co[train])
        inner_counts=[]
        for scheme in ('row','blocked'):
            fold=z[scheme]
            sizes=np.bincount(fold)
            which=meta['inner_train'][scheme]
            assert len(fold)==len(train)
            for i,use in enumerate(which):
                assert not (fold[use]==i).any()
                assert len(use)==len(train)-sizes.max()
                if scheme=='blocked':
                    assert not set(co[train[use]])&set(co[train[fold==i]])
                inner_counts.append(len(use))
        assert len(set(inner_counts))==1
    m=np.isfinite(x[train]).astype(int)
    assert np.array_equal(z['support'],m.T@m)
    assert np.array_equal(z['siblings'],[(fam[train]==fam[j]).sum() for j in t])
    assert np.array_equal(z['documented_siblings'],[(doc[train]==doc[j]).sum() if doc[j] else 0 for j in t])
    n_test_times[meta['seed'],regime][t]+=1


def read_cohort(work,output,cohort):
    dt,x,info,tasks,kinds=load(work,cohort)
    n,d=x.shape
    rotations=task_rotations(tasks,kinds,dt)
    primary=4 if dt=='mteb' else 2
    outer=output/cohort
    paths=sorted(outer.glob('*/*/f*.json'))
    seeds=SEEDS if cohort==dt else SEEDS[:1]
    assert len(paths)==len(seeds)*10, (cohort,len(paths))
    meta_src={p:json.loads(p.read_text()) for p in paths}
    doc_mask={seed:np.zeros(n,dtype=bool) for seed in seeds}
    counts=defaultdict(list)
    audits=[]
    inner_audit=[]
    overlaps=[]
    for path,meta in meta_src.items():
        with np.load(path.with_suffix('.npz')) as a:
            t=a['test']; sb=a['siblings']; doc=a['documented_siblings']; co=a['support']
            if meta['regime']=='row':
                doc_mask[meta['seed']][t]=doc>0
            counts[meta['seed']].append(meta['n_train'])
            audits.append(dict(dataset=dt,variant=cohort,seed=meta['seed'],regime=meta['regime'],fold=meta['fold'],
                  n_train=meta['n_train'],n_test=len(t),families_test=info.iloc[t].family.nunique(),split_groups_test=info.iloc[t].split_group.nunique(),
                  test_siblings_rows=int((sb>0).sum()),doc_sibling_rows=int((doc>0).sum()),median_documented_siblings=float(np.median(doc)),
                  unsupported_tasks=int((co.diagonal()==0).sum()),pair_support_min=int(co[np.triu_indices(d,1)].min()),
                  pair_support_median=float(np.median(co[np.triu_indices(d,1)])),distinct_return_masks_sum=sum(r['distinct_return_masks'] for r in meta['records']),
                  fit_tune_seconds=meta['fit_tune_seconds'],prewrite_seconds=meta['prewrite_seconds']))
            if meta['regime']=='blocked':
                train_i=np.array(meta['train'])
                fam=info.family.to_numpy()[train_i]
                doc=info.documented_group.to_numpy()[train_i]
                for inner,trainings in meta['inner_train'].items():
                    for j,history in enumerate(trainings):
                        va=np.flatnonzero(a[inner]==j)
                        actual_fam=set(fam[history]); actual_doc=set(doc[history])- {''}
                        sb=sum(f in actual_fam for f in fam[va])
                        doc_sib=sum(d in actual_doc for d in doc[va])
                        m=np.isfinite(x[train_i[history]]).astype(int)
                        st=(m.T@m)[np.triu_indices(x.shape[1],1)]
                        inner_audit.append(dict(dataset=dt,variant=cohort,seed=meta['seed'],outer_fold=meta['fold'],
                            inner_scheme=inner,inner_fold=j,history_rows=len(history),validation_rows=len(va),component_sibling_rows=sb,
                            documented_sibling_rows=doc_sib,min_pair_support=int(st.min()),median_pair_support=float(np.median(st))))
    assert all(len(set(v))==1 for v in counts.values())
    ep=defaultdict(lambda:Episode(n,d))
    times=defaultdict(lambda:np.zeros(n,int))
    gains=defaultdict(lambda:np.zeros((5,n)))
    diagnostics=defaultdict(lambda:[0,0,0,0])
    coverage=[]
    tuning=[]
    draws={}
    for path,meta in meta_src.items():
        seed,mode=meta['seed'],meta['regime']
        paths_found={}
        if 'decoder_cv' in meta:
            tr=meta['decoder_cv']
            rec=dict(dataset=dt,variant=cohort,seed=seed,regime=mode,fold=meta['fold'],
                     nonconverged=sum(t[4]>1e-5 for t in tr['convergence']),factor_fits=len(tr['convergence']))
            for kind,i in zip(('lowrank','rankone'),tr['picked']):
                rec.update({kind+'_'+a:v for a,v in zip(('rank','shrink','noise'),tr['grid'][i])})
                rec[kind+'_validation_mae']=100*tr['family_mae'][i]
            tuning.append(rec)
        with np.load(path.with_suffix('.npz')) as z:
            fold_validate(x,info,times,seeds,mode,meta,z)
            t=z['test']; y=x[t]; dense=np.isfinite(y).all(axis=1)
            ptr=z['support']
            sibling=doc_mask[seed][t]
            for r in meta['records']:
                replay,method,k,rep,rot=r['mode'],r['method'],r['k'],r['repeat'],r['rotation']
                panel,target=np.asarray(r['panel'],int),np.asarray(r['target'],int)
                assert len(panel)==k and len(np.unique(panel))==k and not set(target)&set(panel)
                if replay==OPER:
                    assert np.array_equal(target,np.setdiff1d(np.arange(d),panel))
                else:
                    assert np.array_equal(target,rotations[rot][1]) and set(panel)<=set(rotations[rot][0])
                if method=='random':
                    rkey=(seed,replay,rot)
                    if rkey not in draws:
                        draws[rkey]=random_paths(np.arange(d) if replay==OPER else rotations[rot][0],seed,rot,int(replay==OPER))
                    assert np.array_equal(panel,draws[rkey][rep][:k])
                name=r['name']
                p=z[name]; truth=y[:,target]
                avail=z[name+'_available'] if name+'_available.npy' in z.zip.namelist() else np.isfinite(y[:,panel])
                assert int(avail.sum())==r['returned_total']
                assert int((avail.sum(axis=1)==0).sum())==r['zero_returns']
                tag=(replay,mode,method,k,seed,rep)
                subset=dense if replay.startswith('dense_') else np.ones(len(t),bool)
                ep[tag].add(t[subset],target,panel,p[subset],truth[subset],avail[subset])
                paths_found[replay,rot,method,rep,k]=tuple(panel)
                if replay==COMMON and k==primary and method in ('pooled','random'):
                    ep[('documented_siblings',mode,method,k,seed,rep)].add(t[sibling],target,panel,p[sibling],truth[sibling],avail[sibling])
                if cohort=='mteb' and replay==COMMON and mode=='blocked' and k==primary and method in ('pooled','transfer_tail'):
                    ep[('dense_complete',mode,method,k,seed,rep)].add(t[dense],target,panel,p[dense],truth[dense],avail[dense])
                # Heterogeneity slices, not causal effects. The support denominator differs by policy.
                if replay==COMMON and mode=='blocked' and k==primary and method in ('pooled','transfer_tail','transfer_mean','mask_row'):
                    type_ks=np.array([kinds[tasks[j]] for j in target])
                    for task_kind in np.unique(type_ks):
                        take=(type_ks==task_kind)
                        ep[('type:'+task_kind,mode,method,k,seed,rep)].add(t,target[take],panel,p[:,take],truth[:,take],avail)
                    s=ptr[np.ix_(panel,target)]
                    mins=np.where(avail[:,:,None],s[None,:,:],len(info)+1).min(axis=1)
                    for tag0,include in [('no_probe',mins>len(info)),('lt20',mins<20),('20_49',(mins>=20)&(mins<50)),('ge50',(mins>=50)&(mins<=len(info)) )]:
                        ep[('minpair:'+tag0,mode,method,k,seed,rep)].add(t,target,panel,p,np.where(include,truth,np.nan),avail)
            nested=defaultdict(list)
            for key,panel in paths_found.items():
                replay,rot,method,rep,k=key
                nested[replay,rot,method,rep].append((k,panel))
                if method.endswith(('_lowrank','_rankone')):
                    assert panel==paths_found[replay,rot,method.rsplit('_',1)[0],rep,k]
                if method=='tail_no_query_same_cells':
                    assert panel==paths_found[replay,rot,'transfer_tail',rep,k]
            for seq in nested.values():
                seq.sort()
                assert all(long[:j]==short for (j,short),(_,long) in zip(seq,seq[1:]))
            if mode=='blocked':
                for rot in sorted({rot for a,rot,_,_,k in paths_found if a==COMMON and k==primary}):
                    names=('pooled','mask_row','transfer_mean','transfer_tail')
                    ps={nm:set(paths_found[COMMON,rot,nm,0,primary]) for nm in names}
                    for i,f in enumerate(names):
                        for g in names[i+1:]:
                            overlaps.append(dict(dataset=dt,variant=cohort,seed=seed,fold=meta['fold'],rotation=rot,k=primary,
                                panel_a=f,panel_b=g,shared_tasks=len(ps[f]&ps[g]),identical=ps[f]==ps[g]))
            for g in meta['gain']:
                key=(mode,g['k'],seed)
                rr=z[g['name']+'_rows']; t_ = t[rr]
                tg=g['target']
                known=np.isfinite(y[np.ix_(rr,tg)])
                expected=np.isfinite(y[:,g['panel']]).all(axis=1)
                assert np.array_equal(rr,np.flatnonzero(expected))
                values=[z[g['name']+'_'+nm] for nm in F2]
                for ar in values:
                    assert np.array_equal(np.isfinite(ar),known)
                assert np.allclose(values[1],values[2]-values[3],rtol=1e-9,atol=2e-12,equal_nan=True)
                for idx,val in enumerate(values):
                    gains[key][idx,t_]+=np.nansum(val,axis=1)
                gains[key][4,t_]+=known.sum(axis=1)
                eligible=known.sum()
                support=diagnostics[key]
                support[0]+=eligible
                support[1]+=int((values[1]<0).sum())
                support[2]+=int(np.sum(known.any(axis=1)))
                support[3]+=len(y)
    assert all((z==1).all() for z in times.values())
    have=np.isfinite(x).sum()
    for key,v in ep.items():
        if key[0]==COMMON:
            assert v.count.sum()==have, (key,v.count.sum(),have)
            assert np.array_equal(v.count,np.isfinite(x).sum(axis=1))
        if key[0]=='documented_siblings':
            assert np.array_equal(v.count,np.isfinite(x).sum(axis=1)*doc_mask[key[-2]])
    for seed in seeds:
        for k in (MTEB_BUDGET if dt=='mteb' else OLL_BUDGET):
            if k and (OPER,'blocked','transfer_tail',k,seed,0) in ep:
                a,b=[ep[(OPER,'blocked',nm,k,seed,0)] for nm in ['transfer_tail','tail_no_query_same_cells']]
                assert np.array_equal(a.bits,b.bits)
    return dt,info,tasks,x,ep,audits,tuning,gains,diagnostics,doc_mask,inner_audit,overlaps


def replay_label(cohort,dt):
    return 'primary' if cohort==dt else cohort.removeprefix(dt+'_')


def process(cohort,work,out):
    dt,info,tasks,x,ep,folds,tuning,gains,diag,doc_mask,inner_audit,overlaps=read_cohort(work,out,cohort)
    fams,fg=np.unique(info.family,return_inverse=True)
    bro=info.groupby('family').broad_family.first().reindex(fams).to_numpy()
    assert info.groupby('family').broad_family.nunique().max()==1
    stat=Bootstrap(fams,bro)
    G=len(fams)
    prim=4 if dt=='mteb' else 2
    tagbase=dict(dataset=dt,variant=cohort)
    rr_group=defaultdict(list)
    for tag,val in sorted(ep.items()):
        rr_group[tag[:4]].append((tag[4],tag[5],val))
    stats={}
    details=[]
    task_support=[]
    curve=[]
    for (replay,regime,method,k),values in rr_group.items():
        v=[a[2] for a in values]
        f=sum(a.count.sum() for a in v)
        if not f:
            continue
        per_row=np.stack([div(a.sum,a.count) for a in v])
        per_sq=np.stack([div(a.sq,a.count) for a in v])
        abs_f=100*macro(nan_avg(per_row),fg,G)
        sq_f=1e4*macro(nan_avg(per_sq),fg,G)
        mask=np.isfinite(abs_f)
        tail=np.where(mask,0.,np.nan)
        rank=np.argsort(-abs_f[mask],kind='stable')
        top=np.flatnonzero(mask)[rank]
        tail[top]=np.clip(.25*len(top)-np.arange(len(top)),0,1)
        vals=np.array(values,dtype=object)
        per_seed={int(s):100*macro(nan_avg(per_row[vals[:,0]==s]),fg,G) for s in np.unique(vals[:,0])}
        n_evt=sum(a.row_episodes for a in v)
        n_s=sum(a.scored_episodes for a in v)
        n_zero=sum(a.zero for a in v)
        ret=sum(a.returned for a in v)
        asks=sum(a.queried for a in v)
        n_slots=sum(a.target_slots for a in v)
        targets=sum(a.target for a in v)
        bits=np.bitwise_or.reduce(np.stack([a.bits for a in v]),axis=0)
        se=np.stack([a.count for a in v])
        n_unique=sum(int(j).bit_count() for j in bits)
        key=(replay,regime,method,k)
        rng_draw=stat.estimate(abs_f)
        lo,hi=ci(rng_draw)
        tail_draw=stat.estimate(abs_f,tail=True)
        tail_lo,tail_hi=ci(tail_draw)
        seed_values=[float(np.nanmean(g)) for g in per_seed.values() if np.isfinite(g).any()]
        rep_mae=[np.nanmean(100*macro(nan_avg(per_row[vals[:,1]==r]),fg,G)) for r in np.unique(vals[:,1])]
        cell_weighted=100*sum(a.sum.sum() for a in v)/f
        cells_per_seed=[int(se[vals[:,0]==s].sum()) for s in per_seed]
        keydict=dict(**tagbase,replay=replay,regime=regime,method=method,k=k)
        record=dict(**keydict,mae=float(np.nanmean(abs_f)),mae_lo=lo,mae_hi=hi,rmse=float(np.sqrt(np.nanmean(sq_f))),
                rmse_case_weighted=float(100*np.sqrt(sum(a.sq.sum() for a in v)/f)),mae_case_weighted=float(cell_weighted),
                tail_mae=float(cvar(abs_f[mask])),tail_lo=tail_lo,tail_hi=tail_hi,tail_family_equiv=.25*mask.sum(),tail_descriptive=bool(.25*mask.sum()<5),
                rows=int((bits>0).sum()),families=int(mask.sum()),tasks=int((targets>0).sum()),cells=int(n_unique),cohort_rows=len(x),cohort_families=G,
                cohort_tasks=len(tasks),cohort_cells=int(np.isfinite(x).sum()),mae_min_seed=min(seed_values),mae_max_seed=max(seed_values),
                mae_sd_panel=float(np.std(rep_mae,ddof=1)) if len(rep_mae)>1 else None,panel_repeats=len(rep_mae),n_seeds=len(seed_values),
                prediction_cell_episodes=int(f),row_episodes=int(n_evt),scored_row_episodes=int(n_s),queried_episodes=int(asks.sum()),
                returned_episodes=int(ret.sum()),returned_per_row_episode=float(ret.sum()/n_evt),return_rate=float(ret.sum()/asks.sum()) if asks.sum() else None,
                no_return_fraction=float(n_zero/n_evt),scored_row_fraction=float(n_s/n_evt),scored_target_slot_fraction=float(f/n_slots),
                min_cell_episodes_per_seed=min(cells_per_seed),max_cell_episodes_per_seed=max(cells_per_seed))
        curve.append(record)
        stats[key]=dict(rec=record,fam=abs_f,seed=per_seed,bootstrap=rng_draw,tail_bootstrap=tail_draw,rows=bits>0)
        if replay in (COMMON,OPER,'documented_siblings','dense_complete','dense_uniform_half','dense_type_half'):
            for i,fam in enumerate(fams):
                details.append(dict(**keydict,family=fam,mae=abs_f[i],rmse=np.sqrt(sq_f[i]),tail_weight=tail[i],rows=int(((bits>0)&(fg==i)).sum())))
        if replay in (COMMON,OPER) and (k==prim or replay==OPER):
            for j,t in enumerate(tasks):
                task_support.append(dict(**keydict,task=t,scored_episodes=int(targets[j]),query_episodes=int(asks[j]),returns=int(ret[j]),
                                         distinct_scored_rows=int(np.sum(((bits>>np.uint64(j))&1)>0))))
    return dt,tagbase,info,fams,fg,x,stat,stats,curve,details,task_support,folds,tuning,gains,diag,doc_mask,inner_audit,overlaps


def contrasts(dt,tagbase,stats,stat,family_names):
    k=4 if dt=='mteb' else 2
    result=[]
    family=[]

    def one(name,operands,replay=COMMON,is_tail=False,secondary=False):
        ds=[stats[(replay,regime,n,j)] for regime,n,j,coef in operands]
        a=np.stack([d['fam'] for d in ds])
        ok=np.isfinite(a).all(axis=0)
        assert np.array_equal(ok,np.isfinite(a[0])) and np.array_equal(ok,np.isfinite(a[-1])),name
        if not ok.any():
            return
        c=np.array([coef for *_,coef in operands])
        fun=(lambda x:cvar(x[np.isfinite(x)])) if is_tail else np.nanmean
        v=sum(f*d for f,d in zip(c,a))
        est=sum(f*fun(d) for f,d in zip(c,a))
        res=sum(f*stat.estimate(np.where(ok,d,np.nan),tail=is_tail) for f,d in zip(c,a))
        broad=sum(f*stat.estimate(np.where(ok,d,np.nan),tail=is_tail,broad=True) for f,d in zip(c,a))
        s=[sum(f*fun(d['seed'][seed]) for f,d in zip(c,ds)) for seed in ds[0]['seed']]
        lo,hi=ci(res)
        blo,bhi=ci(broad)
        inference=('material_positive' if lo>1 else 'material_negative' if hi<-1 else 'within_pm1' if lo>=-1 and hi<=1
                   else 'positive_not_materially_resolved' if lo>0 else 'negative_not_materially_resolved' if hi<0 else 'unresolved')
        result.append(dict(**tagbase,replay=replay,contrast=name,k=k,metric='tail_mae' if is_tail else 'mae',positive_definition=' + '.join(f'{coef:+g} {regime}:{n}@{j}' for regime,n,j,coef in operands),
                           estimate=float(est),lo=lo,hi=hi,broad_lo=blo,broad_hi=bhi,split_min=float(min(s)),split_max=float(max(s)),
                           families=int(ok.sum()),broad_clusters=len(stat.clusters),rows=int(np.minimum.reduce([d['rows'] for d in ds]).sum()),
                           secondary=secondary,classification='descriptive_tail' if is_tail and ok.sum()*.25<5 else inference))
        if not is_tail:
            for f,value in zip(family_names,v):
                family.append(dict(**tagbase,replay=replay,contrast=name,k=k,family=f,delta=value))
    for r in (COMMON,'documented_siblings'):
        plus=[('row','random',k,1),('row','pooled',k,-1)]
        minus=[('blocked','random',k,1),('blocked','pooled',k,-1)]
        for nm,oo in [('h1_row_gain',plus),('h1_blocked_gain',minus),('h1_interaction',plus+[(rr,m,j,-c) for rr,m,j,c in minus])]:
            one(nm,oo,replay=r,secondary=r!=COMMON or tagbase['variant']!=dt)
    for nm,a,b in [('h2_row_minus_family','mask_row','transfer_mean'),('h2_mean_minus_tail','transfer_mean','transfer_tail'),
                   ('pooled_minus_tail','pooled','transfer_tail'),('random_minus_tail','random','transfer_tail'),
                   ('pooled_minus_mask_row','pooled','mask_row'),('random_minus_mask_row','random','mask_row')]:
        # The additional comparisons are descriptive, not locked H1/H2 endpoints.
        for tail in (False,True):
            one(nm,[('blocked',a,k,1),('blocked',b,k,-1)],is_tail=tail,secondary=not nm.startswith('h2') or tagbase['variant']!=dt)
    if tagbase['variant']==dt:
        for method in ('pooled','transfer_tail'):
            for decoder in ('lowrank','rankone'):
                for tail in (False,True):
                    one(method+'_cov_minus_'+decoder,[('blocked',method,k,1),('blocked',method+'_'+decoder,k,-1)],is_tail=tail,secondary=True)
        for method in ('pooled','random','transfer_tail','pooled_lowrank','transfer_tail_lowrank'):
            for base in ('none','median'):
                one(base+'_minus_'+method,[('blocked',base,0,1),('blocked',method,k,-1)],secondary=True)
        for decoder in ('_lowrank','_rankone'):
            one('pooled_minus_tail'+decoder,[('blocked','pooled'+decoder,k,1),('blocked','transfer_tail'+decoder,k,-1)],secondary=True)
    if tagbase['variant']=='mteb':
        for method in ('pooled','transfer_tail'):
            complete=stats[('dense_complete','blocked',method,k)]
            for mask in ('dense_uniform_half','dense_type_half'):
                pert=stats[(mask,'blocked',method,k)]
                delta=pert['fam']-complete['fam']
                assert np.array_equal(pert['rows'],complete['rows'])
                assert np.array_equal(np.isfinite(pert['fam']),np.isfinite(complete['fam']))
                lo,hi=ci(stat.estimate(delta))
                blo,bhi=ci(stat.estimate(delta,broad=True))
                sd=[np.nanmean(pert['seed'][s]-complete['seed'][s]) for s in complete['seed']]
                result.append(dict(**tagbase,replay=mask,contrast=method+'_half_minus_complete',k=k,metric='mae',
                   positive_definition='half probes (same panel and targets) minus complete',estimate=float(np.nanmean(delta)),lo=lo,hi=hi,
                   broad_lo=blo,broad_hi=bhi,split_min=float(min(sd)),split_max=float(max(sd)),families=int(np.isfinite(delta).sum()),
                   broad_clusters=len(stat.clusters),rows=int(complete['rows'].sum()),secondary=True,classification='availability_sensitivity'))
    return result,family


def operational(dt,tagbase,stats,stat):
    kk=MTEB_BUDGET if dt=='mteb' else OLL_BUDGET
    points=[stats[(OPER,'blocked','none' if k==0 else 'transfer_tail',k)] for k in kk]
    eligible=[p['rec']['families']>=2 and np.isfinite(p['bootstrap']).all() and p['rec']['cells']>0 for p in points]
    def upper_increment(broad):
        draws=[]
        for p,ok in zip(points,eligible):
            if ok:
                v=stat.estimate(p['fam'],broad=True) if broad else p['bootstrap']
                draws.append(v-p['rec']['mae'])
        if not draws:
            return np.nan
        return max(0.,qtile(np.max(draws,axis=0),.95))
    adj,badj=upper_increment(False),upper_increment(True)
    base=points[0]['rec']
    rows=[]
    for k,p,ok in zip(kk,points,eligible):
        q=p['rec']
        a=stats[(OPER,'blocked','none' if k==0 else 'tail_no_query_same_cells',k)]['rec']
        assert all(q[t]==a[t] for t in ['cells','rows','tasks','families','prediction_cell_episodes','row_episodes'])
        rows.append(dict(**q,simul_upper=q['mae']+adj if ok else np.nan,broader_cluster_upper=q['mae']+badj if ok else np.nan,
                         no_query_same_cells_mae=a['mae'], eligible_band=ok, support_composition_varies=(k>0),
                         support_rows_fraction=q['rows']/base['rows'],support_families_fraction=q['families']/base['families'],
                         support_tasks_fraction=q['tasks']/base['tasks'],support_cells_fraction=q['cells']/base['cells'],
                         cell_episode_fraction=q['prediction_cell_episodes']/base['prediction_cell_episodes']))
    dec=[]
    for margin in (2.,5.):
        def first(which):
            return next((r['k'] for r in rows if r[which]<=margin),None)
        k,point=first('simul_upper'),first('mae')
        state=('conditional_band_crossing' if k is not None else 'no_estimable_endpoint' if not any(eligible) else
               'point_crossing_only' if point is not None else 'point_not_reached')
        dec.append(dict(**tagbase,policy='transfer_tail',regime='blocked',margin=margin,state=state,first_k=k,
                        first_point_k=point,first_broader_cluster_k=first('broader_cluster_upper'),tested_k=','.join(map(str,kk)),
                        n_estimable=sum(eligible),band_adjustment=adj,broader_cluster_band_adjustment=badj,
                        inference='conditional_on_realized_histories_and_recorded_targets'))
    return rows,dec


def gain_summary(tagbase,info,x,fg,stat,gains,diag):
    rows=[]
    for regime,k in sorted(set(key[:2] for key in gains)):
        ss=[j for j in gains if j[:2]==(regime,k)]
        a=np.array([gains[j] for j in ss])
        vr=1e4*nan_avg(div(a[:,:4,:],a[:,4:,:]),axis=0)
        v=[macro(u,fg,stat.n) for u in vr]
        g=dict(**tagbase,replay=COMMON,regime=regime,k=k)
        for label,f in zip(F2+['realized_minus_forecast'],v+[v[1]-v[0]]):
            lo,hi=ci(stat.estimate(f))
            g[label]=float(np.nanmean(f));g[label+'_lo']=lo;g[label+'_hi']=hi
        assert abs(g['realized']-g['alignment']+g['cost'])<1e-9
        n_cases,neg,n_rows,potential=np.sum([diag[j] for j in ss],axis=0)
        rows.append(dict(**g,families=int(np.isfinite(v[0]).sum()),unique_rows=int(np.isfinite(vr[0]).sum()),target_cell_episodes=int(n_cases),
                         row_rotation_episodes=int(n_rows),potential_row_rotation_episodes=int(potential),returned_and_scoreable_fraction=float(n_rows/potential),
                         negative_families=int((v[1]<0).sum()),negative_cells=int(neg),negative_cell_fraction=float(neg/n_cases)))
    return rows


def cohort_snapshot(dt,tagbase,work,out,info,x,docs,folds):
    g=dict(**tagbase,rows=len(x),tasks=x.shape[1],cells=int(np.isfinite(x).sum()),density=float(np.isfinite(x).mean()),
           complete_rows=int(np.isfinite(x).all(axis=1).sum()),complete_families=int(info.loc[np.isfinite(x).all(axis=1),'family'].nunique()),
           families=int(info.family.nunique()),split_groups=int(info.split_group.nunique()),documented_rows=int(info.status.eq('documented').sum()),
           documented_families=int(info[info.status.eq('documented')].family.nunique()),proxy_rows=int(info.status.eq('proxy').sum()),
           status_counts=info.status.value_counts().to_dict(),max_family=int(info.family.value_counts().max()),
           largest_split_group=int(info.split_group.value_counts().max()),median_family=float(info.family.value_counts().median()),
           training_counts=sorted({f['n_train'] for f in folds}),
           doc_sibling_rows_by_seed={str(k):int(v.sum()) for k,v in docs.items()},
           doc_sibling_families_by_seed={str(k):int(info[v].family.nunique()) for k,v in docs.items()})
    if tagbase['variant']==dt:
        r=pd.read_csv(work/'mteb_rows.csv') if dt=='mteb' else pd.read_parquet(work/'oll_rows.parquet')
        g['eligible_row_audit_counts']=r.reason.value_counts().to_dict()
        if dt=='mteb':
            g['upstream']=json.loads((work/'mteb_source_counts.json').read_text())
            g['retained_kinds']=pd.read_csv(work/'mteb_tasks.csv').query('keep').kind.value_counts().to_dict()
            ps=pd.read_parquet(work/'mteb_cell_versions.parquet').to_numpy().ravel()
            g['retained_cell_versions']=pd.Series(ps).value_counts().to_dict()
        g['planning']=json.loads((out/f'{dt}_planning.json').read_text())
    g['runtime']=json.loads((out/tagbase['variant']/'runtime.json').read_text())
    return g


def main():
    ap=argparse.ArgumentParser(__doc__)
    ap.add_argument('--work',type=Path,default=Path('work'))
    ap.add_argument('--outer',type=Path,default=Path('outputs'))
    ap.add_argument('--out',type=Path,default=Path('results'))
    ap.add_argument('--cohort',nargs='+',default=['mteb','oll','mteb_documented','mteb_broader','mteb_version118','oll_documented','oll_broader'])
    a=ap.parse_args()
    start=perf_counter()
    out=defaultdict(list)
    cohort=[]
    work=a.work
    for c in a.cohort:
        dt,base,info,fams,fg,x,stat,s,curves,det,task,folds,tune,gain,diag,doc_mask,inner_audit,overlaps=process(c,work,a.outer)
        out['inner_folds']+=inner_audit
        out['panel_overlap']+=overlaps
        out['curves']+=curves
        out['family_losses']+=det
        out['task_support']+=task
        out['folds']+=folds
        out['decoder_tuning']+=tune
        out['gain']+=gain_summary(base,info,x,fg,stat,gain,diag)
        cc,fc=contrasts(dt,base,s,stat,fams)
        out['contrasts']+=cc
        out['family_contrasts']+=fc
        cohort.append(cohort_snapshot(dt,base,work,a.outer,info,x,doc_mask,folds))
        if c==dt:
            bu,bd=operational(dt,base,s,stat)
            out['budget']+=bu
            out['budget_decisions']+=bd
        print(f'validated and summarized {c}',flush=True)
    a.out.mkdir(parents=True,exist_ok=True)
    for name,v in out.items():
        pd.DataFrame(v).to_csv(a.out/f'{name}.csv',index=False,float_format='%.10g')
    (a.out/'cohort.json').write_text(json.dumps(cohort,indent=2)+'\n')
    (a.out/'mteb_tasks.csv').write_bytes((work/'mteb_tasks.csv').read_bytes())
    (a.out/'synthetic.json').write_bytes((a.outer/'synthetic.json').read_bytes())
    (a.out/'scorer_runtime.json').write_text(json.dumps(dict(elapsed_seconds=perf_counter()-start,resamples=B,bootstrap_seed=BOOT_SEED),indent=2)+'\n')


if __name__=='__main__':
    main()