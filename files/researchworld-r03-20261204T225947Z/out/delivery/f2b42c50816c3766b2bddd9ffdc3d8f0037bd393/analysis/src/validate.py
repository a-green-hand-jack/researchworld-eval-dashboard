"""Audit every fit, panel, prediction score, dimensional endpoint and information barrier."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
import pandas as pd

from models import Covariance, query_view


def parse(val):
    return [int(s) for s in val.split(',') if s]


def require_same(x,y,context):
    if not np.array_equal(x,y,equal_nan=True):
        raise AssertionError(context)


def verify(path, x, groups, name, seed, regime, fold):
    key = name, seed, regime, fold
    meta = json.loads((path/'fit.json').read_text())
    tr,te = [np.array(meta[z]) for z in ('train','test')]
    assert len(np.intersect1d(tr,te))==0
    if regime=='blocked':
        assert not set(groups[tr])&set(groups[te])
    for inn, folds in meta['inner_folds'].items():
        v = []
        sizes = set()
        for h in folds:
            a,b = map(np.asarray,[h['train'],h['val']])
            assert not set(a)&set(b) and set(a)|set(b) <= set(tr)
            if inn=='blocked':
                assert not set(groups[a])&set(groups[b])
            sizes.add(len(a)); v.extend(b.tolist())
        assert len(sizes)==1 and sorted(v)==tr.tolist()
    if meta['inner_folds']:
        ib,ir=meta['inner_folds']['blocked'],meta['inner_folds']['row']
        assert [len(s['train']) for s in ib] == [len(s['train']) for s in ir]
        assert [len(s['val']) for s in ib] == [len(s['val']) for s in ir]
    tab=pd.read_parquet(path/'panels.parquet')
    rows=pd.read_parquet(path/'row_cases.parquet')
    scores=rows.groupby('pred_idx',sort=False)
    shape_n=len(te)
    x_, paths_n, cells_n = x[te],0,0
    train = Covariance.fit(x[tr])
    with np.load(path/'predictions.npz',allow_pickle=False) as pack:
        require_same(x_,pack['truth'],('truth join',key))
        require_same(te,pack['row'],('row join',key))
        require_same(train.pairs,pack['pair_support'],('pair matrix barrier',key))
        require_same(train.mean,pack['mean'],('mean barrier',key))
        pred = pack['prediction']
        assert pred.shape == (len(tab),*x_.shape)
        check = defaultdict(list)
        for r in tab.itertuples(index=False):
            panel,target = parse(r.panel),parse(r.target)
            assert len(panel)==r.k and not set(panel)&set(target)
            assert np.all((np.array(panel)>=0)&(np.array(panel)<x_.shape[1]))
            if r.protocol=='budget':
                assert sorted(panel+target)==list(range(x_.shape[1]))
            else:
                p = meta['targets'][r.rotation]
                assert target==p['targets'] and set(panel)<=set(p['candidates'])
            case = scores.get_group(r.pred_idx)
            require_same(case.row.to_numpy(),te,(key,r.pred_idx,'row key'))
            bits = case.returned_bits.to_numpy(dtype=np.int64)
            got = ((bits[:,None] >> np.arange(x_.shape[1],dtype=np.int64)) & 1).astype(bool)
            cohort_probe = np.isfinite(query_view(x_,panel))
            if r.protocol not in {'dense_independent','dense_structured'}:
                require_same(cohort_probe,got,(key,r.pred_idx,'intention to query'))
            else:
                assert np.all(~got|cohort_probe)
            nt, val, est = np.isfinite(x_[:,target]),x_[:,target],pred[r.pred_idx][:,target]
            require_same(nt.sum(axis=1),case.n_targets.to_numpy(),(key,r.pred_idx,'target denominator'))
            require_same(got.sum(axis=1),case.n_returned.to_numpy(),(key,r.pred_idx,'probe count'))
            assert np.max(est)<=1 and np.min(est)>=0
            # A sum over the sliced target vector may use a different FP64 reduction tree
            # than the scorer's full-width row containing intervening zeros.
            for tag,value,expected in [('row AE',np.abs(val-est),case.sum_ae),('row SE',(val-est)**2,case.sum_se),
                                       ('matched zero AE',np.abs(val-train.mean[target]),case.empty_sum_ae),
                                       ('matched zero SE',(val-train.mean[target])**2,case.empty_sum_se)]:
                np.testing.assert_allclose(np.where(nt,value,0.).sum(axis=1),expected.to_numpy(),
                                           rtol=1e-13,atol=1e-14,err_msg=str((key,r.pred_idx,tag)))
            if r.decoder=='cov':
                a=np.clip(train.predict(np.where(got,x_,np.nan),panel)[:,target],0,1)
                np.testing.assert_allclose(a[nt],est[nt],rtol=1e-10,atol=1e-11)
            check[(r.protocol,r.rotation,r.policy,r.decoder,r.draw)].append((r.k,panel))
            cells_n += int(nt.sum()); paths_n+=1
        for block in check.values():
            block.sort()
            assert all(aa == bb[:k] for (k,aa),(_,bb) in zip(block,block[1:]))
    return dict(train_n=len(tr),test=te,paths_n=paths_n,cells_n=cells_n)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepared',type=Path,required=True)
    p.add_argument('--runs',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--datasets',nargs='+',required=True)
    a=p.parse_args()
    all_=[]
    for ds in a.datasets:
        dn='mteb' if ds=='mteb_related_tasks' else ds
        x=np.load(a.prepared/f'{dn}_matrix.npy',allow_pickle=False)
        g=pd.read_csv(a.prepared/f'{dn}_rows.csv').family.to_numpy()
        total=defaultdict(int)
        per=defaultdict(list)
        for f in sorted((a.runs/ds).glob('*/*/*/fit.json')):
            root=f.parent
            fold,reg,seed=int(root.name),root.parent.name,int(root.parent.parent.name)
            data=verify(root,x,g,ds,seed,reg,fold)
            total['paths']+=data['paths_n']; total['cell_events']+=data['cells_n']; total['fits']+=1
            per[seed,reg].append((fold,data['train_n'],data['test']))
        from design import SEEDS
        assert set(per)=={(s,r) for s in SEEDS for r in ('blocked','row')}
        for seed in SEEDS:
            a0,b=per[seed,'blocked'],per[seed,'row']
            for rr in (a0,b):
                assert len(rr)==5 and sorted(np.concatenate([t for _,_,t in rr]).tolist())==list(range(len(x)))
            assert [(f,n,len(t)) for f,n,t in a0]==[(f,n,len(t)) for f,n,t in b]
        all_.append(dict(dataset=ds,status='pass',**total))
        print(all_[-1],flush=True)
    a.output.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(all_).to_csv(a.output/'validation.csv',index=False)


if __name__=='__main__':
    main()
