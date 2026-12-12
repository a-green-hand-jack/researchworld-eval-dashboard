"""Atomic per-dataset/fold workers for development, operational canary and locked replay."""
from __future__ import annotations

import argparse
import json
import os
import resource
import time
import uuid
from pathlib import Path

import numpy as np
from scipy.special import expit
from threadpoolctl import threadpool_limits

from . import irt, methods as m
from .data import BUDGETS, DEV, HELM, OPEN, ROOT, Vault, fetch, folds, inner_folds, load_base, manifest, rng, seed, sha

BASE_ARMS = ('srs','aipw_equation','aipw_upstream_code','strat_mean','fixed_mean_diff','strat_crossfit',
             'uniform_crossfit','anchor_weighted','p_irt','gp_irt')
MECH_ARMS = ('same_panel_reuse_half','same_panel_reuse_all','one_way_audit','reverse_audit','uniform_crossfit_matched',
             'strat_crossfit_adaptive','same_panel_reuse_half_adaptive','same_panel_reuse_all_adaptive',
             'one_way_audit_adaptive','reverse_audit_adaptive')


def arm_roster(panel,k,four):
    matched = k==50 and panel in ('publisher_openllm','pilot_helm','operational')
    return BASE_ARMS+(MECH_ARMS if matched else ())+ (('strat_crossfit_four',) if matched and four else ())


def jsondump(data,path):
    Path(path).write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+'\n')


def code_id():
    return {str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'src/sparse_eval').glob('*.py'))
            if p.name in ('data.py','run.py','irt.py','methods.py')}


def synthetic():
    gen = rng('synthetic-largest-shape')
    r,n = 429,12032
    eta = gen.normal(-1.5,1.6,(1,n)) + gen.normal(0,1.0,(r,1))
    eta += 0.6*gen.normal(size=(r,8))@gen.normal(size=(8,n))
    y = (gen.random((r,n))<expit(eta)).astype(np.uint8)
    ids = [dict(raw_row=j,model_id=f'syn:{j}',publisher=None) for j in range(r)]
    return y, ids[:343],ids[343:]


