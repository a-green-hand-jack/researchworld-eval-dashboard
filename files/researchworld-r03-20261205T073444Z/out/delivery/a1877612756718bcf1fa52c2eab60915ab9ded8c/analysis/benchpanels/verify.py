"""Independent reconciliation of the case arrays, aggregate claims and fresh replay."""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.linalg import cho_factor, cho_solve
from threadpoolctl import threadpool_limits

from .data import Bank


def audit_one_fold(bank,path):
    raw=bank.scores
    hold=pd.read_parquet(path/'heldout.parquet')
    ids=hold.row.to_numpy()
    cases=pd.read_parquet(path/'cases.parquet')
    if 'truth' not in cases:
        cases['truth']=raw[cases.row.to_numpy(),cases.task.to_numpy()]
    returns=pd.read_parquet(path/'returns.parquet')
    panels=pd.read_parquet(path/'panels.parquet')
    with np.load(path/'train_masks.npz') as f:
        eligible,m,center,median,train,used=f['eligible'],f['C'],f['mu'],f['median'],f['train_rows'],f['used']
        assert set(train).isdisjoint(ids)
        assert len(ids)+len(train)==len(raw)
        assert np.linalg.eigvalsh(m)[0]>0
        assert np.array_equal(np.isfinite(raw[np.ix_(train,eligible)]),f['original'])
        assert not (used & ~f['original']).any()
        assert np.array_equal(f['pooled_counts'],used.astype(int).T@used.astype(int))
        moment_rows=np.where(used,raw[np.ix_(train,eligible)],np.nan)
        np.testing.assert_allclose(center,np.nanmean(moment_rows,axis=0),rtol=1e-14)
        np.testing.assert_allclose(median,np.nanmedian(moment_rows,axis=0),rtol=1e-14)
        if path.parent.name=='natural':
            assert np.array_equal(used,f['original'])
    # Directory suffix is bank/split/stress/fold.
    split=path.parent.parent.name
    if split!='familiar':
        copy=bank.rows
        for col in ['group','id','revision']:
            a,b=set(copy.iloc[train][col]),set(copy.iloc[ids][col])
            if col=='revision':
                a={z for z in a if len(z)==40}
            assert a.isdisjoint(b), (path,col)
    if split=='coarse':
        d=bank.rows.coarse_group
        assert set(d.iloc[train]).isdisjoint(d.iloc[ids])
    ix={j:i for i,j in enumerate(eligible)}
    panel_groups=dict(tuple(cases.groupby('panel_id',sort=False)))
    return_groups=dict(tuple(returns.groupby('panel_id',sort=False)))
    all_expected=0
    eps=0.
    for row in panels.itertuples(index=False):
        S,T=list(row.panel),list(row.targets)
        assert len(S)==len(set(S))==row.k and len(T)==len(set(T))>0
        assert not set(S)&set(T), (path,row)
        if row.block=='@complement':
            assert set(S+T)==set(eligible)
        else:
            assert set(T)==set(j for j in eligible if bank.tasks.block.iloc[j]==row.block)
        ret=return_groups[row.panel_id]
        assert np.array_equal(ret.row,ids)
        obs=np.isfinite(raw[np.ix_(ids,S)])
        mask=np.zeros(len(ids),dtype=np.uint64)
        for j,k in enumerate(S):
            mask[obs[:,j]] |= np.uint64(1)<<np.uint64(k)
        assert np.array_equal(ret.returned_mask,mask)
        assert np.array_equal(ret.n_returns,obs.sum(axis=1))
        tr=raw[np.ix_(ids,T)]
        u,v=np.where(np.isfinite(tr))
        assert np.array_equal(ret.n_targets,np.isfinite(tr).sum(axis=1))
        if not len(u):
            assert row.panel_id not in panel_groups
            continue
        ans=np.broadcast_to(center[[ix[i] for i in T]],tr.shape).copy()
        if row.selector=='centre_median':
            ans[...] = median[[ix[i] for i in T]]
        else:
            for q in np.unique(mask):
                sample=np.flatnonzero(mask==q)
                cols=[j for j in S if (int(q)>>j)&1]
                a=[ix[j] for j in cols]
                b=[ix[j] for j in T]
                if cols:
                    A=cho_factor(m[np.ix_(a,a)],check_finite=True,lower=True)
                    W=cho_solve(A,m[np.ix_(a,b)])
                    ans[sample] += (raw[np.ix_(ids[sample],cols)]-center[a])@W
        perd=panel_groups[row.panel_id]
        for kind,z in perd.groupby('predictor',sort=False):
            vals=z.raw_prediction.to_numpy()
            assert np.array_equal(z.row,ids[u])
            assert np.array_equal(z.task,np.asarray(T)[v])
            np.testing.assert_array_equal(z.truth,tr[u,v])
            assert np.isfinite(vals).all()
            if kind in {'affine','centre_median'}:
                delta=float(np.max(np.abs(ans[u,v]-vals)))
                eps=max(eps,delta)
                np.testing.assert_allclose(ans[u,v],vals,atol=3e-9,rtol=2e-10)
            all_expected+=len(u)
    assert all_expected==len(cases)
    return dict(path='/'.join(path.parts[-4:]),case_records=len(cases),panel_records=len(panels),
                n_heldout=len(ids),max_affine_recomputation_difference=eps)


