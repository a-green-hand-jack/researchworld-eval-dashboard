"""Descriptive selector agreements and panel frequencies from sealed main_r0 metadata."""
import argparse
import json
from pathlib import Path

import pandas as pd


POLICIES = ('fva','pooled','row_valid')


def report(cases, plan, out):
    choices, agreements = [], []
    for dataset in ('mteb','oll'):
        main = cases/dataset/'main_r0'
        cfg = json.loads((main/'COMPLETE.json').read_text())
        if cfg['partial'] or cfg['setting']!='main' or cfg['repeat']!=0:
            raise ValueError('Expected main_r0 sealed cases')
        src = json.loads((plan/f'{dataset}.json').read_text())
        task_names = src['task_names']
        for wd in sorted(main.glob('f*')):
            for episode in [*src['audit'],src['deployment']]:
                p = wd/f'{episode["id"]}.json'
                if not p.exists():
                    continue
                data = json.loads(p.read_text())
                keys = dict(dataset=dataset, fold=wd.name, episode=data['episode'], mode=data['mode'])
                for k in (1,3):
                    picked = {g:tuple(data['panels'][g][:k]) for g in POLICIES}
                    for g,panel in picked.items():
                        choices.append(keys | dict(k=k,policy=g,first_task=task_names[panel[0]],
                                       order=' | '.join(task_names[j] for j in panel),
                                       task_set=' | '.join(task_names[j] for j in sorted(panel))))
                    for g in POLICIES[1:]:
                        fva,base = picked['fva'],picked[g]
                        agreements.append(keys | dict(k=k,lhs='fva',rhs=g,
                                                same_set=set(fva)==set(base),same_order=fva==base,
                                                shared_tasks=len(set(fva)&set(base))))
    choices = pd.DataFrame(choices)
    agree = pd.DataFrame(agreements)
    counts = agree.groupby(['dataset','mode','k','lhs','rhs']).agg(
               fold_episode_count=('fold','size'), same_set=('same_set','sum'),
               same_order=('same_order','sum'), mean_shared_tasks=('shared_tasks','mean')).reset_index()
    freqs = choices.groupby(['dataset','mode','episode','k','policy','first_task','task_set']).size().reset_index(name='fold_count')
    out.mkdir(parents=True,exist_ok=True)
    for name,df in [('panel_by_fold',choices),('panel_agreements',counts),('panel_frequencies',freqs)]:
        df.to_csv(out/f'{name}.csv',index=False,float_format='%.10g')
    print(counts.to_string(index=False),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases',type=Path,required=True)
    p.add_argument('--plans',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    report(a.cases,a.plans,a.out)
