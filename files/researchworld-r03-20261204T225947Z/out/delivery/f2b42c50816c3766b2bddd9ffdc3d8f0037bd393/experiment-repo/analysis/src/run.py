"""Run locked statistics per dataset and seed; one self-contained trace per fit."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import platform
import resource
import time

import numpy as np
import pandas as pd

from design import (SEEDS, Replay, diversity_panel, folds, pooled_panel,
                    random_panels, rng, singleton_panel, targets_for, task_partitions, train_test)
from models import Covariance, historical_median, query_view
from tuning import row_losses, tune


def save_json(path, obj):
    path.write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n')


def no_query_pearson(x):
    # No-query fallback stays in fixed coordinates even when historical support is absent.
    return Covariance.fit(x)


def get_counts(case, panel, targets, mask, cov):
    nr = len(case)
    returned = np.isfinite(case[:,panel])
    masked = mask[:,targets]
    nt, nq = masked.sum(axis=1),returned.sum(axis=1)
    history = cov.pairs[np.ix_(panel,targets)]
    all_pairs = np.broadcast_to(np.ones(len(panel)),returned.shape).astype(float) @ history
    known_pairs = returned.astype(float) @ history
    return dict(n_targets=nt,n_returned=nq, unknown_target_count=(masked*(np.diag(cov.pairs)[targets]==0)).sum(axis=1),
                support_sum_attempted=(all_pairs*masked).sum(axis=1), support_n_attempted=nt*len(panel),
                support_sum_returned=(known_pairs*masked).sum(axis=1), support_n_returned=nt*nq)


class Trace:
    def __init__(self,x,chosen_test,cov,group,vg,sib,vsib,fit_keys):
        self.x = x
        self.mask = np.isfinite(x)
        self.empty = np.broadcast_to(cov.mean,x.shape)
        self.cov = cov
        self.row_fields = dict(row=chosen_test, family=group, verified_group=vg, siblings=sib, verified_siblings=vsib)
        self.keys = fit_keys
        self.scores, self.panels, self.gains, self.pred = [],[],[],[]

    def add(self,protocol,rotation,policy,decoder,k,draw,panel,target,features,estimate):
        shape = self.x.shape
        observed_targets = np.zeros(shape,dtype=bool)
        observed_targets[:,target] = self.mask[:,target]
        assert len(panel)==k and len(set(panel)&set(target))==0
        assert not np.isfinite(features[:,np.setdiff1d(np.arange(shape[1]),panel)]).any()
        assert np.isfinite(estimate[observed_targets]).all()
        idx = len(self.pred)
        self.pred.append(np.where(observed_targets,estimate,0.))
        err = np.where(observed_targets,estimate-self.x,0.)
        empty_err = np.where(observed_targets,self.empty-self.x,0.)
        meta = dict(**self.keys,protocol=protocol,rotation=rotation,policy=policy,decoder=decoder,k=k,draw=draw,pred_idx=idx)
        returned = (np.isfinite(features) @ (2**np.arange(shape[1],dtype=np.int64)))
        d = dict(**meta, **self.row_fields, **get_counts(features,panel,target,self.mask,self.cov),
                 returned_bits=returned,
                 sum_ae=np.abs(err).sum(axis=1),sum_se=(err**2).sum(axis=1),
                 empty_sum_ae=np.abs(empty_err).sum(axis=1),empty_sum_se=(empty_err**2).sum(axis=1),
                 unseen_count=len(target))
        self.scores.append(pd.DataFrame(d))
        self.panels.append(dict(**meta, panel=','.join(map(str,panel)),target=','.join(map(str,target)),
                                target_cells=int(observed_targets.sum()),returned_events=int(sum(d['n_returned'])),
                                distinct_returned_masks=int(len(np.unique(returned)))))

    def add_gain(self,rot,panel,t):
        # Compare the last selected pooled probe, same fully returned cases & scored cells before/after.
        s,j = panel[:-1],panel[-1]
        complete = np.isfinite(self.x[:,panel]).all(axis=1)
        take = complete & self.mask[:,t].any(axis=1)
        if not take.any():
            return
        z = self.x[take]
        before = self.cov.predict(query_view(z,s),s)
        after = self.cov.predict(query_view(z,panel),panel)
        post = self.cov.posterior(s)
        h = post[t,j]/post[j,j]
        rj = z[:,j]-before[:,j]
        rt = z[:,t]-before[:,t]
        upd = h*rj[:,None]
        scoremask = np.isfinite(rt)
        nt = scoremask.sum(axis=1)
        def total(a):
            return np.where(scoremask,a,0.).sum(axis=1)
        pg = total(post[t,j]**2/post[j,j])
        observed = total(rt**2-(z[:,t]-after[:,t])**2)
        alignment = total(2*rt*upd)
        cost = total(upd**2)
        err = observed-(alignment-cost)
        assert np.max(np.abs(err)) < 1e-10
        assert np.max(np.abs(after[:,t]-before[:,t]-upd)) < 1e-10
        self.gains.append(pd.DataFrame(dict(**self.keys,rotation=rot,k=len(panel),
                        **{key:value[take] for key,value in self.row_fields.items()},n_targets=nt,
                        predicted_gain=pg/nt,realized_gain=observed/nt,alignment=alignment/nt,update_cost=cost/nt,
                        identity_error=err/nt, added_probe=j)))

    def write(self,root):
        root.mkdir(parents=True,exist_ok=True)
        for name, data in [('row_cases',pd.concat(self.scores,ignore_index=True)),('panels',pd.DataFrame(self.panels))]:
            data.to_parquet(root/f'{name}.parquet',index=False,compression='zstd')
        if self.gains:
            pd.concat(self.gains,ignore_index=True).to_parquet(root/'gain_cases.parquet',index=False,compression='zstd')
        np.savez_compressed(root/'predictions.npz',prediction=np.asarray(self.pred),
                            truth=self.x,row=self.row_fields['row'],mean=self.cov.mean,cov=self.cov.cov,
                            pair_support=self.cov.pairs)


def one(y, model, panel, targets):
    return row_losses(np.clip(model.predict(query_view(y,panel),panel),0,1), y, targets)


def planning(replay, rot, k, vg, seed):
    # History only. Match case/rotation/draw and use the same eligible row and true-target masks.
    deltas = {}
    for scheme in ('row','blocked'):
        row_d = np.full((len(replay.data),len(rot)),np.nan)
        for (tr,te),model in zip(replay.inner[scheme],replay.fits[scheme],strict=True):
            for i,(a,t) in enumerate(rot):
                if len(a)<k:
                    continue
                y = replay.data[te]
                pp = pooled_panel(model,a,t,k)
                draws = random_panels(a,k,seed+120,i)
                rd = np.stack([one(y,model,p,t) for p in draws],axis=1)
                nonempty = np.isfinite(rd[:,-1])
                row_d[te[nonempty],i] = rd[nonempty].mean(axis=1) - one(y,model,pp,t)[nonempty]
        deltas[scheme] = row_d
    delta = pd.DataFrame(100*(deltas['row']-deltas['blocked'])).mean(axis=1).to_numpy()
    # Report dispersion over full effective lineage blocks with ≥1 explicitly verified row.
    f = pd.DataFrame(dict(delta=delta,family=replay.group,known=(vg!=''))).dropna()
    g = f.groupby('family').agg(delta=('delta','mean'),known=('known','max')).query('known')
    se = float(g.delta.std(ddof=1)) if len(g)>1 else None
    return dict(families=len(g),paired_family_sd_points=se,
                planning_halfwidth_points=(1.96*se/np.sqrt(len(g)) if se is not None else None))


def score_panel(trace, x, protocol, rot, policy, decoder, model, ks, path, target, draw=-1):
    for k in ks:
        panel = path[:k]
        assert len(panel)==k
        t = targets_for(target,np.arange(x.shape[1]),panel)
        q = query_view(x,panel)
        val = np.clip(model.predict(q,panel),0,1)
        trace.add(protocol,rot,policy,decoder,k,draw,panel,t,q,val)


def dense_masks(trace,x,rot,policy,cov,ks,path,target,seed,te):
    for k in ks:
        p = path[:k]
        keep_i = np.stack([rng(seed,4912,rot,int(row)).random(x.shape[1])>=.5 for row in te])
        keep_s = rng(seed,4913,rot).random(x.shape[1])>=.5
        for typ, keep in [('dense_independent',keep_i),('dense_structured',keep_s)]:
            case = query_view(np.where(keep,x,np.nan),p)
            val = np.clip(cov.predict(case,p),0,1)
            trace.add(typ,rot,policy,'cov',k,-1,p,target,case,val)


def int_list(a):
    return list(map(int,a))


def fit_and_score(dataset, seed, regime, fold, tr,te, x, labels, tasks, rot, output, full):
    start, cpu0 = time.perf_counter(), time.process_time()
    root = output/dataset/str(seed)/regime/str(fold)
    root.mkdir(parents=True,exist_ok=True)
    g = labels.family.to_numpy(str)
    vg = labels.verified_group.fillna('').to_numpy(str)
    xtrain, xtest = x[tr].copy(), x[te].copy()
    cov = Covariance.fit(xtrain)
    replay = Replay.fit(xtrain,g[tr],seed+73*(fold+1)) if regime=='blocked' or full else None
    sib = np.sum(g[te,None] == g[tr],axis=1)
    vsib = np.sum((vg[te,None] != '') & (vg[te,None] == vg[tr]),axis=1)
    if regime=='blocked':
        assert np.max(sib)==0 and np.max(vsib)==0
    fit_keys = dict(dataset=dataset,seed=seed,regime=regime,fold=fold)
    trace = Trace(xtest,te,cov,g[te],vg[te],sib,vsib,fit_keys)
    oll = dataset.startswith('oll')
    h = 2 if oll else 4
    dense = dataset=='mteb_dense'
    max_common = min(len(a) for a,_ in rot)
    grid = [k for k in ([0,1,2,3,4] if oll else [0,1,2,4,6,8]) if k<=max_common]
    assert h in grid
    tuning, plan, audits = [],None,[]
    other = {}
    if regime=='blocked' and full:
        # Compute before this fold gets any outer predictions.
        plan = planning(replay,rot,h,vg[tr],seed)
        other,tuning = tune(xtrain,g[tr],replay,rot,[1,h,max(grid)],seed)
    pool_time = time.process_time()
    for ri,(a,t) in enumerate(rot):
        target_scope = 'common'
        score_panel(trace,xtest,target_scope,ri,'mean','cov',cov,[0],[],t)
        q = np.full_like(xtest,np.nan)
        trace.add(target_scope,ri,'median','median',0,-1,[],t,q,np.broadcast_to(historical_median(xtrain),xtest.shape))
        cap = max(grid)
        pooled = pooled_panel(cov,a,t,cap)
        score_panel(trace,xtest,target_scope,ri,'pooled','cov',cov,grid[1:],pooled,t)
        trace.add_gain(ri,pooled[:h],t)
        for draw, panel in enumerate(random_panels(a,cap,seed,ri)):
            score_panel(trace,xtest,target_scope,ri,'random','cov',cov,grid[1:],panel,t,draw)
        if regime=='blocked':
            mean_,ma = replay.panel('blocked',a,t,cap,0.)
            tail,ta = replay.panel('blocked',a,t,cap,.5)
            ctrl,ca = replay.panel('row',a,t,cap,0.)
            for name,p,audit in [('family_mean',mean_,ma),('family_tail',tail,ta),('row_mean',ctrl,ca)]:
                score_panel(trace,xtest,target_scope,ri,name,'cov',cov,grid[1:],p,t)
                audits.append(dict(protocol=target_scope,rotation=ri,policy=name,steps=audit))
            for name,p in [('singleton',singleton_panel(cov,a,t,cap)),('diverse',diversity_panel(cov,a,cap))]:
                score_panel(trace,xtest,target_scope,ri,name,'cov',cov,grid[1:],p,t)
            for name,p in [('pooled',pooled),('family_tail',tail)]:
                for dec,model in other.items():
                    score_panel(trace,xtest,target_scope,ri,name,dec,model,grid[1:],p,t)
                if dense:
                    dense_masks(trace,xtest,ri,name,cov,grid[1:],p,t,seed,te)
    if regime=='blocked' and full:
        ks = [0,1,2,3,4] if oll else [0,1,2,4,6,8,12,16]
        ks = [k for k in ks if k<x.shape[1]]
        all_ = np.arange(x.shape[1])
        cap = max(ks)
        score_panel(trace,xtest,'budget',-1,'family_tail','cov',cov,[0],[],None)
        for policy,tt,weight in [('family_tail','blocked',.5),('family_mean','blocked',0.),('row_mean','row',0.)]:
            path, a = replay.panel(tt,all_,None,cap,weight)
            score_panel(trace,xtest,'budget',-1,policy,'cov',cov,ks[1:],path,None)
            audits.append(dict(protocol='budget',rotation=-1,policy=policy,steps=a))
        score_panel(trace,xtest,'budget',-1,'pooled','cov',cov,ks[1:],pooled_panel(cov,all_,None,cap),None)
        for draw,p in enumerate(random_panels(all_,cap,seed,-1)):
            score_panel(trace,xtest,'budget',-1,'random','cov',cov,ks[1:],p,None,draw)
    # Expose fit identity, allocation and all per-cell storage; no implicit inference from filenames.
    trace.write(root)
    save_json(root/'fit.json',dict(**fit_keys,train=int_list(tr),test=int_list(te),training_n=len(tr),test_n=len(te),
              inner_folds={sc:[dict(train=int_list(tr[it]),val=int_list(tr[iv])) for it,iv in its]
                           for sc,its in replay.inner.items()} if replay else {},
              targets=[dict(candidates=int_list(a),targets=int_list(t)) for a,t in rot], planning=plan,
              selector_audit=audits,tuning=tuning,elapsed_sec=time.perf_counter()-start,
              cpu_sec=time.process_time()-cpu0,tuning_and_fits_cpu_sec=pool_time-cpu0,
              max_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024))
    print(dataset,seed,regime,fold,'elapsed',round(time.perf_counter()-start,2),flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepared',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--dataset',required=True)
    p.add_argument('--seed',type=int,choices=SEEDS,required=True)
    p.add_argument('--one-fit',action='store_true',help='correctness/runtime smoke test; not delivery evidence')
    p.add_argument('--sensitivity',action='store_true',help='run controlled cov-only comparisons, no alt tuning or budget')
    a = p.parse_args()
    disk_name = 'mteb' if a.dataset=='mteb_related_tasks' else a.dataset
    x = np.load(a.prepared/f'{disk_name}_matrix.npy',allow_pickle=False)
    rows = pd.read_csv(a.prepared/f'{disk_name}_rows.csv')
    task = pd.read_csv(a.prepared/f'{disk_name}_roster.csv')
    rot = task_partitions(task.task.to_numpy(),task.task_type.to_numpy(),oll=a.dataset.startswith('oll'),
                          related=a.dataset=='mteb_related_tasks')
    f = folds(rows.family.to_numpy(),5,a.seed)
    for scheme in ['blocked','row']:
        for i,(tr,te) in enumerate(train_test(f[scheme],a.seed,scheme=='blocked')):
            fit_and_score(a.dataset,a.seed,scheme,i,tr,te,x,rows,task,rot,a.output,not a.sensitivity)
            if a.one_fit:
                return


if __name__ == '__main__':
    main()
