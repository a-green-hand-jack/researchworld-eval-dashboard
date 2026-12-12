"""Train-only tuning of cold-row factor and direct-ridge comparison decoders."""
from dataclasses import replace
from itertools import product

import numpy as np

from design import pooled_panel, random_panels
from models import DirectRidge, Factor, query_view


def row_losses(estimate,truth,t):
    ok = np.isfinite(truth[:,t])
    n = ok.sum(axis=1)
    loss = np.where(ok,np.abs(estimate[:,t]-truth[:,t]),0).sum(axis=1)
    return np.divide(loss,n,out=np.full(len(n),np.nan),where=n>0)


def family_macro(row,group):
    ok = np.isfinite(row)
    if not ok.any():
        return np.nan
    _, ids = np.unique(group[ok],return_inverse=True)
    return np.mean(np.bincount(ids,weights=row[ok])/np.bincount(ids))


def tune(x, groups, replay, rotations, budgets, seed):
    # Hyperparameter settings selected on independently constructed historical small-panel cases.
    # Inner panels are fit only on each inner training subset; do not tune on inner or outer test truths as features.
    d = x.shape[1]
    ranks = [r for r in [1,2,4,8,16] if r <= d//2 or r == 1]
    combos = [('factor',r,reg,ridge) for r,reg,ridge in product(ranks,(.2,1.,4.),(.05,.4,2.))]
    combos += [('ridge',0,reg,0.) for reg in (.005,.03,.15,.75,3.)]
    predicted_loss = {key:np.full(len(x),np.nan) for key in combos}
    cases_count = 0
    for (tr,te), model in zip(replay.inner['blocked'],replay.fits['blocked'],strict=True):
        scenarios = []
        for rot,(a,t) in enumerate(rotations):
            use = [k for k in budgets if 0<k<=len(a)]
            if not use:
                continue
            options = [pooled_panel(model,a,t,max(use)), random_panels(a,max(use),seed+220,rot)[0]]
            opts = {(tuple(path[:k]),tuple(t)) for path in options for k in use}
            scenarios.extend((list(panel),np.asarray(t),query_view(x[te],list(panel))) for panel,t in sorted(opts))
        cases_count += sum(np.isfinite(x[np.ix_(te,t)]).sum() for _,t,_ in scenarios)
        cached = {}
        for key in combos:
            name, rank, reg, ridge = key
            if name == 'factor':
                if (rank,reg) not in cached:
                    cached[rank,reg] = Factor.fit(x[tr],rank,reg,ridge)
                dec = replace(cached[rank,reg],ridge=ridge)
            else:
                dec = DirectRidge(x[tr],reg)
            errors = np.stack([row_losses(np.clip(dec.predict(q,p),0,1),x[te],t) for p,t,q in scenarios],axis=1)
            count = np.isfinite(errors).sum(axis=1)
            predicted_loss[key][te] = np.divide(np.nansum(errors,axis=1),count,
                                                out=np.full(len(te),np.nan),where=count>0)
    risk = {k:family_macro(v,groups) for k,v in predicted_loss.items()}
    selected = {name:min((k for k in combos if match(k)),key=lambda k:risk[k])
                for name,match in [('rank1',lambda k:k[0]=='factor' and k[1]==1),
                                   ('factor',lambda k:k[0]=='factor' and k[1]>=2),('ridge',lambda k:k[0]=='ridge')]}
    fitted, audit = {},[]
    for name,key in selected.items():
        kind,rank,reg,ridge = key
        fitted[name] = Factor.fit(x,rank,reg,ridge) if kind == 'factor' else DirectRidge(x,reg)
    for key, err in risk.items():
        kind,rank,reg,ridge = key
        audit.append(dict(candidate=kind, rank=rank, train_reg=reg, fold_in_reg=ridge, validation_mae=100*err,
                          row_cases=int(np.isfinite(predicted_loss[key]).sum()),cell_events=int(cases_count),
                          picked=','.join(n for n,k in selected.items() if k==key)))
    return fitted,audit