def compare_replay(first,second):
    stable=['cases.parquet','returns.parquet','panels.parquet','fits.parquet','centers.parquet','train_masks.npz',
            'heldout.parquet','exact_train.parquet','scenarios.parquet','tuning.parquet']
    res=[]
    for p in sorted(first.glob('*/*/*/fold*/DONE.json')):
        here=p.parent
        there=second/here.relative_to(first)
        for part in stable:
            a,b=here/part,there/part
            assert a.exists()==b.exists(), (a,b)
            if not a.exists():
                continue
            if part.endswith('.npz'):
                with np.load(a) as aa,np.load(b) as bb:
                    assert aa.files==bb.files
                    for k in aa.files:
                        np.testing.assert_array_equal(aa[k],bb[k])
            else:
                pd.testing.assert_frame_equal(pd.read_parquet(a),pd.read_parquet(b),check_exact=True)
        ma,mb=(json.loads(q.read_text()) for q in (p,there/'DONE.json'))
        for k in ['timings','wall_seconds','cpu_seconds']:
            ma.pop(k);mb.pop(k)
        assert ma==mb
        res.append('/'.join(here.parts[-4:]))
    return res


def independently_compute(summary,raw,prepared):
    """Compute key means and quantiles through plain per-model sums over T and fold cases."""
    curves=pd.read_csv(summary/'curves.csv')
    effects=pd.read_csv(summary/'effects.csv')
    expected={}
    for name in ['mteb','open']:
        bank=Bank.load(prepared,name)
        actual=curves.query('bank==@name and split=="group" and stress=="natural" and stratum=="all" and predictor=="affine"')
        groups=bank.rows.group.to_list()
        metric=bank.tasks[['lower','upper']].to_numpy()
        accu={}
        for path in sorted((raw/name/'group'/'natural').glob('fold*')):
            pl=pd.read_parquet(path/'panels.parquet')
            pl=pl.loc[pl.selector.isin(['pooled','mean','max'])].set_index('panel_id')
            ds=pd.read_parquet(path/'cases.parquet')
            if 'truth' not in ds:
                ds['truth']=bank.scores[ds.row.to_numpy(),ds.task.to_numpy()]
            ds=ds.loc[ds.predictor.eq('affine')&ds.panel_id.isin(pl.index)]
            for panel,d in ds.groupby('panel_id'):
                s,b,k=pl.loc[panel,['selector','block','k']]
                key=s,'deployment' if b=='@complement' else 'fixed',k
                fresh=accu.setdefault(key,{})
                for r,t,y,pred in zip(d.row,d.task,d.truth,d.raw_prediction,strict=True):
                    row=fresh.setdefault(r,[0.,0])
                    lo,hi=metric[t]
                    row[0]+=abs(y-max(lo,min(hi,pred)))
                    row[1]+=1
        for (s,b,k),value in sorted(accu.items()):
            gsum={}
            for row,(loss,n) in value.items():
                bucket=gsum.setdefault(groups[row], [0.,0])
                bucket[0]+=loss/n
                bucket[1]+=1
            ma={g:tot/n for g,(tot,n) in gsum.items()}
            avg=float(sum(ma.values())/len(ma))
            x=actual.query('selector==@s and protocol==@b and k==@k')
            assert len(x)==1
            np.testing.assert_allclose(x.mae.item(),avg,atol=1e-10)
            assert x.n_cells.item()==sum(v[1] for v in value.values())
            expected[name,s,b,k]=ma
        a=expected[name,'max','fixed',2]; b=expected[name,'mean','fixed',2]
        assert a.keys()==b.keys()
        dif=float(np.mean([a[g]-b[g] for g in a]))
        dx=float(np.quantile(list(a.values()),.9)-np.quantile(list(b.values()),.9))
        z=effects.query('bank==@name and split=="group" and stress=="natural" and protocol=="fixed" and stratum=="all" and k==2 and selector=="max" and reference=="mean" and predictor=="affine"')
        assert len(z)==1
        np.testing.assert_allclose([z.delta_mae.item(),z.delta_q90.item()],[dif,dx],atol=1e-10)
    audit=pd.read_csv(summary/'disagreement.csv')
    ix=['bank','split','stress','fold','block','k','selector','reference']
    audit=audit.set_index(ix)
    count=0
    for p in sorted(raw.glob('*/*/*/fold*/DONE.json')):
        path=p.parent
        bank,split,stress,fold=path.parts[-4:]
        planned=pd.read_parquet(path/'panels.parquet')
        planned=planned.loc[planned.selector.isin(['pooled','mean','max'])].set_index(['block','k','selector'])
        returned=pd.read_parquet(path/'returns.parquet').set_index('panel_id')
        block_budgets=planned.index.droplevel('selector').unique()
        for block,k in block_budgets:
            for a,b in [('max','mean'),('mean','pooled'),('max','pooled')]:
                pa=planned.loc[block,k,a];pb=planned.loc[block,k,b]
                x=returned.loc[pa.panel_id].set_index('row')
                y=returned.loc[pb.panel_id].set_index('row').reindex(x.index)
                actual=np.asarray(x.returned_mask)!=np.asarray(y.returned_mask)
                labels=(np.asarray(x.n_targets)>0)&(np.asarray(y.n_targets)>0)
                fit=audit.loc[(bank,split,stress,int(fold[4:]),block,k,a,b)]
                assert int(fit.n_models)==len(x)
                assert bool(fit.plan_diff)==(set(pa.panel)!=set(pb.panel))
                assert int(fit.n_diff_returns)==int(actual.sum())
                assert int(fit.n_models_each_has_targets)==int(labels.sum())
                assert int(fit.n_diff_each_has_targets)==int((actual&labels).sum())
                count+=1
    assert count==len(audit)
    return dict(verified_primary_curves=len(expected),verified_primary_pair_and_q90=2,
                verified_disagreement_records=count)


