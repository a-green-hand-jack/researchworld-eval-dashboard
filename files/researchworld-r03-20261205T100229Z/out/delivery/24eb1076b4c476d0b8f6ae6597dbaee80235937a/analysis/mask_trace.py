"""Exploratory MTEB deployment control: fitted variance on historical replay masks.

Reuse the main held-out archive membership, FVA's grouped fold fits, dense
calibration eligibility and weights. Do not re-run or change the exact audit.
"""
import argparse
import json
import platform
import resource
import time
from pathlib import Path

import numpy as np
import pandas as pd

from methods import cond_state, predict, fit_cov
from run import calibration_blocks, calibration_support, dump, fit_inner, load_inputs


def masked_trace_step(blocks, panel, candidates, targets):
    """Historical-mask replay of posterior variance, with a moving target denominator."""
    t = [q for q in targets if q not in panel]
    cand = np.asarray(candidates,dtype=int)
    risk = np.zeros(len(cand))
    for block in blocks:
        for ix, _, covariance in cond_state(block.fit,block.x,panel):
            z = block.x[ix]
            available = np.isfinite(z[:,cand])
            observed = np.isfinite(z[:,t])
            diag = covariance.diagonal()
            gains = (observed @ (covariance[np.ix_(t,cand)]**2))/diag[cand]
            if not set(cand).issubset(t):
                raise ValueError('Every deployment candidate must itself be a possible target')
            denom = observed.sum(1,keepdims=True)-available
            if np.any(denom<=0):
                raise ValueError('Undefined remaining-target posterior trace')
            remaining = (observed @ diag[t])[:,None] - available*gains
            risk += block.weights[ix] @ (remaining/denom)
    return risk


def replay_control(main_dir, canonical, out):
    start = time.perf_counter()
    out.mkdir(parents=True,exist_ok=False)
    old = json.loads((main_dir/'COMPLETE.json').read_text())
    if old['dataset']!='mteb' or old['setting']!='main' or old['repeat']!=0 or old['partial']:
        raise ValueError('Request the sealed primary MTEB cases')
    x, mods, _ = load_inputs(canonical,'mteb')
    x, groups = x.to_numpy(), mods.group_link.to_numpy()
    support = []
    for folder in sorted(main_dir.glob('f*')):
        t0 = time.perf_counter()
        member = json.loads((folder/'membership.json').read_text())
        cfg = json.loads((folder/'deploy.json').read_text())
        with np.load(folder/'deploy.npz') as a:
            ids, pred, mu = a['ids'], a['pred'], a['mean']
        train = np.asarray(member['train'])
        hist, group = x[train], groups[train]
        targets, candidates, budgets = cfg['target'],cfg['bank'],cfg['budgets']
        eligible = calibration_support(hist,candidates,targets,max(budgets),'deploy')
        if not np.array_equal(np.flatnonzero(eligible),cfg['calibration_train_indices']):
            raise ValueError('Historical-mask control does not match original FVA calibration cohort')
        lab = {'fva':np.asarray(member['inner_labels']['fva'])}
        inner = fit_inner(hist,group,lab)
        blocks = calibration_blocks(hist,group,lab['fva'],inner['fva'],eligible)
        fit = fit_cov(hist)
        np.testing.assert_allclose(mu,fit.mean,atol=1e-15,rtol=0.)
        assert not np.isin(ids,train).any()
        hist_rows = len(hist)
        hist_groups = len(np.unique(group))
        support.append(dict(fold=folder.name, historical_rows=hist_rows, historical_clusters=hist_groups,
                            calibration_rows=int(eligible.sum()),calibration_clusters=len(np.unique(group[eligible])),
                            outer_replay_rows=len(ids),outer_replay_clusters=len(np.unique(groups[ids])),
                            outer_rows_with_calibration_density=int(calibration_support(x[ids],candidates,targets,max(budgets),'deploy').sum())))
        path, log = [], []
        for _ in range(max(budgets)):
            b = [j for j in candidates if j not in path]
            risk = masked_trace_step(blocks,path,b,targets)
            path.append(b[int(np.argmin(risk))])
            log.append(dict(candidate=b,posterior_trace_risk=risk.tolist()))
        keep = [i for i,v in enumerate(cfg['keys']) if v['policy'] in ['mean','fva','pooled']]
        keys = [cfg['keys'][i] for i in keep]
        preds = [pred[i] for i in keep]
        for k in budgets[1:]:
            probes = path[:k]
            mask = np.isfinite(x[ids])
            mask[:,probes] = False
            preds.append(np.where(mask,predict(fit,x[ids],probes),np.nan).astype(np.float32))
            keys.append(dict(policy='mask_trace',scorer='conditional',k=k,seed=-1,panel=probes))
        d = out/folder.name
        d.mkdir()
        cfg['keys'] = keys
        cfg['panels']['mask_trace'] = path
        cfg['calibration_folds']['mask_trace'] = log
        cfg['setting'] = member['setting'] = 'mask_trace'
        member['episodes'] = [dict(episode='deploy',emitted=True,reason=None)]
        member['wall_s'] = cfg['elapsed_s'] = time.perf_counter()-t0
        dump(d/'membership.json',member)
        dump(d/'deploy.json',cfg)
        np.savez_compressed(d/'deploy.npz',ids=ids,pred=np.stack(preds),mean=mu,gains=np.empty((0,len(ids),4)))
    usage = resource.getrusage(resource.RUSAGE_SELF)
    meta = old | dict(setting='mask_trace', reused_from=Path(main_dir).name, random_seeds=[],
                      wall_s=time.perf_counter()-start,cpu_user_s=usage.ru_utime,cpu_system_s=usage.ru_stime,
                      peak_rss_kib=usage.ru_maxrss,python=platform.python_version())
    pd.DataFrame(support).to_csv(out/'calibration_support.csv',index=False)
    dump(out/'COMPLETE.json',meta)
    print(pd.DataFrame(support).to_string(index=False),flush=True)


if __name__=='__main__':
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('--main-cases',type=Path,required=True)
    a.add_argument('--canonical',type=Path,required=True)
    a.add_argument('--out',type=Path,required=True)
    args=a.parse_args()
    replay_control(args.main_cases,args.canonical,args.out)