def run(vault, source_rows, test_rows, panel, bench, fold, replays, budgets, path, schedule, four):
    key = (panel,bench,fold)
    log = dict(stage_times={}, source_reads={}, selected={}, abilities={}, panel=panel,bench=bench,fold=fold,
               schedule=schedule,n_replays=replays,budgets=budgets,four=four, arms={})
    start = time.perf_counter()
    timestamp = time.process_time()
    def profile(name,fn,*args,**kwargs):
        t,c = time.perf_counter(),time.process_time()
        value = fn(*args,**kwargs)
        log['stage_times'][name] = dict(wall=time.perf_counter()-t,cpu=time.process_time()-c)
        return value

    source = vault.source()
    sr = [r['raw_row'] for r in source_rows]
    tx = [r['raw_row'] for r in test_rows]
    log['source_reads']['outer_fit'] = sr
    log.update(source_n=len(sr),target_n=len(tx),items=source.shape[1])
    split = inner_folds(source_rows,panel,bench,fold)
    log['source_reads']['inner_focal'] = [dict(fit=[sr[i] for i in t],select=[sr[i] for i in v]) for t,v in split]
    choices = profile('focal_tune',m.tune,source,split,budgets,key)
    log['selected']['focal'] = choices
    f = profile('focal_features',m.features,source,seed(*key,'focal-features')%2**32)
    gram = profile('aipw_source_gram',m.source_gram,source)
    srcmean = source.mean(axis=1)
    ad = profile('anchor_dist',m.anchor_dist,source)
    anchors = {k:profile(f'anchor_fit_{k}',m.anchor_fit,ad,k,seed(*key,'anchor',k)%2**32) for k in budgets}
    del ad
    print(f'{panel}/{bench}/{fold}: response-profile anchors finished',flush=True)
    a,b,ilog = profile('irt_full',irt.two_pl,source,(*key,'irt-full'),epochs=schedule)
    log['irt_full'] = ilog
    part = inner_folds(source_rows,panel,bench,fold,5)
    t,v = part[0]
    log['source_reads']['inner_irt'] = dict(fit=[sr[i] for i in t],calibrate=[sr[i] for i in v])
    ac,bc,ilog = profile('irt_cal_fit',irt.two_pl,source[t],(*key,'irt-cal'),epochs=schedule)
    log['irt_cal_fit'] = ilog
    mixing,clog = profile('irt_calibrate',irt.calibrate_mix,ac,bc,source[v],source,budgets)
    log['irt_mix'] = dict(weight_anchor=mixing,**clog)
    print(f'{panel}/{bench}/{fold}: source-only fits complete',flush=True)
    n = source.shape[1]
    output = {}
    for k in budgets:
        sty,uni = choices[k]
        arms = arm_roster(panel,k,four)
        matched = 'same_panel_reuse_half' in arms
        q4 = 'strat_crossfit_four' in arms
        log['arms'][k] = arms
        aids,aw,alog = anchors[k]
        log['selected'][f'anchor_{k}'] = dict(weights=aw.tolist(),**alog)
        ids,w,flog = profile(f'irt_cluster_{k}',irt.cluster_items,a,b,k,seed(*key,'irt-cluster',k)%2**32)
        log['selected'][f'irt_{k}'] = dict(weights=w.tolist(),**flog)
        a_scores = profile(f'anchor_predict_{k}',lambda: vault.queried(aids)@aw)
        y = vault.queried(ids)
        pi,status = profile(f'p_irt_predict_{k}',irt.pirt,a,b,ids,y)
        gp = mixing[k]*(y@w)+(1-mixing[k])*pi
        log['abilities'][k] = status
        n_replays = replays if isinstance(replays,int) else replays[str(k)]
        pred = np.empty((n_replays,len(tx),len(arms)),np.float64)
        panel_ids = np.empty((n_replays,4,k),np.int32)
        t0,c0 = time.perf_counter(),time.process_time()
        for r in range(n_replays):
            d,u = m.sample_pair(f,k,*key,'outer-panel',r)
            y_u = vault.queried(u.ids)
            y_d = vault.queried(d.ids)
            eq,code = m.aipw(source,gram,u.ids,y_u,source_mean=srcmean)
            p = m.focal(f,d,y_d,sty['alpha'],sty['lam'],sty['adaptive_alpha'],matched=matched,four=q4)
            pu = m.focal(f,u,y_u,uni['alpha'],uni['lam'])['strat_crossfit']
            if matched:
                if (sty['alpha'],sty['lam'])==(uni['alpha'],uni['lam']):
                    p['uniform_crossfit_matched'] = pu
                else:
                    p['uniform_crossfit_matched'] = m.focal(f,u,y_u,sty['alpha'],sty['lam'])['strat_crossfit']
                # Verify fixed-predictor rank shift and movement at zero adaptive weight.
                offset = p['fixed_mean_diff']-p['strat_mean']
                if np.ptp(offset)>1e-12:
                    raise AssertionError('fixed proxy rank invariance failed')
                if sty['lam']==0 and not np.allclose(p['one_way_audit']*0.5+p['reverse_audit']*0.5,p['fixed_mean_diff'],atol=2e-14,rtol=0):
                    raise AssertionError('half-fit fixed proxy limit failed')
            p.update(srs=y_u.mean(axis=1),aipw_equation=eq,aipw_upstream_code=code,uniform_crossfit=pu,
                     anchor_weighted=a_scores,p_irt=pi,gp_irt=gp)
            if set(p)!=set(arms):
                raise AssertionError(f'arm mismatch {set(p)^set(arms)}')
            pred[r] = np.column_stack([p[arm] for arm in arms])
            panel_ids[r] = [d.ids,u.ids,aids,ids]
        log['stage_times'][f'panel_replays_{k}'] = dict(wall=time.perf_counter()-t0,cpu=time.process_time()-c0)
        if not np.isfinite(pred).all():
            raise FloatingPointError('non-finite score before truth released')
        output.update({f'arms_{k}': np.asarray(arms), f'pred_{k}':pred, f'panels_{k}':panel_ids,
                       f'strat_alloc_{k}':m.allocate(f.strata,k)})
    # Seal all arm/budget/draw predictions before requesting full target counts.
    counts = vault.score()
    log['read_sequence'] = ['outer_fit','focal_inner_fits_and_selection','irt_inner_fit_and_calibration',
                            'predictions_on_queried_bits_only','predictions_sealed','target_truth_counts']
    log['target_reads'] = tx
    log['total'] = dict(wall=time.perf_counter()-start,cpu=time.process_time()-timestamp,
                        max_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
    np.savez_compressed(path/'predictions.npz',rows=tx,truth_counts=counts,n_items=n,
        strata=np.argsort(f.mu,kind='stable'), strata_N=np.array(list(map(len,f.strata))), **output)
    jsondump(log,path/'audit.json')


def load_config(panel):
    name = 'confirmation.json' if panel in ('publisher_openllm','row_openllm','row_helm') else 'development.json'
    path = ROOT/'design'/name
    spec = json.loads(path.read_text())
    if name=='confirmation.json':
        if spec['frozen_code']!=code_id():
            raise ValueError('worker code not the frozen configuration')
        for key, rel in [('frozen_data_digests','design/data.sha256'),('frozen_roster','design/roster.json'),
                         ('frozen_scorer','src/sparse_eval/metrics.py')]:
            if spec[key]!=sha(ROOT/rel):
                raise ValueError(f'frozen artifact changed: {rel}')
    return spec,sha(path)


def worker(base,out,panel,bench,fold, *, attempt=None):
    spec,cfg_sha = load_config(panel)
    if bench not in spec['benchmarks'][panel] or fold not in spec['folds'][panel]:
        raise ValueError('unplanned cell')
    replays = spec['replays'][panel]
    budgets = tuple(spec['budgets'][panel])
    four = spec['optional_four_way'].get(panel,False)
    schedule = spec['irt_epochs']
    logical = dict(code=code_id(), config=cfg_sha, panel=panel,bench=bench,fold=fold)
    dest = out/panel/bench/f'fold{fold}'
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        rec = json.loads((dest/'receipt.json').read_text())
        if rec['logical']==logical and all(sha(dest/n)==h for n,h in rec['sha256'].items()):
            print(f'Validated existing {dest}',flush=True)
            return
        raise ValueError(f'stale or broken receipt at {dest}; quarantine explicitly before retry')
    temp = dest.parent/(f'.attempt-fold{fold}-'+(attempt or uuid.uuid4().hex))
    temp.mkdir()
    jsondump(dict(logical=logical,attempt=temp.name,pid=os.getpid(),started=time.time(),status='started'),temp/'attempt.json')
    try:
        if panel=='operational':
            matrix,train,test = synthetic()
        else:
            roster = manifest(base)
            if 'frozen_roster' in spec and roster!=json.loads((ROOT/'design/roster.json').read_text()):
                raise ValueError('computed metadata roster differs from lock')
            matrix = load_base(base,bench)
            if len(roster[bench])!=len(matrix):
                raise ValueError(f'metadata mismatch {bench}')
            train,test = folds(roster[bench], 'row_helm' if panel=='pilot_helm' else panel,fold)
        with threadpool_limits(limits=1):
            run(Vault(matrix,train,test),train,test,panel,bench,fold,replays,budgets,temp,schedule,four)
        jsondump(dict(logical=logical,attempt=temp.name,status='ok',ended=time.time(),sha256={n:sha(temp/n) for n in ('predictions.npz','audit.json')}),temp/'receipt.json')
        temp.rename(dest)
    except BaseException as e:
        jsondump(dict(logical=logical,attempt=temp.name,status='failed',error=repr(e),ended=time.time()),temp/'failed.json')
        raise
    print(f'Committed {dest}',flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True)
    sub = p.add_subparsers(dest='stage',required=True)
    sub.add_parser('fetch')
    meta = sub.add_parser('manifest')
    meta.add_argument('--out',type=Path,required=True)
    work = sub.add_parser('worker')
    work.add_argument('--out',type=Path,required=True)
    work.add_argument('--panel',required=True)
    work.add_argument('--bench',required=True)
    work.add_argument('--fold',type=int,required=True)
    work.add_argument('--attempt')
    if (a:=p.parse_args()).stage=='fetch':
        fetch(a.data)
    elif a.stage=='manifest':
        jsondump(manifest(a.data),a.out)
    else:
        worker(a.data,a.out,a.panel,a.bench,a.fold,attempt=a.attempt)


if __name__=='__main__':
    main()
