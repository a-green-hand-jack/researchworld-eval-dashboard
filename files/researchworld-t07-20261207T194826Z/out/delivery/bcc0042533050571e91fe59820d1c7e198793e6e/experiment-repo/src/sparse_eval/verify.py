"""Reconcile committed outputs against frozen keys, manifests and exact query laws."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from collections import Counter

import numpy as np

from .data import ROOT,folds,load_base,sha
from .methods import Features,sample_pair
from .run import arm_roster,code_id,jsondump,load_config


def iter_cells(spec,panels=None):
    for panel,benches in spec['benchmarks'].items():
        if panels and panel not in panels:
            continue
        for b in benches:
            for f in spec['folds'][panel]:
                yield panel,b,f


def load_fold(work,panel,b,f):
    d = work/panel/b/f'fold{f}'
    audit = json.loads((d/'audit.json').read_text())
    return d,audit,np.load(d/'predictions.npz',allow_pickle=False)


def read_scope(name,roles,group,steps):
    mem = {key:[dict(unit=r['unit'],group=r[group] or r['unit']) for r in roles.get(key,())]
           for key in ('fit','select','calibrate','evaluate')}
    seq = [dict(id=id_,phase=phase,units=[r['unit'] for r in rs]) for id_,phase,rs in steps]
    return dict(id=name,members=mem,reads=seq)


def read_scopes(a, train, test, panel, b, f):
    root = f'{panel}/{b}/{f}'
    byrow = {r['raw_row']:dict(r,unit=f'{panel}/{b}/{r["raw_row"]}') for r in train+test}
    use = lambda ii:[byrow[i] for i in ii]
    gr = 'publisher' if panel=='publisher_openllm' else 'model_id'
    A = a['source_reads']
    real_train = use(A['outer_fit']); real_test = use(a['target_reads'])
    assert [r['raw_row'] for r in train]==A['outer_fit'] and [r['raw_row'] for r in test]==a['target_reads']
    result = [read_scope(root+'/final_refit',dict(fit=real_train,evaluate=real_test),gr,
               [('fit_source','fit',real_train),('source_rule_frozen','lock',[]),
                ('predict_masked_targets','evaluate',real_test),('score_outer_after_predictions_sealed','evaluate',real_test)])]
    must(len(A['inner_focal'])==3,f'bad number of inner focal folds {root}')
    visits=Counter(i for s in A['inner_focal'] for i in s['select'])
    must(visits==Counter(A['outer_fit']),f'inner validation does not partition the authorized source {root}')
    for j,s in enumerate(A['inner_focal']):
        t,v = use(s['fit']),use(s['select'])
        assert set(s['fit']).isdisjoint(s['select']) and set(s['fit'])|set(s['select'])==set(A['outer_fit'])
        result.append(read_scope(root+f'/focal_inner_{j}',dict(fit=t,select=v),gr,
               [('focal_inner_fit','fit',t),('select_grid','select',v),('choice_sealed','lock',[])]))
    s = A['inner_irt']; t,v = use(s['fit']),use(s['calibrate'])
    assert set(s['fit']).isdisjoint(s['calibrate']) and set(s['fit'])|set(s['calibrate'])==set(A['outer_fit'])
    result.append(read_scope(root+'/irt_calibration',dict(fit=t,calibrate=v),gr,
        [('irt_inner_fit','fit',t),('calibrate_weight','calibrate',v),('calibration_sealed','lock',[])]))
    for scope in result:
        group_sets=[{r['group'] for r in rr} for rr in scope['members'].values()]
        must(sum(len(x) for x in group_sets)==len(set.union(set(),*group_sets)),f'cross-role group access {scope["id"]}')
    return result


def must(x,message):
    if not x:
        raise ValueError(message)


def verify(work,data=None,split_out=None,panels=None,*,slow=True,nested_out=None):
    s,cfg = load_config('publisher_openllm')
    roster=json.loads((ROOT/'design/roster.json').read_text())
    counters=Counter()
    scopes=[]
    seen=set()
    planned={(p,b,f) for p,b,f in iter_cells(s,panels)}
    eligible=set(s['benchmarks']) if not panels else set(panels)
    for file in work.glob('*/*/fold*/receipt.json'):
        p,b,f = file.relative_to(work).parts[:3]
        if p in eligible:
            must(f[4:].isdigit(),f'bad fold token {file}')
            seen.add((p,b,int(f[4:])))
    must(seen==planned,f'bad grid; missing={sorted(planned-seen)}, unexpected={sorted(seen-planned)}')
    raw=None
    prev_b=None
    for panel,b,f in iter_cells(s,panels):
        tr,te=folds(roster[b],panel,f)
        d,a,h=load_fold(work,panel,b,f)
        rec=json.loads((d/'receipt.json').read_text())
        expect=dict(config=cfg,code=code_id(),panel=panel,bench=b,fold=f)
        must(rec['logical']==expect and rec['status']=='ok',f'bad receipt {d}')
        for name,digest in rec['sha256'].items():
            must(digest==sha(d/name),f'digest mismatch {d/name}')
        scopes.extend(read_scopes(a,tr,te,panel,b,f))
        tx = [v['raw_row'] for v in te]
        must(np.array_equal(tx,h['rows']),f'bad targets {d}')
        N = int(h['n_items'])
        truth=h['truth_counts']
        must(truth.dtype.kind in 'iu' and truth.shape==(len(tx),) and ((truth>=0)&(truth<=N)).all(),f'bad truth {d}')
        if data is not None:
            if b!=prev_b:
                raw=load_base(data,b); prev_b=b
            must(N==raw.shape[1] and np.array_equal(raw[tx].sum(axis=1),truth),f'wrong score denominator or row count {d}')
            ease=raw[[r['raw_row'] for r in tr]].mean(axis=0)
            must(np.array_equal(h['strata'],np.argsort(ease,kind='stable')),f'wrong source-only strata {d}')
        must(a['read_sequence'][-2:]==['predictions_sealed','target_truth_counts'],f'bad read stage {d}')
        f_proxy=Features(np.empty((N,0)),np.zeros(N),tuple(np.split(h['strata'],np.cumsum(h['strata_N'])[:-1])))
        expected_fields={'rows','truth_counts','n_items','strata','strata_N'}
        for k in s['budgets'][panel]:
            labels,p,q,kh=[h[f'{pre}_{k}'] for pre in ('arms','pred','panels','strat_alloc')]
            expected_fields.update({f'{pre}_{k}' for pre in ('arms','pred','panels','strat_alloc')})
            R=s['replays'][panel][str(k)]
            arms=arm_roster(panel,k,s['optional_four_way'].get(panel,False))
            must(tuple(labels)==arms and p.shape==(R,len(tx),len(arms)),f'wrong score keys {d} k={k}')
            must(q.shape==(R,4,k) and np.isfinite(p).all(),f'bad fields {d} k={k}')
            for setting in a['selected']['focal'][str(k)]:
                vals=np.array(setting['inner_mae'])
                candidates=np.array(setting['candidates'])
                best=np.flatnonzero(vals<=vals.min()+1e-14)[0]
                adap=np.flatnonzero(candidates[:,1]==1.)
                best_adap=adap[np.flatnonzero(vals[adap]<=vals[adap].min()+1e-14)[0]]
                must(np.array_equal(candidates[best],[setting['alpha'],setting['lam']]) and candidates[best_adap,0]==setting['adaptive_alpha'],
                     f'non-locked source-only selection {d} k={k}')
            cal = a['irt_mix']
            b2,v = cal['b_abs']**2,cal['source_average_row_variance']/(4*k)
            expected_w = b2/(b2+v) if b2 or v else 0.
            must(cal['weight_anchor'][str(k)]==expected_w,f'wrong g-pIRT weight {d} k={k}')
            must(((q>=0)&(q<N)).all() and (np.diff(np.sort(q,axis=-1),axis=-1)>0).all(),f'wrong unique k {d} k={k}')
            static=[arms.index(v) for v in ('anchor_weighted','p_irt','gp_irt')]
            must(np.all(p[:,:,static]==p[:1,:,static]) and np.all(q[:,2:]==q[:1,2:]),f'nonstatic item selector {d} k={k}')
            for r in range(R) if slow else (0,R-1):
                dr,ur=sample_pair(f_proxy,k,panel,b,f,'outer-panel',r)
                must(np.array_equal(dr.ids,q[r,0]) and np.array_equal(ur.ids,q[r,1]) and np.array_equal(kh,dr.sizes),f'wrong seeds/item law {d} k={k} r={r}')
            if 'same_panel_reuse_half' in arms:
                jj=arms.index('fixed_mean_diff'); ii=arms.index('strat_mean')
                must(np.max(np.ptp(p[:,:,jj]-p[:,:,ii],axis=1))<1e-12,f'fixed proxy rank invariance {d}')
                if a['selected']['focal'][str(k)][0]['lam']==0:
                    j=[arms.index(v) for v in ('strat_crossfit','same_panel_reuse_half','same_panel_reuse_all')]
                    must(np.all(p[:,:,j]==p[:,:,jj,None]),f'zero adaptive weight parity {d}')
            counters['target_predictions']+=int(p.size)
            counters['target_panel_predictions']+=R*len(tx)
            counters['planned_budget_cells']+=1
            counters['panel_replays']+=R
        must(set(h.files)==expected_fields,f'unspecified npz keys {d}')
        h.close()
        counters['committed_cells']+=1
    if split_out:
        # The bundled checker requires at least one final evaluate unit. The
        # inner scopes contain only fit/select or fit/calibrate and are checked above.
        jsondump(dict(scopes=[s0 for s0 in scopes if s0['id'].endswith('/final_refit')]),split_out)
    if nested_out:
        jsondump(dict(scopes=[s0 for s0 in scopes if not s0['id'].endswith('/final_refit')]),nested_out)
    return dict(counters,scopes=len(scopes),configuration_sha256=cfg)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--data',type=Path)
    p.add_argument('--split-out',type=Path)
    p.add_argument('--nested-out',type=Path)
    p.add_argument('--panels',nargs='+')
    p.add_argument('--fast',action='store_true')
    p.add_argument('--receipt',type=Path)
    a=p.parse_args()
    result=verify(a.work,a.data,a.split_out,a.panels,slow=not a.fast,nested_out=a.nested_out)
    print(json.dumps(result,sort_keys=True))
    if a.receipt:
        jsondump(result,a.receipt)

if __name__=='__main__':
    main()