def compare_summaries(first,second):
    checked=[]
    for p in sorted(first.glob('*.csv')):
        if p.name=='timing.csv':
            continue
        pd.testing.assert_frame_equal(pd.read_csv(p),pd.read_csv(second/p.name),
                                      check_exact=False,atol=1e-11,rtol=1e-13)
        checked.append(p.name)
    for p in sorted(first.glob('*.parquet')):
        pd.testing.assert_frame_equal(pd.read_parquet(p),pd.read_parquet(second/p.name),check_exact=True)
        checked.append(p.name)
    return dict(tables=checked,csv_atol=1e-11,csv_rtol=1e-13,parquet_exact=True)


def hand_check():
    # Three unequal groups: cells vs row vs group all differ. Q90(group differences)
    # is not the difference of Q90s even at identical paired cases.
    a=([0.,8.],[9.],[14.]);b=([2.,4.],[16.],[6.])
    x,y=[sum(v)/len(v) for v in a],[sum(v)/len(v) for v in b]
    assert np.mean(x)!=np.mean(list(itertools.chain.from_iterable(a)))
    assert not np.isclose(np.quantile(x,.9)-np.quantile(y,.9),np.quantile(np.subtract(x,y),.9))
    # Giving each scorable draw one vote differs from weighting by its number of targets.
    complement_draw_errors=([0.,0.,0.],[8.])
    assert np.mean([np.mean(x) for x in complement_draw_errors])==4.
    assert np.mean(list(itertools.chain.from_iterable(complement_draw_errors)))==2.


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('prepared',type=Path)
    p.add_argument('cases',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--summary',type=Path)
    p.add_argument('--replay',type=Path)
    p.add_argument('--fresh-summary',type=Path)
    p.add_argument('--bank',choices=['mteb','open'])
    a=p.parse_args()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    res={}
    with threadpool_limits(limits=1):
        hand_check()
        if a.replay:
            res['identical_complete_replay']=compare_replay(a.cases,a.replay)
        elif a.fresh_summary:
            if a.summary is None:
                p.error('--fresh-summary requires --summary')
            res.update(compare_summaries(a.summary,a.fresh_summary))
        elif a.summary:
            res.update(independently_compute(a.summary,a.cases,a.prepared))
        else:
            if a.bank is None:
                p.error('--bank required for case-by-case audit')
            bank=Bank.load(a.prepared,a.bank)
            z=[]
            for path in sorted((a.cases/a.bank).glob('*/*/fold*/DONE.json')):
                z.append(audit_one_fold(bank,path.parent));print(z[-1],flush=True)
            assert len(z)==(30 if a.bank=='mteb' else 15)
            res['case_audit']=z
    a.out.write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    main()
