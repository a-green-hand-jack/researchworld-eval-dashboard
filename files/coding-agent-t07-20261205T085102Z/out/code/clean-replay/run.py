"""Replay benchmark compression; predictors never receive full target rows."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import resource
import sys
import time

import joblib
import numpy as np
from sklearn.model_selection import GroupKFold, KFold
from threadpoolctl import threadpool_limits

from methods import Archive, audit_panels, audit_predict, design_variance, irt_predict

DATA = ('arc_challenge','bbh','gpqa','ifeval','mmlu_pro','musr','openllm_math',
        'commonsense','gsm','legalbench','math','med_qa','mmlu')
OPEN = DATA[:7]
HELM = DATA[7:]
BUDGETS = (16, 32, 64)
METHODS = ('srs','strat','random_ridge','aipw','anchor','irt','greedy',
           'core_survey','audited','audit25','audit75')
PROTOCOLS = ('org','row','helm','nonzero')
SEED = 903729
REPS = 64
FOLDS = 5


def load(root, d, protocol):
    p = Path(root)/'scores'
    x = joblib.load(p/f'{d}.jbl')  # Use only trusted, hash-checked pinned files.
    assert x.ndim == 2 and np.all((x == 0) | (x == 1))
    input_shape = x.shape
    row = np.arange(len(x))
    if d in OPEN:
        names = joblib.load(p/f'{d}_models.jbl')
        assert len(names) == len(x) and all(isinstance(s, str) for s in names)
        seen = {}; keep = []
        for i, s in enumerate(names):
            if s in seen:
                assert np.array_equal(x[i], x[seen[s]])
            else:
                seen[s] = i
                keep.append(i)
        ids = np.array(names)[keep]
        groups = np.array([s.split('/')[0].casefold() if '/' in s else '(unqualified)' for s in ids])
        x, row = x[keep], row[keep]
    else:
        ids = np.array([f'{d}:{i}' for i in row]); groups = ids.copy()
    zeros = int((~x.any(axis=1)).sum())
    if protocol == 'nonzero':
        nz = x.any(axis=1)
        x, row, ids, groups = x[nz], row[nz], ids[nz], groups[nz]
    return x.astype(np.uint8), row, ids, groups, input_shape, zeros


def split(x, groups, protocol):
    if protocol in ('org','nonzero'):
        res = list(GroupKFold(FOLDS).split(x, groups=groups))
        assert all(not set(groups[train]) & set(groups[test]) for train,test in res)
    else:
        res = list(KFold(FOLDS, shuffle=True, random_state=SEED).split(x))
    assert np.array_equal(np.sort(np.concatenate([test for _,test in res])), np.arange(len(x)))
    return res


def rng(d, protocol, fold, channel, k=0):
    return np.random.default_rng(np.random.SeedSequence([SEED, DATA.index(d), PROTOCOLS.index(protocol),
                                                        fold, channel, k]))


def fit_fold(source, target, d, protocol, fold, reps):
    """Scoring wrapper slices target matrix before calling each prediction function."""
    fit = Archive(source)
    core_order = fit.greedy(max(BUDGETS))
    a, b = fit.score_irt()
    N = source.shape[1]
    uniform_rng = rng(d, protocol, fold, 0)
    uniforms = np.stack([uniform_rng.choice(N, max(BUDGETS), replace=False) for _ in range(reps)])
    ret = {'uniform': uniforms, 'greedy_panel': core_order}
    truth = target.mean(1)
    for k in BUDGETS:
        suf = f'_{k}'
        pred = dict(srs=[], aipw=[], random_ridge=[])
        for idx in uniforms[:, :k]:
            y = target[:, idx].astype(float)
            pred['srs'].append(y.mean(1)); pred['aipw'].append(fit.aipw(idx,y))
            pred['random_ridge'].append(fit.direct(idx,y))
        pred = {m:np.array(vals) for m, vals in pred.items()}
        ret['var_srs'+suf] = truth * (1-truth) * (N-k) / (N-1) / k
        anchors, w = fit.anchor(k, int(rng(d, protocol, fold, 1, k).integers(2**31)))
        ret['anchor_panel'+suf] = anchors
        ret['anchor_weights'+suf] = w
        yy = target[:, anchors].astype(float)
        stat = {'anchor': yy @ w, 'irt': irt_predict(a,b,anchors,yy),
                'greedy':fit.direct(core_order[:k],target[:,core_order[:k]].astype(float))}
        pred.update({m:np.broadcast_to(yhat, (reps,len(truth))) for m,yhat in stat.items()})
        configs = [('strat', 0, 2), ('audited', k//2, 3)]
        if k == 32:
            configs.extend([('audit25',k//4,4), ('audit75',3*k//4,5)])
        for name, c, channel in configs:
            core = core_order[:c]
            tail,sizes,ns,pos = audit_panels(fit.order,core,k-c,reps,rng(d,protocol,fold,channel,k))
            panel = np.column_stack([np.broadcast_to(core, (reps,c)), tail[pos]])
            ret['panel_'+name+suf] = panel
            ret['sizes_'+name+suf] = sizes
            ret['allocation_'+name+suf] = ns
            observed = target[:,core].astype(float)
            p = fit.aux(core,observed,tail) if c else None
            pred_a,pred_s = audit_predict(observed, target[:, tail[pos]].astype(float), p,pos,sizes,ns)
            pred[name] = pred_a.T
            # These oracle calculations are run only after panel construction/scoring.
            residual = target[:, tail].astype(float)
            if name == 'audited':
                pred['core_survey'] = pred_s.T
                ret['var_core_survey'+suf] = design_variance(residual,sizes,ns,N)
            ret['var_'+name+suf] = design_variance(residual if p is None else residual-p,sizes,ns,N)
        names = tuple(m for m in METHODS if k == 32 or m not in ('audit25','audit75'))
        assert set(names) == set(pred)
        stack = np.stack([pred[m] for m in names], axis=1)
        assert stack.shape == (reps,len(names),len(truth)) and np.isfinite(stack).all()
        ret['methods'+suf] = np.array(names)
        ret['pred'+suf] = stack
    for key,m in ret.items():
        if key.startswith(('panel_', 'anchor_panel')) or key in ('uniform','greedy_panel'):
            assert m.min() >= 0 and m.max() < N and np.all(np.diff(np.sort(m,axis=-1),axis=-1)>0)
    return ret


def run(job):
    d,protocol,fold,root,out,reps,dev = job
    filename = Path(out)/f'{protocol}-{d}-{fold}.npz'
    if filename.exists():
        raise FileExistsError(f'{filename}: choose a new output directory or --resume')
    with threadpool_limits(limits=1):
        t, cpu = time.perf_counter(), time.process_time()
        x, row, ids, groups, input_shape, zeros = load(root,d,protocol)
        outer = split(x,groups,protocol)
        train,test = outer[fold]
        if dev:  # Inner development uses no target rows of the outer fold.
            train_i,test_i = next(KFold(3,shuffle=True,random_state=SEED).split(train))
            train,test = train[train_i],train[test_i]
        assert not set(train) & set(test)
        ret = fit_fold(x[train],x[test],d,protocol,fold,reps)
        ret.update(train_rows=row[train], target_rows=row[test], ids=ids[test], groups=groups[test],
                   truth=x[test].mean(axis=1), input_shape=input_shape, retained=len(x),
                   retained_groups=len(set(groups)), zeros_before_filter=zeros, protocol=protocol,
                   dataset=d, fold=fold, dev=dev)
        # Atomic per-fold checkpoint; exact arrays for independent comparison.
        temp = filename.with_suffix('.tmp.npz')
        np.savez_compressed(temp, **ret)
        temp.replace(filename)
        return dict(path=str(filename), seconds=time.perf_counter()-t, cpu_seconds=time.process_time()-cpu,
                    worker_hwm_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    source=len(train), target=len(test))


def validate_existing(path, job):
    d,p,f,_root,_out,reps,dev = job
    with np.load(path) as z:
        assert (str(z['dataset']),str(z['protocol']),int(z['fold']),bool(z['dev'])) == (d,p,f,dev)
        assert all(len(z[f'pred_{k}']) == reps for k in BUDGETS)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--data', default='upstream/data'); cli.add_argument('--out', default='results/raw')
    cli.add_argument('--workers', type=int, default=4); cli.add_argument('--resume', action='store_true')
    cli.add_argument('--dev', action='store_true'); args = cli.parse_args()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    protocols = {'org': OPEN, 'row': OPEN, 'helm': HELM, 'nonzero': ('openllm_math',)}
    todo = [(d,p,f,args.data,args.out,REPS,args.dev) for p,ds in protocols.items() for d in ds for f in range(FOLDS)]
    if args.dev:
        todo = [(d,'org',0,args.data,args.out,8,True) for d in ('arc_challenge','mmlu_pro')]
    if args.resume:
        missing = []
        for job in todo:
            d,p,f,*_ = job
            path = Path(args.out)/f'{p}-{d}-{f}.npz'
            if path.exists():
                validate_existing(path,job)
            else:
                missing.append(job)
        todo = missing
    t = time.perf_counter()
    print(json.dumps(dict(stage='start',planned=len(todo),workers=args.workers,dev=args.dev,
                          python=sys.version,seed=SEED,reps=todo[0][5] if todo else None)), flush=True)
    runs = []
    with ProcessPoolExecutor(args.workers) as ex:
        for row in ex.map(run,todo):
            runs.append(row)
            print(json.dumps(row), flush=True)
    print(json.dumps(dict(stage='end', completed=len(runs), seconds=time.perf_counter()-t,
                          cpu_seconds=sum(m['cpu_seconds'] for m in runs),
                          max_worker_hwm_kib=max((m['worker_hwm_kib'] for m in runs), default=0))), flush=True)


if __name__ == '__main__':
    main()
