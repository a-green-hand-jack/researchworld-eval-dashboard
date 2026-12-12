"""Supplemental exact background-size sweep, reusing the frozen audit rows and B=32 draws."""
from argparse import ArgumentParser
import json
from pathlib import Path
from time import perf_counter, process_time

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from analyze import boot_weights, reason, stats
from data import DATA_SEED, load, split
from estimators import exact_from_values
from models import fit_tree, fit_neural

SIZES = (8, 16, 32, 64, 128)
EXTEND_SEED = 31459


def extend(train, anchors, seed):
    """Append training-only donors without replacement to each ordered anchor.

    Retaining the original order and extending among the remaining training
    indices makes each prefix a uniform sample marginally, without requiring
    that different sizes be independent. Different draws can overlap.
    """
    indices = []
    for k, anchor in enumerate(anchors):
        rng = np.random.default_rng([EXTEND_SEED, seed, k])
        avail = np.setdiff1d(train, anchor)
        extra = rng.choice(avail, SIZES[-1]-len(anchor), replace=False)
        indices.append(np.r_[anchor,extra])
    return np.stack(indices)


def sweep(a):
    cpu, start = process_time(), perf_counter()
    ds, family = a.dataset, a.model
    x, y, ids, features, cat, _ = load(a.data,ds)
    train, val, _, audit, anchor = split(len(x),ds)
    seed = DATA_SEED[ds]+901
    f,_ = fit_tree(x,y,train,val,seed) if family=='tree' else fit_neural(x,y,train,val,cat,seed)
    donors = extend(train,anchor,DATA_SEED[ds])
    assert np.all(donors[:,:32] == anchor)
    assert all(len(set(row))==SIZES[-1] and set(row)<=set(train) for row in donors)
    with np.load(a.cases/f'{ds}-{family}.npz') as z:
        assert np.array_equal(ids[audit],z['row_id'][~z['calibration']])
        assert np.array_equal(ids[anchor],z['bg_id'])
        frozen = z['ref'][~z['calibration']]
        expected_margin = z['margin'][~z['calibration']]
    xa = x[audit]
    d = xa.shape[1]
    margin = f.predict(xa)
    assert np.max(np.abs(margin-expected_margin)) < 1e-5
    ref = np.empty((len(SIZES),len(audit),len(donors),d))
    baselines = np.empty((len(SIZES),len(donors)))
    all_masks = np.arange(1<<d,dtype=np.int32) if d<=10 and family=='neural' else np.empty(0,np.int32)
    for k,row in enumerate(donors):
        total = np.zeros((len(audit),d))
        start_i = 0
        for j,end_i in enumerate(SIZES):
            seg = x[row[start_i:end_i]]
            # Difference of nested sets. Exact values are linear in donor games;
            # scoring segments avoids redundant evaluations at smaller sizes.
            if family=='tree':
                sub = f.explainer(seg).shap_values(xa,check_additivity=False)
            elif d<=10:
                sub = np.stack([exact_from_values(f.oracle(case,seg,all_masks)) for case in xa])
            else:
                sub = np.stack([f.donor_reference(case,seg,all_masks)[0] for case in xa])
            total += len(seg)*sub
            ref[j,:,k] = total/end_i
            baselines[j,k] = f.predict(x[row[:end_i]]).mean()
            start_i = end_i
        print(f'{ds}/{family} draw {k+1}/{len(donors)} ({perf_counter()-start:.1f}s)',flush=True)
    max_verify = float(np.max(np.abs(ref[SIZES.index(32)]-frozen)))
    max_efficiency = float(np.max(np.abs(ref.sum(-1) - (margin[None,:,None]-baselines[:,None,:]))))
    assert max_verify < 3e-5 and max_efficiency < 3e-5
    a.out.mkdir(parents=True,exist_ok=True)
    root = a.out/f'{ds}-{family}'
    np.savez_compressed(root.with_suffix('.npz'),ref=ref,bg_id=ids[donors],row_id=ids[audit],
                        sizes=np.array(SIZES),v0=baselines,margin=margin)
    log = dict(dataset=ds,model=family,sizes=SIZES,audit_cases=len(audit),n_draws=len(donors),features=features,
               model_seed=seed,extension_seed=EXTEND_SEED,anchor_max_abs_error=max_verify,
               efficiency_max_abs_error=max_efficiency,cpu_s=process_time()-cpu,wall_s=perf_counter()-start)
    root.with_suffix('.json').write_text(json.dumps(log,indent=2)+'\n')
    print(log,flush=True)


def summarize(a):
    rows=[]
    files=sorted(a.out.glob('*.json'))
    assert len(files)==8
    for path in files:
        m=json.loads(path.read_text())
        with np.load(path.with_suffix('.npz')) as z:
            assert tuple(z['sizes'])==SIZES
            r=reason(z['ref'],reference=True)[0]
        ds, family=m['dataset'],m['model']
        mismatched=r[:,:,:1]!=r[:,:,1:]
        by_case=mismatched.mean(-1)
        w=boot_weights(ds,m['audit_cases'])
        for i,size in enumerate(SIZES):
            rows.append(dict(dataset=ds,model=family,size=size,n=m['audit_cases'],
                             **stats('swap',by_case[i],w),
                             **stats('at_least_one',mismatched[i].any(axis=-1).astype(float),w),
                             **stats('delta_from_32',by_case[i]-by_case[SIZES.index(32)],w),
                             ambiguous_rate=(r[i]==0).mean(),cpu_s=m['cpu_s'],wall_s=m['wall_s'],
                             anchor_max_abs_error=m['anchor_max_abs_error'],
                             efficiency_max_abs_error=m['efficiency_max_abs_error']))
    a.summary.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).to_csv(a.summary,index=False,float_format='%.9g')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=Path('data'))
    p.add_argument('--cases',type=Path,default=Path('results/cases'))
    p.add_argument('--out',type=Path,default=Path('results/bg_size'))
    p.add_argument('--summary',type=Path,default=Path('results/summary/background_size.csv'))
    p.add_argument('--dataset',choices=DATA_SEED)
    p.add_argument('--model',choices=('tree','neural'))
    p.add_argument('--summarize',action='store_true')
    args=p.parse_args()
    with threadpool_limits(limits=1):
        if args.summarize:
            summarize(args)
        elif args.dataset and args.model:
            sweep(args)
        else:
            p.error('provide --summarize or both --dataset and --model')
