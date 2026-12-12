"""Held-out-row backtests; outputs row-level losses, panels, and fitted diagnostics."""
from collections import defaultdict
import json
from pathlib import Path
import resource
import time
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.model_selection import GroupKFold, KFold
from model import cond, exact, fit_gaussian, greedy, knn, predict, rank_one

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data'
OUT = ROOT/'outputs'
SEED = 44026
NRANDOM = 24
STRESS_REPS = 5
DATASETS = ['mteb','helm','oll']
BASES = ['Trace','Variance','Transfer','Random','Rank1','MeanFill','KNN','NoInfo']


def load(name):
    s = pd.read_csv(DATA/f'{name}_scores.csv',index_col='model',float_precision='round_trip')
    meta = pd.read_csv(DATA/f'{name}_meta.csv',index_col='model',keep_default_na=False)
    return s.to_numpy(), meta.loc[s.index], list(s.columns)


def stats(y, pred, var, target, bounds, k_visible):
    """Raw cell sums, then row-weighted means downstream. Trust only observed labels."""
    valid = np.isfinite(y)&target[None,:]
    y0 = np.where(valid,y,0.)
    d = np.where(valid,np.clip(pred,*bounds)-y0,0.)
    d_raw = np.where(valid,pred-y0,0.)
    return np.stack([(d**2).sum(axis=1), np.abs(d).sum(axis=1), valid.sum(axis=1),
                     (d_raw**2).sum(axis=1),np.where(valid,var,0.).sum(axis=1),
                     k_visible, (d**4).sum(axis=1)],axis=-1)


def record(acc, method, k, st):
    if (method,k) not in acc:
        acc[method,k] = st.copy()
    else:
        acc[method,k] += st


def thin(x, rng, stress):
    if stress == 'MCAR':
        p = .5
    else:
        p = np.full_like(x, .5)
        for j in range(x.shape[1]):
            ok = np.isfinite(x[:,j]); n = ok.sum()
            p[ok,j] = .85 - .70*(rankdata(x[ok,j])-.5)/n
    return np.where(rng.random(x.shape) < p,x,np.nan)


def fold_sets(name, x, meta):
    gi = meta.group.to_numpy()
    for kind, parts in [('group',GroupKFold(5).split(x,groups=gi)),
                        ('iid',KFold(5,shuffle=True,random_state=SEED).split(x))]:
        for f,(a,b) in enumerate(parts):
            yield kind, f, a, b, gi
    if name == 'oll':
        fut = meta.date.to_numpy() >= '2025-01-01'
        yield 'future', 0, np.flatnonzero(~fut), np.flatnonzero(fut), meta.publisher.to_numpy()


def accumulate(name, x, y, mu, cov, scale, acc, panels, xk, rng, bounds, design, identities, exactrows, stress=None):
    n = x.shape[1]
    tasks = np.arange(n)
    grid = [0,1,2,4,8,12,16,24,32] if name == 'mteb' else list(range(n))
    if stress:
        grid = [0,1,4,8,16,32]
    if design == 'audit':
        parts = list(np.array_split(rng.permutation(n), {'mteb':3,'helm':5,'oll':3}[name]))
    else:
        parts = [tasks]
    if not stress:
        mf_mu, mf_cov, _, _, _ = fit_gaussian(x,max_iter=0)
        one = rank_one(cov,scale)
    for j,targ in enumerate(parts):
        pool = np.setdiff1d(tasks,targ) if design=='audit' else tasks
        ks = [k for k in grid if k<=len(pool)]
        perms = {label:greedy(cov,pool,targ,label.lower(),max(ks)) for label in ['Trace','Variance','Transfer']}
        if name != 'mteb' and design=='deployment' and not stress:
            opt = exact(cov,pool,targ,ks[1:])
            perms['Exact'] = None
        else:
            opt = {}
        random_orders = [rng.permutation(pool) for _ in range(NRANDOM)]
        for k in ks:
            def evaluate(s, pred, var, label):
                target = np.isin(tasks,targ)&~np.isin(tasks,s)
                vis = np.isfinite(y[:,s]).sum(axis=1)
                st = stats(y,pred,var,target,bounds,vis)
                record(acc,label,k,st)
            for label,perm in perms.items():
                if label=='Exact':
                    if not k:
                        continue
                    s = opt[k][0]
                else:
                    s = perm[:k]
                pred,var = predict(mu,cov,y,s)
                evaluate(s,pred,var,label)
                if not stress:
                    panels.append([*identities,design,j,k,label,';'.join(xk[v] for v in s),
                                   ';'.join(xk[v] for v in targ)])
                if label=='Trace' and not stress:
                    p1, v1 = predict(mu,one,y,s)
                    evaluate(s,p1,v1,'Rank1')
                    pm, vm = predict(mf_mu,mf_cov,y,s)
                    evaluate(s,pm,vm,'MeanFill')
                    pk = knn(x,y,s,scale,np.nanmean(x,axis=0))
                    evaluate(s,pk,np.full_like(var,np.nan),'KNN')
                    evaluate(s, np.broadcast_to(mu,y.shape),np.broadcast_to(np.diag(cov),y.shape),'NoInfo')
                    if opt and k:
                        gr = cond(cov,s)[1].sum(); r = opt[k][1]
                        exactrows.append([*identities,j,k,gr,r,(gr-r)/r,int(set(s)==set(opt[k][0]))])
            if not k:
                pred,var = predict(mu,cov,y,[])
                evaluate([],pred,var,'Random')
            else:
                items = np.zeros((len(y),7))
                for perm in random_orders:
                    s = perm[:k]
                    pred,var = predict(mu,cov,y,s)
                    mask = np.isin(tasks,targ)&~np.isin(tasks,s)
                    items += stats(y,pred,var,mask,bounds,np.isfinite(y[:,s]).sum(axis=1))
                record(acc,'Random',k,items/NRANDOM)


