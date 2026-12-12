"""Run one cohort/predictor cell; make no selection using attribution outcomes."""
import argparse
import json
from pathlib import Path
from time import perf_counter, process_time
import platform
import warnings

import numpy as np
from scipy.special import expit
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import average_precision_score, roc_auc_score, log_loss
from threadpoolctl import threadpool_limits

from data import DATA_SEED, SOURCES, load, split
from estimators import CAPS, METHODS, RUNS, make_plan, solve, exact_from_values
from models import (fit_tree, fit_neural, check_tree_reference, check_neural_reference, latency)


ALGORITHMS = ('kernel', 'leverage', 'permutation')


def rng_for(name, row_id, met, cap, rep):
    return np.random.default_rng(np.random.SeedSequence([120823, DATA_SEED[name], int(row_id), met, cap, rep]))


def performance(y, margin):
    return {'auroc':roc_auc_score(y,margin), 'auprc':average_precision_score(y,margin),
            'logloss':log_loss(y,expit(margin),labels=[0,1]), 'prevalence':float(y.mean())}


def task(args):
    start, cpu = perf_counter(), process_time()
    ds, family = args.dataset, args.model
    x, y, ids, names, cat, category_map = load(args.data, ds)
    tr, va, cal, te, backgrounds = split(len(x), ds)
    if args.pilot:
        cal, te = cal[:4], te[:0]
    cases = np.r_[cal,te]
    n, d = len(cases), x.shape[1]
    algo = METHODS if ds == 'german' else ALGORITHMS
    caps = list(CAPS)
    reps = 4 if args.pilot else RUNS
    seed = DATA_SEED[ds]+901
    if family == 'tree':
        model, fitlog = fit_tree(x,y,tr,va,seed)
    else:
        model, fitlog = fit_neural(x,y,tr,va,cat,seed)
    train_s = perf_counter()-start
    margin = model.predict(x[cases])
    bg = x[backgrounds]
    v0 = model.predict(bg.reshape(-1,d)).reshape(bg.shape[:2]).mean(axis=1)
    checks = []
    ref = np.empty((n,len(bg),d), dtype=np.float64)
    ref_cost = np.zeros((n,len(bg)), dtype=np.int64)
    fit = np.empty((len(algo),len(caps),n,reps,d),dtype=np.float32)
    query = np.empty(fit.shape[:-1],dtype=np.uint16)
    slots = np.empty_like(query)
    identified = np.empty_like(query,dtype=bool)
    if family == 'tree':
        explainers = [model.explainer(b) for b in bg]
        assert all(len(e.data) == bg.shape[1] for e in explainers)
        ref[:] = np.stack([e.shap_values(x[cases],check_additivity=False) for e in explainers],axis=1)
        for j in range(2):
            checks.append(float(check_tree_reference(model,x[cases[j]],bg[j],ref[j,j])))
    p0, check_hybrid = perf_counter(), []
    caught = []
    for i, c in enumerate(cases):
        xx = x[c]
        # Independent, case-indexed solver draws, paired across predictor families
        # and between dense / sparse kernel estimates. Reuse oracle values only.
        plans = {(m,h,r): make_plan(alg,d,cap,rng_for(ds,ids[c],m,cap,r))
                 for m,alg in enumerate(ALGORITHMS) for h,cap in enumerate(caps) for r in range(reps)}
        if d <= 10:
            grid = np.arange(1 << d, dtype=np.int32)
            ix = None
        else:
            grid = np.unique(np.concatenate([np.array([0,(1<<d)-1],np.int32),
                                             *[p.masks for p in plans.values()]]))
            ix = np.full(1 << d,-1,np.int32)
            ix[grid] = np.arange(len(grid))
        if family == 'neural' and d > 10:
            ref[i,0], values, ref_cost[i,0] = model.donor_reference(xx,bg[0],grid)
            for k in range(1,len(bg)):
                ref[i,k], _, ref_cost[i,k] = model.donor_reference(xx,bg[k],np.empty(0,np.int32))
            if i < 2:
                oracle = model.oracle(xx,bg[0],grid[::101])
                check_hybrid.append(float(np.max(np.abs(values[::101]-oracle))))
        else:
            values = model.oracle(xx,bg[0],grid)
            if family == 'neural':
                ref[i,0] = exact_from_values(values)
                ref_cost[i,:] = len(grid)*len(bg[0])
                for k in range(1,len(bg)):
                    ref[i,k] = exact_from_values(model.oracle(xx,bg[k],grid))
        if family == 'neural' and i < 2:
            checks.append(float(check_neural_reference(model,xx,bg[i],ref[i,i])))
            zz = grid[::max(1,len(grid)//64)]
            mask = ((zz[:,None] >> np.arange(d)) & 1).astype(bool)
            hybrid = np.where(mask[:,None,:],xx,bg[0]).reshape(-1,d)
            direct = model.predict(hybrid).reshape(len(zz),-1).mean(axis=-1)
            check_hybrid.append(float(np.max(np.abs(model.oracle(xx,bg[0],zz)-direct))))
        assert abs(values[0]-v0[0]) < 1e-5 and abs(values[-1]-margin[i]) < 1e-5
        for (m,h,r), plan in plans.items():
            ind = plan.masks if ix is None else ix[plan.masks]
            assert np.all(ind >= 0)
            val = values[ind]
            n_unique = len(np.unique(plan.masks)) if plan.orders is not None else len(plan.masks)
            fit[m,h,i,r], identified[m,h,i,r] = solve(plan,val,v0[0],margin[i],d)
            query[m,h,i,r], slots[m,h,i,r] = n_unique, plan.slots
            assert n_unique <= plan.slots <= caps[h]
            if m == 0 and 'kernel10' in algo:
                with warnings.catch_warnings(record=True) as issued:
                    warnings.simplefilter('always', ConvergenceWarning)
                    fit[3,h,i,r], identified[3,h,i,r] = solve(plan,val,v0[0],margin[i],d,nselect=10)
                caught.extend(str(w.message) for w in issued)
                query[3,h,i,r], slots[3,h,i,r] = n_unique, plan.slots
        if not (i+1)%20 or args.pilot:
            print(f'{ds}/{family} {i+1}/{n} ({perf_counter()-p0:.2f}s since references setup)',flush=True)
    unrounded_efficiency = float(np.max(np.abs(ref.sum(-1)-(margin[:,None]-v0[None,:]))))
    max_fit_eff = np.max(np.abs(fit.sum(-1) - (margin-v0[0])[None,None,:,None]),axis=(1,2,3))
    assert max(checks,default=0) < 3e-5 and unrounded_efficiency < 3e-5, (checks,unrounded_efficiency)
    assert max(check_hybrid,default=0) < 1e-8 and np.isfinite(fit).all()
    assert max(max_fit_eff[:3]) < 3e-5, max_fit_eff
    timing = []
    for i in range(len(cal), min(len(cal)+24,n)):
        xx = x[cases[i]]
        for m, alg in enumerate(ALGORITHMS):
            for cap in caps:
                fn = lambda seed: make_plan(alg,d,cap,seed)
                for ms in latency(model,xx,bg[0],fn,3,DATA_SEED[ds]+int(ids[cases[i]])):
                    timing.append((i,m,cap,ms*1000))
        if family == 'tree':
            for ms in latency(model,xx,bg[0],None,3,0,exact_explainer=explainers[0]):
                timing.append((i,3,0,ms*1000))
    stats = dict(dataset=ds, model=family, n=len(x), positive=int(y.sum()), features=names,
                 categories=category_map, seed=seed, methods=algo, caps=caps, repetitions=reps,
                 background_size=len(bg[0]), backgrounds=len(bg), n_train=len(tr), n_val=len(va),
                 n_cal=len(cal), n_audit=len(te), train_and_load_wall_s=train_s, fit=fitlog,
                 tree_or_neural_reference_check_abs_max=checks,
                 independent_neural_hybrid_check_abs_max=check_hybrid,
                 ref_efficiency_abs_max=unrounded_efficiency, fit_efficiency_abs_max=max_fit_eff.tolist(),
                 sparse_lars_warning_count=len(caught),sparse_lars_warning_first=caught[:3],
                 val_performance=performance(y[va],model.predict(x[va])),
                 audit_performance=performance(y[te],margin[-len(te):]) if len(te) else None,
                 cpu_s=process_time()-cpu, wall_s=perf_counter()-start, host=platform.processor())
    print(json.dumps({k:stats[k] for k in ['dataset','model','cpu_s','wall_s','ref_efficiency_abs_max',
                                          'tree_or_neural_reference_check_abs_max', 'sparse_lars_warning_count']}),flush=True)
    args.out.mkdir(parents=True,exist_ok=True)
    fn = args.out / f'{ds}-{family}'
    np.savez_compressed(fn.with_suffix('.npz'), ref=ref, est=fit, queries=query, slots=slots, identified=identified,
                        margin=margin, v0=v0, labels=y[cases], row_id=ids[cases], train_id=ids[tr], val_id=ids[va],
                        calibration=np.arange(n)<len(cal), bg_id=ids[backgrounds], ref_cost=ref_cost,
                        timing=np.asarray(timing))
    fn.with_suffix('.json').write_text(json.dumps(stats,indent=2)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=Path('data'))
    p.add_argument('--out',type=Path,default=Path('results/cases'))
    p.add_argument('--dataset',required=True,choices=list(SOURCES))
    p.add_argument('--model',required=True,choices=('tree','neural'))
    p.add_argument('--pilot',action='store_true')
    with threadpool_limits(limits=1):
        task(p.parse_args())
