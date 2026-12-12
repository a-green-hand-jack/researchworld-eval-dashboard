"""Source-only optimizer cap diagnostic; never used to select on outer outcomes."""
import argparse
import json
from pathlib import Path
from time import perf_counter, process_time
import resource

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from audit import impute
import baselines as bl
from data import load
from splits import outer, folds, seed, equal_group_weights


def check(bench, data):
    x, names = load(data, bench)
    reg, rep, f, source, _, ids, gs, *_ = next(outer(names, len(x), bench))
    fit_seed = seed(seed(bench, reg, rep, f), 'irt')
    # Same first internal source partition and IRT initialization as the lock.
    tr, val = next(folds(gs[source], 3, seed(seed(bench, reg, rep, f), 'inner')))
    mat, y = x[source[tr]], x[source[val]]
    truth = y.mean(axis=1)
    weights = equal_group_weights(gs[source[val]])
    by_cap = {}
    for cap in (160, 320):
        t0, c0 = perf_counter(), process_time()
        bl.IRT_MAX_ITER = cap
        by_cap[cap] = bl.irt_path(mat, bl.DIMS, seed(fit_seed, 0, 'init'))
        print(json.dumps(dict(benchmark=bench, max_iter=cap, elapsed_s=perf_counter()-t0,
                              cpu_s=process_time()-c0, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)), flush=True)
    for d in bl.DIMS:
        forecasts = []
        item_lists = []
        fits = []
        for cap in (160, 320):
            mdl = by_cap[cap][d]
            fits.append(mdl.meta)
            ids,_mass,_meta = bl.cluster(mdl.features(),50,seed(fit_seed,0,d,50,'irt_cluster'),10,True)
            item_lists.append(ids)
            p,_meta = mdl.predict(y[:,ids],ids)
            pred = impute(y[:,ids],p,ids)
            forecasts.append(pred)
        pp = forecasts[1]-forecasts[0]
        selected = item_lists[0]
        p, _ = by_cap[320][d].predict(y[:,selected],selected)
        fixed_change = impute(y[:,selected],p,selected)-forecasts[0]
        yield dict(benchmark=bench,regime=reg,outer_partition=rep,outer_fold=f,inner_fold=0,
                   budget=50,dimension=d,source_fit_n=len(tr),source_validation_n=len(y),
                   jaccard=len(np.intersect1d(*item_lists))/len(np.union1d(*item_lists)),
                   mae_change_pp=float(weights@np.abs(pp))*100,
                   fixed_panel_mae_change_pp=float(weights@np.abs(fixed_change))*100,
                   **{f'{field}_{cap}':fit[field] for cap,fit in zip((160,320),fits)
                      for field in ('success','iterations','objective_per_bit','gradient_inf')},
                   **{f'mae_{cap}_pp':float(weights@np.abs(z-truth))*100 for cap,z in zip((160,320),forecasts)})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    with threadpool_limits(limits=1):
        for b in ('math','gpqa','mmlu_pro'):
            df=pd.DataFrame(list(check(b,a.data)))
            df.to_csv(a.out/f'{b}_irt_stability.csv',index=False,float_format='%.12g')
