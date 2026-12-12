"""Isolated fit, development verification, immutable roster and restartable SHAP runs."""
import argparse
import concurrent.futures as cf
import hashlib
import importlib.metadata as im
import json
import os
import platform
import resource
import traceback
import warnings
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter, process_time

import joblib
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import binom
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss, roc_auc_score
from threadpoolctl import threadpool_info

from .data import FEATURES, INPUTS, MASTER, digest, ids
from .estimators import ATOL, CAPS, METHODS, Runner, check_invariants, leaf_paths, leaf_shap
from .fixtures import equality_fixture
from .predictors import fit

HOME = Path(__file__).resolve().parents[1]
REPEATS = 16
SHARD_SIZE = 16
SCHEMA = 1
PREFLIGHT_CODE = ('audit/estimators.py', 'audit/pipeline.py', 'audit/data.py', 'audit/predictors.py', 'audit/fixtures.py')
FAMILIES = [('GC','LR'),('GC','GBT'),('ACS','LR'),('ACS','GBT'),('ACS','MLP'),('PD','LR'),('PD','GBT'),('PD','MLP')]


def now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix(path.suffix+f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False)+'\n')
    tmp.replace(path)


def read_json(path):
    return json.loads(path.read_text())


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, separators=(',',':'), sort_keys=True).encode()).hexdigest()


def runtime():
    return {'python':platform.python_version(), 'packages':{line.split('==')[0]:im.version(line.split('==')[0])
             for line in (HOME/'requirements.txt').read_text().splitlines() if line and not line.startswith('#')}}


