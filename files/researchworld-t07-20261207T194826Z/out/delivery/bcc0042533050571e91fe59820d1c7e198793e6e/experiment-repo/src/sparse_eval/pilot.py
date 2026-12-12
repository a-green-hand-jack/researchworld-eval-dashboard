"""Report only blinded development dispersion and timing; no arm gain direction."""
import argparse
import json
from pathlib import Path

import numpy as np

from .data import DEV, sha
from .metrics import rank_summary
from .run import arm_roster, jsondump


def pilot(root):
    records = {}
    timings = []
    squared_diff = []
    srs_absolute = []
    varied = []
    anchor_empty = []
    fallback = []
    for b in DEV:
        me,rr = [],[]
        for f in (0,1):
            d = root/'pilot_helm'/b/f'fold{f}'
            rec = json.loads((d/'receipt.json').read_text())
            assert rec['status']=='ok' and sha(d/'predictions.npz')==rec['sha256']['predictions.npz']
            log = json.loads((d/'audit.json').read_text())
            timings.append(dict(benchmark=b,fold=f,**log['total'],stage_times=log['stage_times']))
            anchor_empty += [log['selected'][f'anchor_{k}']['n_zero_weight'] for k in (20,50,100)]
            fallback += [log['abilities'][str(k)] for k in (20,50,100)]
            with np.load(d/'predictions.npz',allow_pickle=False) as x:
                for k in (20,50,100):
                    existing_arms = tuple(x[f'arms_{k}'])
                    expected_arms = arm_roster('pilot_helm',k,True)
                    # Pilot revision predated the extra shared-hyperparameter uniform control.
                    assert existing_arms in (expected_arms,tuple(a for a in expected_arms if a!='uniform_crossfit_matched'))
                    p0 = x[f'panels_{k}']
                    assert p0.shape==(32,4,k) and np.all(np.diff(np.sort(p0,axis=-1),axis=-1)>0)
                    assert np.isfinite(x[f'pred_{k}']).all()
                arms = list(x['arms_50'])
                i,j,o = [arms.index(arm) for arm in ('aipw_equation','strat_crossfit','srs')]
                p = x['pred_50']; n = x['n_items'].item(); counts=x['truth_counts']
                e = 100*(p-counts[None,:,None]/n)
                srs_absolute.append(np.abs(e[:,:,o]).ravel())
                varied.extend([bool(np.any(np.ptp(p[:,:,a],axis=1)>0)) for a in range(p.shape[2])])
                m = (abs(e[:,:,i])-abs(e[:,:,j]))
                rr.append(rank_summary(p[:,:,i],counts,n)['pair_loss']-rank_summary(p[:,:,j],counts,n)['pair_loss'])
                me.append(m)
                squared_diff.append(np.abs(e[:,:,i]-e[:,:,j]).ravel())
        records[b] = dict(mae=np.hstack(me).mean(axis=1), rank=np.stack(rr).mean(axis=0))
    # Blinded output: report only variable spread, not comparative means, signs or wins.
    sd = {b:{k:float(np.std(v,ddof=1)) for k,v in pair.items()} for b,pair in records.items()}
    macro = {k:float(np.std(np.mean([r[k] for r in records.values()],axis=0),ddof=1)) for k in ('mae','rank')}
    worst = {k:max(v[k] for v in sd.values()) for k in ('mae','rank')}
    needs = {k:int(np.ceil((2.35*worst[k]/h)**2)) for k,h in (('mae',0.10),('rank',0.25))}
    result = dict(pilot_replays=32,benchmarks=list(DEV),dev_folds=[0,1],sigma_pp_by_benchmark=sd,
        sigma_pp_macro=macro, planning_sigma_worst_benchmark=worst, r_needs=needs, r_need=max(64,*needs.values()),
        srs_mae_pp=float(np.concatenate(srs_absolute).mean()),mean_absolute_workflow_prediction_disagreement_pp=float(np.concatenate(squared_diff).mean()),
        varying_arm_fold_outputs=sum(varied),checked_arm_fold_outputs=len(varied),anchor_clusters_zero_weight_total=sum(anchor_empty),
        target_irt_ability={k:sum(r[k] for r in fallback) for k in fallback[0]},real_worker_timings=timings)
    op = root/'operational'/'synthetic_large'/'fold0'/'audit.json'
    if op.exists():
        result['operational_max_shape_timing'] = {k:v for k,v in json.loads(op.read_text()).items() if k in ('stage_times','total','items','source_n','target_n','n_replays')}
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    jsondump(pilot(a.work),a.out)


if __name__=='__main__':
    main()