def run():
    all_rows,panel_rows,exact_rows,fold_info = [],[],[],[]
    for name in DATASETS:
        x, meta, tasks = load(name)
        bounds = (-1,1) if name=='mteb' else (0,1)
        ids = meta.index.to_numpy()
        for kind, f, tr, te, g in fold_sets(name,x,meta):
            base = x[tr]; y = x[te]
            if kind=='group':
                assert not set(g[tr]) & set(g[te])
            idx = [name,kind,f]
            stress_labels = ['Native','MCAR','MNAR'] if name=='mteb' and kind=='group' else ['Native']
            base_seed = SEED + 100*(1+DATASETS.index(name)) + f
            for label in stress_labels:
                nreps = 1 if label=='Native' else STRESS_REPS
                for rep in range(nreps):
                    train = base if label=='Native' else thin(base,np.random.default_rng(base_seed+1000*(rep+1)),label)
                    mu,cov,scale,steps,conv = fit_gaussian(train)
                    sd = np.sqrt(np.diag(cov)); corr = (cov/np.outer(sd,sd))[np.tril_indices(len(tasks),-1)]
                    fold_info.append([*idx,label,rep,len(tr),len(te),len(set(g[te])),int(np.isfinite(y).all(axis=1).sum()),
                                      float(np.isfinite(train).mean()),steps,conv,float(np.median(np.abs(corr)))])
                    ds = ['deployment','audit'] if label=='Native' else ['deployment']
                    for design in ds:
                        acc = {}
                        rng = np.random.default_rng(base_seed+500*int(design=='audit'))
                        accumulate(name,train,y,mu,cov,scale,acc,panel_rows,tasks,rng,bounds,design,idx,exact_rows,
                                   stress=None if label=='Native' else label)
                        for (m,k),a in acc.items():
                            # Audit sums over task partitions; visibility counts per panel, not total.
                            if design=='audit':
                                a[:,5] /= {'mteb':3,'helm':5,'oll':3}[name]
                            for i,v in enumerate(a):
                                all_rows.append((*idx,label,rep,design,ids[te[i]],g[te[i]],bool(np.isfinite(y[i]).all()),m,k,*v))
            print(name,kind,f,'train/test',len(tr),len(te),flush=True)
    cols = ['dataset','split','fold','history','rep','design','model','cluster','complete','method','k',
            'sq','absolute','count','rawsq','variance','visible','fourth']
    pd.DataFrame(all_rows,columns=cols).to_csv(OUT/'losses.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    pd.DataFrame(panel_rows,columns=['dataset','split','fold','design','partition','k','method','probes','target_block']).to_csv(OUT/'panels.csv',index=False)
    pd.DataFrame(exact_rows,columns=['dataset','split','fold','partition','k','greedy_risk','optimal_risk','relative_gap','same']).to_csv(OUT/'exact.csv',index=False)
    pd.DataFrame(fold_info,columns=['dataset','split','fold','history','rep','train','test','groups','complete_test','train_density','EM_steps','converged','corr']).to_csv(OUT/'folds.csv',index=False)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    start = time.perf_counter()
    run()
    print('experiment wall seconds', time.perf_counter()-start,flush=True)
    print('peak RSS MiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,flush=True)