def host_info():
    return {'host':platform.machine(), 'kernel':platform.release(),
            'cpu':next((s.split(':',1)[1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines()
                        if s.startswith('model name')), platform.processor()),
            'cpu_affinity':sorted(os.sched_getaffinity(0)), 'threadpools':threadpool_info(),
            'rss_kib_peak':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}


def source_inventory():
    paths = [HOME/'requirements.txt', HOME/'protocol.md']
    paths += sorted((HOME/'audit').rglob('*.py'))
    paths += sorted((HOME/'audit').rglob('LICENSE'))
    return {str(p.relative_to(HOME)):digest(p) for p in paths}


def random_id(phase, dataset, model, case, method, cap, repeat):
    return ids('explainer', phase, dataset, model, case, method, cap, repeat)[:32]


def seed_words(token):
    return [int(token[j:j+8],16) for j in range(0,32,8)]


def fit_cell(data, work, dataset, model):
    dest = work/'fits'/f'{dataset}_{model}'
    dest.mkdir(parents=True, exist_ok=True)
    # This routine opens only train and background input paths.
    train_path = data/f'{dataset}_train.parquet'
    back_path = data/f'{dataset}_background.parquet'
    rows = pd.read_parquet(train_path)
    background = pd.read_parquet(back_path)
    if not set(background.record_id) <= set(rows.record_id):
        raise RuntimeError('Background contains out-of-training IDs')
    with warnings.catch_warnings(record=True) as messages:
        warnings.simplefilter('always')
        pred, meta = fit(dataset, model, rows)
    tmp = dest/'predictor.tmp'
    joblib.dump(pred,tmp,compress=3)
    tmp.replace(dest/'predictor.joblib')
    write_json(dest/'fit.json', {**meta, 'dataset':dataset, 'model':model, 'runtime':runtime(),
                                'predictor_sha256':digest(dest/'predictor.joblib'),
                                'train_sha256':digest(train_path), 'background_sha256':digest(back_path),
                                'background_rows':background.record_id.to_list(), 'predictor_source_sha256':digest(HOME/'audit/predictors.py'),
                                'warnings':sorted({str(w.message) for w in messages}), 'host':host_info()})
    rows[['record_id']].assign(split=dataset,operation='fit')[['split','operation','record_id']].to_parquet(dest/'access.parquet',index=False)
    print(f'fit {dataset}/{model} CPU {meta["cpu_s"]:.2f}s',flush=True)


def load_fit(data,work,dataset,model):
    name = work/'fits'/f'{dataset}_{model}'
    bg_path = data/f'{dataset}_background.parquet'
    meta = read_json(name/'fit.json')
    if digest(name/'predictor.joblib') != meta['predictor_sha256'] or digest(bg_path) != meta['background_sha256']:
        raise RuntimeError(f'Fit/background digest mismatch {name}')
    pred = joblib.load(name/'predictor.joblib')
    bg = pd.read_parquet(bg_path)[list(FEATURES[dataset])].to_numpy()
    return pred, bg


def check_close(a,b,name,tol=ATOL):
    delta = float(np.max(np.abs(np.asarray(a)-np.asarray(b))))
    if not np.isfinite(delta) or delta>tol:
        raise RuntimeError(f'{name}: {delta} exceeds {tol}')
    return delta


def fit_metrics(rows, score):
    y = rows.label.to_numpy()
    p = expit(score)
    return {'n':len(y),'positive':int(y.sum()),'auc':roc_auc_score(y,score) if len(set(y))==2 else None,
            'accuracy':accuracy_score(y,score>=0), 'log_loss':log_loss(y,p,labels=[0,1]), 'brier':brier_score_loss(y,p)}


def arms(dataset, model):
    a = [(m,q) for m in METHODS for q in CAPS]
    if dataset=='GC' and model=='GBT':
        a += [('K10',128)]
    return a


def oracle_mode(dataset, model):
    return 'analytic' if model=='LR' else 'tree' if dataset=='GC' and model=='GBT' else 'enum'


def case_runs(runner, x, fx, group_id, record_id, dataset, model, phase, repeats, selected_arms=None):
    base = {'dataset':dataset,'model':model,'case':group_id,'record_id':record_id,'score':fx}
    errors = []
    exact_calls = [('EXACT',oracle_mode(dataset,model))]
    if model=='GBT' and dataset!='GC':
        exact_calls += [('TREE_NATIVE','tree')]
    trials = []
    check_invariants(x,runner.bg)
    for m,mode in exact_calls:
        r = {**base,'method':m,'cap':0,'repeat':-1,'rng':'deterministic'}
        trials.append(guarded(r,lambda:runner.exact(x,fx,mode),errors))
    # Independent reference cross-check on every GC/GBT test case. Not part of native exact service timing.
    if phase=='test' and dataset=='GC' and model=='GBT' and trials[0]['status']=='ok':
        aux = guarded({**base,'method':'LEAF_CHECK','cap':0,'repeat':-1},lambda:runner.exact(x,fx,'leaf'),errors)
        trials[0]['leaf_check_cpu_s'] = aux['cpu_s']
        trials[0]['leaf_check_wall_s'] = aux['wall_s']
        try:
            if aux['status']!='ok':
                raise RuntimeError(aux['reason'])
            trials[0]['reference_max_diff'] = check_close(trials[0]['phi'],aux['phi'],'tree_vs_independent_leaf')
        except RuntimeError as err:
            trials[0].update(status='failed',reason='tree_vs_independent_leaf')
            errors.append({'id':['EXACT',0,-1], 'case':group_id, 'traceback':str(err)})
    if len(exact_calls)>1 and all(r['status']=='ok' for r in trials):
        try:
            trials[1]['reference_max_diff'] = check_close(trials[0]['phi'],trials[1]['phi'],'native_tree_vs_enum')
        except RuntimeError as err:
            trials[1].update(status='failed',reason='native_tree_vs_enum')
            errors.append({'id':['TREE_NATIVE',0,-1], 'case':group_id, 'traceback':str(err)})
    # Deterministic pseudorandom order avoids systematically timing an arm first or last.
    schedule = [(m,q,r) for m,q in (selected_arms or arms(dataset,model)) for r in range(repeats)]
    schedule.sort(key=lambda t:ids('timing-order',phase,dataset,model,group_id,*t))
    for m,q,r in schedule:
        token = random_id(phase,dataset,model,group_id,m,q,r)
        a = {**base,'method':m,'cap':q,'repeat':r,'rng':token}
        trials.append(guarded(a,lambda:runner.run(x,m,q,seed_words(token),fx),errors))
    return trials, errors


def guarded(meta, fn, errors):
    t,c = perf_counter(),process_time()
    try:
        return {**meta, 'status':'ok','reason':'',**fn()}
    except (ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
        reason = f'{type(exc).__name__}:{str(exc).split(":")[0]}'[:200]
        errors.append({'id':[meta['method'],meta['cap'],meta['repeat']], 'case':meta['case'],
                       'traceback':traceback.format_exc()})
        return {**meta,'status':'failed','reason':reason,'wall_s':perf_counter()-t,'cpu_s':process_time()-c}


def preflight_cell(data,work,dataset,model):
    pred,bg = load_fit(data,work,dataset,model)
    rows = pd.read_parquet(data/f'{dataset}_select.parquet')
    x = rows[list(FEATURES[dataset])].to_numpy()
    f = pred(x)
    r = Runner(pred,bg)
    verify = {'score_direct':check_close(pred(x),pred.direct(x),'direct_raw_score'),
              'background_direct':check_close(pred(bg),pred.direct(bg),'direct_background_score'),
              'logistic_link':check_close(expit(f), pred.model.predict_proba(x if model=='GBT' else pred.encoding.transform(x))[:,1], 'predict_proba')}
    t,c = perf_counter(),process_time()
    trials,errors = case_runs(r,x[0],f[0],rows.group_id.iloc[0],rows.record_id.iloc[0],dataset,model,'warmup',1)
    warm = {'cpu_s':process_time()-c,'wall_s':perf_counter()-t}
    if errors:
        print(json.dumps(errors),flush=True)
        raise RuntimeError('Warmup failed')
    trials, errors = [],[]
    traces = []
    paths = leaf_paths(pred.model) if model=='GBT' else None
    for i,row in enumerate(rows.itertuples(index=False)):
        outcomes, issues = case_runs(r,x[i],f[i],row.group_id,row.record_id,dataset,model,'pilot',4)
        if issues:
            print(json.dumps(issues),flush=True)
            raise RuntimeError('Pilot trial failed')
        trials.extend(outcomes)
        exact = outcomes[0]['phi']
        one = {'case':row.group_id,
               'close_nonidentical_entries':int((np.isclose(x[i],bg) & (x[i]!=bg)).sum())}
        if model=='LR' and dataset!='GC':
            one['analytic_vs_enum']=check_close(exact,r.exact(x[i],f[i],'enum')['phi'],'analytic_vs_enum')
        if model=='GBT':
            t,c = perf_counter(),process_time()
            leaf = leaf_shap(paths,bg,x[i])
            one['reference_vs_leaf']=check_close(exact,leaf,'reference_vs_leaf')
            one['leaf_cpu_s']=process_time()-c
            one['leaf_wall_s']=perf_counter()-t
        if dataset=='GC' and i==0 and model in ('GBT','LR'):
            exhaustive = r.exact(x[i],f[i],'enum')
            one['reference_vs_full_enum_p20']=check_close(exact,exhaustive['phi'],'reference_vs_full_enum_p20')
            one['full_enum_cpu_s']=exhaustive['cpu_s']
            one['full_enum_wall_s']=exhaustive['wall_s']
        if i==0:
            for m,q in arms(dataset,model):
                token = random_id('seed-parity',dataset,model,row.group_id,m,q,99)
                a,b = [r.run(x[i],m,q,seed_words(token),f[i]) for _ in range(2)]
                one[f'{m}_{q}_seed_replay']=check_close(a['phi'],b['phi'],'seed_replay',tol=1e-12)
        if dataset=='PD':
            for method in ('KERNEL','LEV'):
                for h in [h for h in outcomes if h['method']==method and h['cap']==512]:
                    if not h['saturated']:
                        raise RuntimeError(f'Saturation failed {h}')
                    check_close(exact,h['phi'],f'saturated_{method}')
        traces.append(one)
    dest = work/'pilot'/f'{dataset}_{model}'
    dest.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(trials).to_parquet(dest/'trials.parquet',index=False)
    rows[['record_id']].assign(split=dataset,operation='select')[['split','operation','record_id']].to_parquet(dest/'access.parquet',index=False)
    write_json(dest/'gate.json',{'check':verify,'crosschecks':traces,'metrics':fit_metrics(rows,f),
                                 'setup':r.setup,'warmup':warm,'host':host_info(), 'oracle':oracle_mode(dataset,model),
                                 'runtime':runtime(), 'source':source_inventory()})
    print(f'pilot validated {dataset}/{model}, {len(trials)} terminal trials',flush=True)


def probe_cell(data,work,dataset,model):
    pred,bg = load_fit(data,work,dataset,model)
    rows = pd.read_parquet(data/f'{dataset}_probe.parquet')
    x = rows[list(FEATURES[dataset])].to_numpy()
    f = pred(x)
    r = Runner(pred,bg)
    trials, errors = [], []
    for i,row in enumerate(rows.itertuples(index=False)):
        outcomes,issues = case_runs(r,x[i],f[i],row.group_id,row.record_id,dataset,model,'precision-probe',4,
                                     [(method,cap) for method,cap in arms(dataset,model) if cap==128])
        trials.extend(outcomes)
        errors.extend(issues)
    dest = work/'probe'/f'{dataset}_{model}'
    dest.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(trials).to_parquet(dest/'trials.parquet',index=False)
    rows[['record_id']].assign(split=dataset,operation='select')[['split','operation','record_id']].to_parquet(dest/'access.parquet',index=False)
    write_json(dest/'gate.json',{'errors':errors, 'source':source_inventory(), 'runtime':runtime()})
    print(f'precision probe {dataset}/{model}: {len(rows)} independent groups, {len(trials)} terminal trials',flush=True)


def roster(data):
    tasks=[]
    for dataset,model in FAMILIES:
        keys = pd.read_csv(data/f'{dataset}_test_keys.csv', dtype=str).to_dict('records')
        for i in range(0,len(keys),SHARD_SIZE):
            tasks.append({'dataset':dataset,'model':model,'start':i,'cases':keys[i:i+SHARD_SIZE]})
    return tasks


def expect_task(task):
    d,m = task['dataset'],task['model']
    for case in task['cases']:
        g = case['group_id']
        item = {'panel':f'test_{d}_{m}', 'case':g, 'disposition':'run'}
        for method in (('EXACT','TREE_NATIVE') if m=='GBT' and d!='GC' else ('EXACT',)):
            yield {**item,'method':method,'config':'native','seed':'deterministic'}
        for method,q in arms(d,m):
            for r in range(REPEATS):
                yield {**item,'method':method,'config':f'Q{q:03}',
                       'seed':random_id('test',d,m,g,method,q,r)}


def freeze(data,work):
    path = work/'lock.json'
    if path.exists():
        raise FileExistsError('Do not overwrite a lock. Make a separate run directory.')
    tasks = roster(data)
    counts = read_json(data/'counts.json')
    source = source_inventory()
    fits = {}
    for d,m in FAMILIES:
        fit_json = read_json(work/'fits'/f'{d}_{m}'/'fit.json')
        if fit_json['predictor_source_sha256']!=source['audit/predictors.py'] or fit_json['runtime']!=runtime():
            raise RuntimeError(f'Fit is stale: {d}/{m}')
        gate = read_json(work/'pilot'/f'{d}_{m}'/'gate.json')
        probe = read_json(work/'probe'/f'{d}_{m}'/'gate.json')
        codepaths = [p for p in source if p in PREFLIGHT_CODE or p.startswith('audit/_vendor/')]
        if any(any(pre['source'].get(p) != source[p] for p in codepaths) or pre['runtime']!=runtime()
               for pre in (gate,probe)):
            raise RuntimeError(f'Pilot or precision probe is stale: {d}/{m}')
        fits[f'{d}_{m}'] = {'metadata_sha256':digest(work/'fits'/f'{d}_{m}'/'fit.json'),
                             'pilot_gate_sha256':digest(work/'pilot'/f'{d}_{m}'/'gate.json'),
                             'probe_gate_sha256':digest(work/'probe'/f'{d}_{m}'/'gate.json'),
                             'predictor_sha256':fit_json['predictor_sha256']}
    cells = [cell for task in tasks for cell in expect_task(task)]
    seeds = [k['seed'] for k in cells if k['seed']!='deterministic']
    if len(set(seeds))!=len(seeds):
        raise RuntimeError('PRNG token collision')
    metadata = {'schema':SCHEMA,'master':MASTER,'tasks':tasks,'caps':CAPS,'repeat':REPEATS,
                'runtime':runtime(),'source':source,'counts':counts,'fits':fits,
                'inputs':{d:dict(zip(('file','url','sha256'),spec)) for d,spec in INPUTS.items()},
                'membership_sha256':digest(data/'membership.csv.gz'),
                'equality_fixture_sha256':digest(work/'equality_fixture.json'),
                'dev_precision_sha256':digest(work/'dev_precision.json'),
                'test_data_sha256':{d:digest(data/f'{d}_test.parquet') for d in FEATURES},
                'roster_sha256':fingerprint(cells)}
    key = fingerprint(metadata)
    write_json(work/'expected.json',{'fingerprint':key,'cells':cells})
    write_json(path,{'fingerprint':key,'frozen_utc':now(),'identity':metadata})
    print(f'Locked {len(cells)} terminal keys across {len(tasks)} shards: {key}',flush=True)


def verify_lock(data,work):
    lock = read_json(work/'lock.json')
    ident = lock['identity']
    if lock['fingerprint']!=fingerprint(ident) or ident['source']!=source_inventory() or ident['runtime']!=runtime():
        raise RuntimeError('Lock/source/environment mismatch')
    for d, x in ident['test_data_sha256'].items():
        if x!=digest(data/f'{d}_test.parquet'):
            raise RuntimeError(f'Test file fingerprint changed: {d}')
    return lock


def work_task(data, work, fingerprint_id, task):
    d,m,i = task['dataset'],task['model'],task['start']
    dest = work/'shards'/f'{d}_{m}_{i:04}'
    dest.mkdir(parents=True,exist_ok=True)
    result, marker = dest/'trials.parquet', dest/'commit.json'
    if marker.exists():
        verify_shard(task,fingerprint_id,dest)
        return 0
    start = now()
    wall,cpu = perf_counter(),process_time()
    pred,bg = load_fit(data,work,d,m)
    if digest(work/'fits'/f'{d}_{m}'/'fit.json')!=read_json(work/'lock.json')['identity']['fits'][f'{d}_{m}']['metadata_sha256']:
        raise RuntimeError('Fit metadata outside lock')
    rows = pd.read_parquet(data/f'{d}_test.parquet').iloc[i:i+len(task['cases'])]
    if rows[['group_id','record_id']].to_dict('records')!=task['cases']:
        raise RuntimeError('Case roster mismatch')
    X = rows[list(FEATURES[d])].to_numpy()
    pred_score = pred(X)
    warm = pd.read_parquet(data/f'{d}_select.parquet').iloc[[0]][list(FEATURES[d])].to_numpy()[0]
    runner = Runner(pred,bg)
    t,c = perf_counter(),process_time()
    _,errs = case_runs(runner,warm,float(pred(warm[None,:])[0]),'warmup','warmup',d,m,'warmup',1)
    if errs:
        raise RuntimeError(f'Warmup failed: {errs}')
    warmup = {'wall_s':perf_counter()-t,'cpu_s':process_time()-c}
    all_runs,errors = [],[]
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter('always')
        for row,x,f in zip(rows.itertuples(index=False),X,pred_score):
            trials,issues = case_runs(runner,x,f,row.group_id,row.record_id,d,m,'test',REPEATS)
            all_runs.extend(trials)
            errors.extend(issues)
    validate_rows(task,all_runs)
    tmp = dest/f'trials.{os.getpid()}.tmp'
    pd.DataFrame(all_runs).assign(fingerprint=fingerprint_id).to_parquet(tmp,index=False)
    tmp.replace(result)
    write_json(dest/'diagnostics.json',{'errors':errors,'warnings':sorted({str(z.message) for z in w}),
              'setup':runner.setup,'warmup':warmup, 'host':host_info(), 'start':start,'end':now(),
              'case_scores':[{'case':row.group_id,'record_id':row.record_id,'score':f,'label':row.label}
                             for row,f in zip(rows.itertuples(index=False),pred_score)],
              'wall_s':perf_counter()-wall,'cpu_s':process_time()-cpu})
    write_json(marker,{'fingerprint':fingerprint_id, 'task':task, 'trials_sha256':digest(result),
                      'diagnostics_sha256':digest(dest/'diagnostics.json'), 'terminals':len(all_runs)})
    verify_shard(task,fingerprint_id,dest)
    print(f'committed {d}/{m}/{i:04}; {len(all_runs)} terminal, {len(errors)} failed',flush=True)
    return len(all_runs)


def validate_rows(task,rows):
    want = {(r['case'],r['method'],r['config'],r['seed']) for r in expect_task(task)}
    seen=set()
    ids_for = {r['group_id']:r['record_id'] for r in task['cases']}
    for r in rows:
        key = (r['case'], r['method'], f'Q{r["cap"]:03}' if r['cap'] else 'native', r['rng'])
        if key in seen or key not in want or r['record_id']!=ids_for[r['case']]:
            raise RuntimeError(f'Extra, duplicate or misaligned key {key}')
        if r['dataset']!=task['dataset'] or r['model']!=task['model'] or r['status'] not in ('ok','failed'):
            raise RuntimeError(f'Bad status or predictor for {key}')
        if r['cap'] and r['rng']!=random_id('test',r['dataset'],r['model'],r['case'],r['method'],r['cap'],r['repeat']):
            raise RuntimeError('Repeat namespace mismatch')
        if r['status']=='ok':
            if len(r['phi'])!=len(FEATURES[r['dataset']]) or not np.isfinite(r['phi']).all() or r['reason']:
                raise RuntimeError(f'Invalid vector/status {key}')
            if r['cap'] and not 1<=r['unique']<=r['charged']<=r['cap']:
                raise RuntimeError(f'Accounting failure {key}')
        elif not r['reason']:
            raise RuntimeError(f'Failed key has no reason {key}')
        seen.add(key)
    if seen!=want:
        raise RuntimeError(f'Missing {len(want-seen)} keys')


def verify_shard(task,fingerprint_id,dest):
    a = read_json(dest/'commit.json')
    if a['task']!=task or a['fingerprint']!=fingerprint_id or a['trials_sha256']!=digest(dest/'trials.parquet') or a['diagnostics_sha256']!=digest(dest/'diagnostics.json'):
        raise RuntimeError(f'Corrupt or stale completed shard {dest}')
    frame = pd.read_parquet(dest/'trials.parquet')
    if set(frame.fingerprint)!={fingerprint_id} or len(frame)!=a['terminals']:
        raise RuntimeError(f'Shard content identity mismatch: {dest}')
    validate_rows(task,frame.to_dict('records'))
    d = read_json(dest/'diagnostics.json')
    if { (r['case'],r['record_id']) for r in d['case_scores']}!={ (r['group_id'],r['record_id']) for r in task['cases']}:
        raise RuntimeError('Score companion key-set mismatch')
    return frame,d


def pre_registered_resolution(n):
    """Exact enumeration of CP decision probabilities under working iid group draws."""
    import scipy.stats as stats
    a=.05/8
    k=np.arange(n+1)
    lo=np.where(k>0, stats.beta.ppf(a/2,k,n-k+1),0.)
    hi=np.where(k<n, stats.beta.ppf(1-a/2,k+1,n-k),1.)
    return {'n':n,'k_sufficient':int(min(k[lo>=.9],default=n+1)),
            'k_insufficient_max':int(max(k[hi<.9],default=-1)),
            'operating_characteristics':{str(p):{'p_sufficient':float(binom.pmf(k,n,p)[lo>=.9].sum()),
                   'p_insufficient':float(binom.pmf(k,n,p)[hi<.9].sum())} for p in [.75,.80,.85,.88,.90,.92,.95,.98,1.]}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['fit','pilot','probe','lock','run'])
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--dataset',choices=list(FEATURES))
    parser.add_argument('--model',choices=['LR','MLP','GBT'])
    parser.add_argument('--workers',type=int,default=1)
    arg=parser.parse_args()
    if any(p['num_threads']!=1 for p in threadpool_info()):
        raise RuntimeError('Set OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 before launch')
    cells=[(d,m) for d,m in FAMILIES if (not arg.dataset or d==arg.dataset) and (not arg.model or m==arg.model)]
    if arg.stage in ('fit','pilot','probe'):
        if arg.stage=='pilot':
            write_json(arg.work/'equality_fixture.json', equality_fixture())
        op = {'fit':fit_cell,'pilot':preflight_cell,'probe':probe_cell}[arg.stage]
        with cf.ProcessPoolExecutor(max_workers=arg.workers) as pool:
            for out in cf.as_completed([pool.submit(op,arg.data,arg.work,d,m) for d,m in cells]):
                out.result()
    elif arg.stage=='lock':
        freeze(arg.data,arg.work)
        count=read_json(arg.data/'counts.json')
        write_json(arg.work/'precision.json',{d:pre_registered_resolution(count[d]['selected_rows']['test']) for d in FEATURES})
    else:
        lock=verify_lock(arg.data,arg.work)
        tasks=[t for t in lock['identity']['tasks'] if (t['dataset'],t['model']) in cells]
        if not tasks:
            raise RuntimeError('No selected scheduled tasks')
        with cf.ProcessPoolExecutor(max_workers=arg.workers) as pool:
            for out in cf.as_completed([pool.submit(work_task,arg.data,arg.work,lock['fingerprint'],t) for t in tasks]):
                out.result()


if __name__=='__main__':
    main()
