"""Generate confirmation configuration from the blinded sizing output, not outcome means."""
import argparse
import json
import math
from pathlib import Path

from .data import BUDGETS,HELM,OPEN,ROOT,manifest,sha
from .run import code_id,jsondump


def freeze(report,base,dest):
    rz = report['r_need']
    assert report['pilot_replays']==32 and report['varying_arm_fold_outputs']==report['checked_arm_fold_outputs']
    op = report['operational_max_shape_timing']
    assert op['items']==12032
    replays = {'publisher_openllm':{str(k):(rz if k==50 else 128) for k in BUDGETS},
               'row_openllm':{str(k):128 for k in BUDGETS},'row_helm':{str(k):128 for k in BUDGETS}}
    benchmarks = {'publisher_openllm':OPEN,'row_openllm':OPEN,'row_helm':HELM}
    # Use largest synthetic cell for *every* worker; 2x safety for scoring, retries, new uniform arm and archival IO.
    t = op['stage_times']
    cper = {k:t[f'panel_replays_{k}']['cpu']/op['n_replays'] for k in BUDGETS}
    setup = op['total']['cpu']-sum(cper.values())*op['n_replays']
    fore = sum(5*len(benchmarks[p])*(setup+sum(cper[k]*replays[p][str(k)] for k in BUDGETS)) for p in benchmarks)/3600
    gate = 2*fore <= 90
    if not gate:
        raise RuntimeError(f'Operational gate unresolved; revise before continuing without seeing comparative means ({fore:.1f} cpu hours)')
    reg = dict(benchmarks=benchmarks,folds={p:list(range(5)) for p in benchmarks},replays=replays,
        budgets={p:BUDGETS for p in benchmarks},irt_epochs=2000,optional_four_way={'publisher_openllm':True},
        publisher_exp_reweights=2000, paired_levels=[.95,.975], diagnostic_panel_count=32, primary=dict(panel='publisher_openllm',budget=50,
        candidate='strat_crossfit',reference='aipw_equation',mae_margin_pp=.5,rank_margin_pair_loss_pp=1.),
        frozen_code=code_id(),frozen_scorer=sha(ROOT/'src/sparse_eval/metrics.py'),frozen_data_digests=sha(ROOT/'design/data.sha256'),
        blinded_pilot=dict(rz_primary=rz, benchmark_based_sd=report['planning_sigma_worst_benchmark'], planning_critical=2.35,
            assumed_mae_halfwidth_pp=2.35*report['planning_sigma_worst_benchmark']['mae']/math.sqrt(rz),
            assumed_rank_halfwidth_pair_loss_pp=2.35*report['planning_sigma_worst_benchmark']['rank']/math.sqrt(rz)),
        dispatch_forecast=dict(cold_cpu_seconds=setup,per_draw_cpu_seconds=cper,worker_hours_all_as_largest_shape=fore,
            guard_multiplier=2, guarded_worker_hours=2*fore, worker_hour_protected_cap=90, four_way_gate_passed=gate),
        resampling_note='All intervals target fixed-roster replays; weight perturbations are separate sensitivity summaries.')
    jsondump(manifest(base),dest/'roster.json')
    reg['frozen_roster']=sha(dest/'roster.json')
    jsondump(reg,dest/'confirmation.json')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--pilot-report',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    freeze(json.loads(a.pilot_report.read_text()),a.data,a.out)

if __name__=='__main__':
    main()
