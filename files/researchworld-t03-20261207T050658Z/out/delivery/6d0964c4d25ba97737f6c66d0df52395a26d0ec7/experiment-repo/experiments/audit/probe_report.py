"""Development-only support forecasts and CPU worksheet; no test outcomes are opened."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import betabinom

from .metrics import matrix, pair_counts, score_cell
from .pipeline import FAMILIES, REPEATS, pre_registered_resolution, read_json, write_json


def prediction(k,n,N):
    # Jeffreys-prior beta-binomial design forecast, not a promised/observed coverage interval.
    a,b = k+.5,n-k+.5
    return {'dev_count':int(k),'dev_groups':n,'holdout_groups':N,'forecast_mean':float(N*a/(a+b)),
            'forecast_p025':int(betabinom.ppf(.025,N,a,b)),'forecast_p975':int(betabinom.ppf(.975,N,a,b))}


def developmental_precision(work,data):
    design = read_json(data/'counts.json')
    records=[]
    total_s = 0.
    for d,m in FAMILIES:
        model = f'{d}_{m}'
        N = design[d]['selected_rows']['test']
        probe = pd.read_parquet(work/'probe'/model/'trials.parquet')
        scored = score_cell(probe)
        cs = sorted(scored.case.unique())
        n = len(cs)
        kernel = scored[scored.method.eq('KERNEL')]
        mat = lambda field: matrix(kernel,'repeat',field,cs,range(4))
        pc=[pair_counts(t,v,s.astype(float),j.astype(float)) for t,v,s,j in
            zip(mat('display'),mat('valid'),mat('signed'),mat('joint'))]
        ak,au,aw = (sum(c[k] for c in pc) for k in ('anchor_agree','anchor_unknown','anchor_wrong'))
        base = kernel[kernel.repeat.eq(0)].set_index('case').loc[cs]
        pilot = pd.read_parquet(work/'pilot'/model/'trials.parquet')
        gate = read_json(work/'pilot'/model/'gate.json')
        # Oracle once/case, approximate calls rescaled from 4 to production R=16.
        cpu_est = (pilot.loc[pilot.cap.eq(0),'cpu_s'].sum() + pilot.loc[pilot.cap.gt(0),'cpu_s'].sum()*REPEATS/4)/pilot.case.nunique()*N
        overhead = (sum(x['cpu_s'] for x in gate['setup'].values())+gate['warmup']['cpu_s'])*np.ceil(N/16)
        leaf = N * np.mean([x.get('leaf_cpu_s',0.) for x in gate['crosschecks']]) if model=='GC_GBT' else 0.
        total_s += cpu_est+overhead+leaf
        payload={'dataset':d,'model':m,'registered_one_seed_resolution':pre_registered_resolution(N),
                 'oracle_known':int(base.known.sum()),'oracle_unknown':int((~base.known).sum()),
                 'anchor_agree':prediction(ak,n,N),'anchor_agree_unknown':int(au),'anchor_agree_wrong':int(aw),
                 'anchor_forecast_pr_at_least_51':float(betabinom.sf(50,N,ak+.5,n-ak+.5)),
                 'fragile':prediction((base.stratum=='fragile').sum(),n,N),
                 'separated':prediction((base.stratum=='separated').sum(),n,N),
                 'full_pilot':{'rows':len(pilot),'cpu_s_all_calls':pilot.cpu_s.sum(),'wall_s_all_calls':pilot.wall_s.sum(),
                               'parity_max_errors':{k:max(x[k] for x in gate['crosschecks'] if k in x)
                                                    for k in sorted({k for x in gate['crosschecks'] for k in x if 'vs_' in k})},
                               'cpu_s_projected':cpu_est+overhead+leaf,
                               'warm_setup':gate['setup'],'rss_kib_peak':gate['host']['rss_kib_peak']},
                 'same_cap_differences_dev':[]}
        for method in sorted(set(scored.method)-{'KERNEL'}):
            other = scored[scored.method.eq(method)]
            a,b = [matrix(x,'repeat','joint',cs,range(4)).astype(float) for x in (other,kernel)]
            usable = np.isfinite(a).all(axis=1)&np.isfinite(b).all(axis=1)
            # Pair by group; inner differences use independent seed namespaces.
            x = a[usable]-b[usable]
            meas = {'method':method,'paired_groups':int(usable.sum()),'repeats':4}
            if len(x)>1:
                s2 = np.var(x.mean(axis=1),ddof=1)
                w = np.var(x,axis=1,ddof=1).mean()
                bvar = max(0.,s2-w/4)
                bwidth = 1.96*np.sqrt((bvar+w/REPEATS)/N)
                rng = np.random.default_rng(91042)
                curves=[]
                for idx in rng.integers(len(x),size=(2048,len(x))):
                    z=x[idx]
                    w2 = np.var(z,axis=1,ddof=1).mean()
                    vv = max(0.,np.var(z.mean(axis=1),ddof=1)-w2/4.)
                    curves.append(1.96*np.sqrt((vv+w2/REPEATS)/N))
                meas.update(paired_mean=float(x.mean()),paired_group_sd=float(np.sqrt(s2)),within_var=float(w),
                            estimated_between_var=float(bvar),expected_halfwidth=float(bwidth),
                            bootstrap_halfwidth_range=[float(z) for z in np.quantile(curves,[.025,.975])],
                            zero_observed_variance=bool(s2==0. and w==0.))
            payload['same_cap_differences_dev'].append(meas)
        # Same-case full pilot actual spend (rows are physical queries, not mask caps).
        payload['full_pilot']['resources']=(pilot[pilot.cap.gt(0)].groupby(['method','cap'])
            .agg(trials=('case','size'),min_masks=('charged','min'),max_masks=('charged','max'),
                 min_model_rows=('model_rows','min'),max_model_rows=('model_rows','max'),
                 p95_cpu_s=('cpu_s',lambda z:z.quantile(.95))).reset_index().to_dict('records'))
        records.append(payload)
    return {'scope':'development only; forecasts project fixed holdout group counts, not results',
            'forecast_memo':'Beta-binomial support forecast and paired pilot variance projection with resampled development groups; zero pilot variation does not guarantee zero future variation.',
            'projected_explanation_CPU_hours':total_s/3600.,'cells':records}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--work',type=Path,required=True)
    a=p.parse_args()
    write_json(a.work/'dev_precision.json',developmental_precision(a.work,a.data))


if __name__=='__main__':
    main()
