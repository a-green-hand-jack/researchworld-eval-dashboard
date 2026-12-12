"""Gate a development regime without reading signs of estimated width effects."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .analyze import load_panel, opportunity
from .worker import config_for, ids_for, read_plan, sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--raw',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    p=read_plan(args.plan)
    assert p['phase']=='development'
    report=dict(plan_sha256=sha(args.plan),status='no_complete_passing_config',selected=None,ladder=[])
    for panel in p['primary_selection_first_passing']:
        rows,missing=load_panel(args.plan,p,panel,args.raw,complete=False)
        c=config_for(p,panel)
        x={'panel':panel,'config':c,'missing_blocks':missing,'complete_n':len(rows)}
        report['ladder'].append(x)
        if missing:
            x['status']='not_evaluated_all_declared_blocks_missing' if not rows else 'partially_run_not_adjudicated'
            # No cherry-picking by skipping an unresolved earlier rung.
            break
        assert len(rows)==6 and len(ids_for(p,panel))==6
        o=opportunity([row for row,_,_ in rows],c['horizon'])
        x['opportunity']=o
        x['checks']={
            'narrow_fit_by_half_at_least_4':o['n_N_fit_by_half']>=4,
            'waiting_H_quarter_at_least_3':o['n_waiting_with_Hquarter_followup']>=3,
            'delayed_N_events_at_least_2':o['n_N_fit_then_G_delayed']>=2,
            'verified_active_forks_at_least_3':o['n_verified_active']>=3,
            'valid_joint_positive_headroom':o['directional_gate_plus'],
        }
        x['status']='passes' if all(x['checks'].values()) else 'fails_exposure_gates'
        if x['status']=='passes':
            report.update(status='provisional_pending_same_regime_sham_and_confirmation_freeze', selected=panel)
            break
    args.out.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')


if __name__=='__main__':
    main()
