"""Reduce saved, disjoint held-out folds. No fitting in this script."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import resource
import time

import numpy as np
from scipy.stats import kendalltau, rankdata
from threadpoolctl import threadpool_limits

from run import BUDGETS, OPEN, HELM, REPS, FOLDS, METHODS

BOOT = 10000
BOOT_SEED = 818371
PRIMARY = ('greedy','strat','aipw')
MARGIN = .5
LABELS = ('mae','mse','spearman','kendall','close','wide')


def finite_mean(a, axis):
    n = np.sum(np.isfinite(a), axis=axis)
    return np.divide(np.nansum(a, axis=axis), n, where=n>0, out=np.full(n.shape,np.nan))


def rank_stats(y, pred):
    """Input shape (rep, method, target). Rounding is only for numerical ties."""
    y = np.round(y, 12)
    p = np.round(pred, 12)
    gy = rankdata(y); gy -= gy.mean()
    g = rankdata(p, axis=-1); g -= g.mean(axis=-1,keepdims=True)
    den = np.linalg.norm(g,axis=-1)*np.linalg.norm(gy)
    rho = np.divide(g@gy, den, where=den>0, out=np.full(den.shape,np.nan))
    tau = np.empty_like(rho)
    for idx in np.ndindex(rho.shape):
        tau[idx] = kendalltau(y,p[idx],variant='b').statistic
    a,b = np.triu_indices(len(y),k=1)
    gap = y[a]-y[b]
    close = (np.abs(gap)>0) & (np.abs(gap)<.01-1e-12)
    wide = np.abs(gap)>=.01-1e-12
    def pair(mask):
        if np.any(mask):
            s = np.sign(p[...,a[mask]] - p[...,b[mask]]) * np.sign(gap[mask])
            return (s.mean(axis=-1) + 1)/2
        return np.full(rho.shape,np.nan)
    return np.stack([rho,tau,pair(close),pair(wide)],axis=-1), int(close.sum()), int(wide.sum())


def check(z,k,reps):
    N = z['input_shape'][1]
    assert len(set(z['ids'])) == len(z['ids']) == len(z['truth'])
    assert not set(z['train_rows']) & set(z['target_rows'])
    names = tuple(z[f'methods_{k}'])
    assert names == tuple(m for m in METHODS if k==32 or m not in ('audit25','audit75'))
    assert z[f'pred_{k}'].shape == (reps,len(names),len(z['ids']))
    assert np.isfinite(z[f'pred_{k}']).all()
    assert abs(z[f'anchor_weights_{k}'].sum()-1)<1e-10
    panels = {'srs':z['uniform'][:,:k],'anchor':z[f'anchor_panel_{k}'],'greedy':z['greedy_panel'][:k]}
    for name in ('strat','audited','audit25','audit75'):
        if name in names:
            P = z[f'panel_{name}_{k}']; panels[name]=P
            ns = z[f'allocation_{name}_{k}']; sizes=z[f'sizes_{name}_{k}']; c=k-ns.sum()
            assert P.shape==(reps,k) and len(ns)==len(sizes) and np.all(ns<=sizes)
            assert sizes.sum()+c==N and np.all(P[:,:c]==z['greedy_panel'][:c])
    for p in panels.values():
        assert p.shape[-1]==k and np.min(p)>=0 and np.max(p)<N and np.all(np.diff(np.sort(p,axis=-1),axis=-1)>0)
    return names


def measure(paths, protocol, dataset, dev=False):
    zs = []
    for f,p in enumerate(paths):
        with np.load(p) as z:
            assert (str(z['protocol']),str(z['dataset']),int(z['fold']),bool(z['dev'])) == (protocol,dataset,f,dev)
            zs.append({key:z[key] for key in z.files})
    assert len(zs)==(1 if dev else FOLDS)
    first=zs[0]
    ids = np.concatenate([z['ids'] for z in zs]); groups = np.concatenate([z['groups'] for z in zs]);
    allrows=np.concatenate([z['target_rows'] for z in zs]); truth=np.concatenate([z['truth'] for z in zs]);
    assert len(np.unique(ids))==len(np.unique(allrows))==len(truth)
    if not dev:
        assert len(ids)==int(first['retained'])
        for z in zs:
            assert set(np.concatenate((z['train_rows'],z['target_rows'])))==set(allrows)
            if protocol in ('org','nonzero'):
                assert set(z['groups']).isdisjoint(groups[np.isin(allrows,z['train_rows'])])
    info = dict(protocol=protocol,dataset=dataset,input_rows=int(first['input_shape'][0]),
                items=int(first['input_shape'][1]),retained=int(first['retained']),
                namespaces=int(first['retained_groups']) if dataset in OPEN else None,
                zeros_before=int(first['zeros_before_filter']),zeros_retained=int(np.sum(truth==0)),
                min_source=min(len(z['train_rows']) for z in zs),max_source=max(len(z['train_rows']) for z in zs),
                min_target=min(len(z['target_rows']) for z in zs),max_target=max(len(z['target_rows']) for z in zs))
    by_k = {}
    for k in BUDGETS:
        rs=[]; nclose=nwide=0; data=[]; variances={}
        reps = len(first[f'pred_{k}']) if dev else REPS
        for z in zs:
            names = check(z,k,reps)
            pred=z[f'pred_{k}']; y=z['truth']; data.append(pred-y)
            rank, nc,nw=rank_stats(y,pred)
            rs.append(rank); nclose+=nc; nwide+=nw
            for name in names:
                if f'var_{name}_{k}' in z:
                    variances.setdefault(name,[]).append(z[f'var_{name}_{k}'])
        error=np.concatenate(data,axis=2)
        rs=np.stack(rs)
        r=finite_mean(rs,axis=0)
        drawwise=np.concatenate([np.stack([abs(error).mean(axis=2),np.square(error).mean(axis=2)],axis=-1),r],axis=-1)
        by_k[k]=dict(names=names,error=error,draw=drawwise,undefined=np.isnan(rs).sum(axis=(0,1)),
                     close_pairs=nclose,wide_pairs=nwide,variances={key:np.concatenate(v) for key,v in variances.items()})
    return info, ids, groups, by_k


def summarize_draw(draw):
    res={}
    for label, a in zip(LABELS,draw.T):
        if label=='mse':
            res['rmse_pp']=100*np.sqrt(np.mean(a)); continue
        scale=100 if label=='mae' else 1
        suffix='_pp' if label=='mae' else ''
        x=a[np.isfinite(a)]; res[label+suffix]=scale*x.mean() if len(x) else np.nan
        res[label+'_mcse'+suffix]=scale*x.std(ddof=1)/np.sqrt(len(x)) if len(x)>1 else np.nan
    return res


def contrasts(entries,k=32):
    keys = list(entries); sample=entries[keys[0]][3][k]
    idx=sample['names'].index('audited')
    refs=[sample['names'].index(m) for m in PRIMARY]
    loss=[100*(abs(entries[d][3][k]['error'][:,idx,None,:])-abs(entries[d][3][k]['error'][:,refs,:])) for d in keys]
    theta=np.stack([l.mean(axis=2) for l in loss]).mean(axis=0)
    estimate=theta.mean(axis=0); se=theta.std(axis=0,ddof=1)/np.sqrt(len(theta))
    bounds={}
    for typ,col in [('namespace',2),('row_id',1)]:
        labels=np.unique(np.concatenate([entries[d][col] for d in keys]))
        rng = np.random.default_rng(BOOT_SEED+col)
        W=rng.multinomial(len(labels), np.ones(len(labels))/len(labels), size=BOOT)
        v=np.zeros((BOOT,len(PRIMARY)))
        for d,L in zip(keys,loss):
            ii=np.searchsorted(labels,entries[d][col]); w=W[:,ii].astype(float)
            wsum=w.sum(axis=1)
            assert np.min(wsum)>0
            v+=(w @ L.mean(axis=0).T)/wsum[:,None]/len(keys)
        bounds[typ] = (len(labels), np.quantile(v,[.05/(2*len(PRIMARY)),1-.05/(2*len(PRIMARY))],axis=0))
    for j, name in enumerate(PRIMARY):
        for typ,(units,ci) in bounds.items():
            lo,hi=ci[:,j]
            decision=('audited materially better' if hi < -MARGIN else 'audited materially worse' if lo > MARGIN
                      else 'inside margins' if lo > -MARGIN and hi < MARGIN else 'unresolved materiality')
            yield dict(protocol='org',budget=k,method='audited',reference=name,endpoint='mae_pp',
                       estimate=estimate[j],mcse=se[j],lower=lo,upper=hi,margin=MARGIN,decision=decision,
                       unit=typ,units=units,targets=sum(len(z[1]) for z in entries.values()),benchmarks=len(keys),
                       confidence=1-.05/len(PRIMARY),boot_reps=BOOT,panel_draws=len(theta))


def csv_out(path, rows):
    assert rows
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--raw',default='results/raw'); cli.add_argument('--out',default='results/summary')
    cli.add_argument('--dev',action='store_true'); args=cli.parse_args()
    start=time.perf_counter(); cpu=time.process_time()
    raw=Path(args.raw); dest=Path(args.out); dest.mkdir(parents=True,exist_ok=True)
    protocols={'org':OPEN,'row':OPEN,'helm':HELM,'nonzero':('openllm_math',)} if not args.dev else {'org':('arc_challenge','mmlu_pro')}
    fs=range(1 if args.dev else FOLDS)
    expected={raw/f'{p}-{d}-{f}.npz' for p,ds in protocols.items() for d in ds for f in fs}
    assert expected==set(raw.glob('*.npz'))
    allres = {p:{d:measure([raw/f'{p}-{d}-{f}.npz' for f in fs],p,d,args.dev) for d in ds} for p,ds in protocols.items()}
    rows=[]; macro=[]; vr=[]; db=[]; rt=[]
    for p, entries in allres.items():
        for k in BUDGETS:
            zs = [entry[3][k] for entry in entries.values()]
            for i,m in enumerate(zs[0]['names']):
                assert all(z['names'][i]==m for z in zs)
                for (d,(info,ids,groups,_)), z in zip(entries.items(),zs):
                    e=z['error'][:,i,:]
                    rows.append(dict(protocol=p,dataset=d,budget=k,method=m,targets=len(ids),folds=len(fs),
                                     draws=len(e),signed_bias_pp=100*e.mean(),mean_abs_seedmean_pp=100*abs(e.mean(0)).mean(),
                                     undefined_rank=int(z['undefined'][i,0]),close_pairs=z['close_pairs'],wide_pairs=z['wide_pairs'],
                                     **summarize_draw(z['draw'][:,i,:])))
                dr=finite_mean(np.stack([z['draw'][:,i,:] for z in zs]),axis=0)
                macro.append(dict(protocol=p,budget=k,method=m,datasets=len(zs),draws=len(dr),
                                  targets=sum(len(entry[1]) for entry in entries.values()),**summarize_draw(dr)))
                if m in zs[0]['variances']:
                    v=np.concatenate([z['variances'][m] for z in zs]);
                    for d,z in zip(entries,zs):
                        v=z['variances'][m]; e=z['error'][:,i,:]
                        vr.append(dict(protocol=p,dataset=d,budget=k,method=m,targets=len(v),
                                       design_mse_pp2=10000*v.mean(),recall_mse_pp2=10000*np.mean(e**2),
                                       mean_signed_mc_z= np.mean(e.mean(0))/(np.sqrt(np.mean(v)/len(e)) or 1)))
            if k==32:
                j=zs[0]['names'].index('audited')
                dr=np.stack([z['draw'] for z in zs]).mean(axis=0)
                for m in ('greedy','strat','aipw','core_survey'):
                    i=zs[0]['names'].index(m)
                    for label,l in zip(LABELS[2:],range(2,len(LABELS))):
                        delta=dr[:,j,l]-dr[:,i,l]; delta=delta[np.isfinite(delta)]
                        rt.append(dict(protocol=p,budget=k,method='audited',reference=m,metric=label,
                                       draws=len(delta),contrast=delta.mean() if len(delta) else np.nan,
                                       mcse=delta.std(ddof=1)/np.sqrt(len(delta)) if len(delta)>1 else np.nan))
    for path,records in [('dataset.csv',rows),('macro.csv',macro),('variance.csv',vr),('rank_mc.csv',rt),
                         ('support.csv',[e[0] for ents in allres.values() for e in ents.values()])]:
        csv_out(dest/path,records)
    if not args.dev:
        csv_out(dest/'primary.csv',list(contrasts(allres['org'])))
    coverage=dict(shards=len(expected), metric_rows=len(rows), macro_rows=len(macro),
                  elapsed_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu,
                  max_hwm_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(coverage))


if __name__=='__main__':
    with threadpool_limits(limits=1):
        main()
