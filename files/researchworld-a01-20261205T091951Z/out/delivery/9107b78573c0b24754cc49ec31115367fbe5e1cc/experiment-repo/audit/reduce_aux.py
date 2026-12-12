"""Check auxiliary ledgers and reduce matched scenario and effort summaries."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
from statistics import median

from .census import CAPS, CLASSES, RULES, has, read_jsonl, widths
from .sources import dump


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def stats(values):
    if not values:
        return dict(n=0,min=None,median=None,max=None)
    return dict(n=len(values),min=float(min(values)),median=float(median(values)),max=float(max(values)))


def extrema(cases,m):
    out={}
    for r in RULES:
        caps = [F(v['fronts'][r][-1])*100 for v in cases if v['fronts'][r][-1] is not None]
        ks = [next((i for i,c in enumerate(v['fronts'][r]) if c is not None),None) for v in cases]
        grid=[]
        for i,c in enumerate(CAPS):
            nums=[v['cuts'][i]['margin'][r]['min_k'] for v in cases if v['cuts'][i]['margin'][r]['min_k'] is not None]
            grid.append(dict(cap_pp=float(c*100),least_k=stats(nums)))
        out[r]=dict(min_cap_pp_at_full_width=stats(caps),min_k_at_cap_100pp=stats([v for v in ks if v is not None]),fixed_caps=grid)
    both=[v for v in cases if all(v['fronts'][r][-1] is not None for r in RULES)]
    capdiff=[100*(F(v['fronts']['mean'][-1])-F(v['fronts']['median'][-1])) for v in both]
    kdiff=[next(i for i,c in enumerate(v['fronts']['mean']) if c is not None)-
           next(i for i,c in enumerate(v['fronts']['median']) if c is not None) for v in both]
    def diff(v):
        return dict(values=stats(v),positive=sum(a>0 for a in v),zero=sum(a==0 for a in v),negative=sum(a<0 for a in v))
    grid_reversals=0
    for v in cases:
        dirs=set()
        for cut in v['cuts']:
            for k in widths(m):
                a,b=(has(k,cut['margin'][r]['min_k']) for r in RULES)
                if a!=b:
                    dirs.add(a)
        if len(dirs)==2:
            assert v['class']=='reversal'
            grid_reversals+=1
    return dict(n=len(cases),per_rule=out,both_attainable_n=len(both),paired_mean_minus_median=
                dict(min_cap_at_full_width_pp=diff(capdiff),min_width_at_cap_100pp=diff(kdiff)),
                reversal_observed_at_reporting_cuts_n=grid_reversals)


def counted(records):
    ct=Counter(r['class'] for r in records)
    return {v:ct[v] for v in CLASSES}


def scenario_records(sfile, ref, ro):
    data=read(sfile)
    tag=data['scenario']
    cases=read_jsonl(sfile.with_name(f'{tag}-cases.jsonl.gz'))
    members=read_jsonl(sfile.with_name(f'{tag}-membership.jsonl.gz'))
    assert len(cases)==data['paired_n'] and cases.keys()=={k for k,v in members.items() if v['status']=='target'}
    col=all(v['baseline_mean_rank']==ro[k]['baseline_mean_rank'] if k in ro else v['baseline_mean_rank'] is None for k,v in members.items())
    assert col and sum(v['eligible'] for v in members.values())==data['field_n']
    for cell in data['full_cohort_own_grid']:
        assert sum(cell['counts'].values())==len(cases)
    for scenario in data['vs_original']:
        pick=lambda k: scenario['cohort']=='full' or members[k]['frozen_in_rank_cutoff']
        old={k for k in ref if pick(k)}
        now={k for k in cases if pick(k)}
        stable=now & old
        assert len(stable)==scenario['n_stable_targets']
        assert len(old)==scenario['n_base_targets'] and len(now)==scenario['n_scenario_targets']
        assert len(now-stable)==scenario['n_entered_from_reference_leaders']+scenario['n_entered_absent_from_reference_roster']
        assert len(old-stable)==scenario['n_exited_missing']+scenario['n_exited_leading']
        assert counted([cases[k] for k in stable])==scenario['classes_scenario_stable']
        assert counted([ref[k] for k in stable])==scenario['classes_base_stable']
        assert sum(a['n'] for a in scenario['class_transitions'])==len(stable)
        for g in ('scenario','reference'):
            assert all(sum(x['counts'].values())==len(stable) for x in scenario['matched_fixed_cuts'][g])
    slim=[]
    for item in data['vs_original']:
        slim.append({k:v for k,v in item.items() if k!='matched_fixed_cuts'})
    extra=data['vs_linked_six']
    summary=dict(path=sfile.parent.name+'/'+sfile.name,scenario=tag,axis=data['cap_axis'],m=data['m'],field_n=data['field_n'],
                 comparison=slim,vs_linked_six=None if extra is None else [{k:v for k,v in rr.items() if k!='matched_fixed_cuts'} for rr in extra])
    return summary,cases


def loo_ranges(loo,primary):
    out={}
    common=primary.keys() & set.intersection(*(set(c) for _,c in loo))
    for cohort in ('full','near_top'):
        keys=sorted(k for k in common if cohort=='full' or primary[k]['near_top'])
        c0=counted([primary[k] for k in keys])
        cases=[]
        for name,r in loo:
            counts=counted([r[k] for k in keys])
            cases.append(dict(scenario=name,categories=counts,reversal_n=counts['reversal']))
        out[cohort]=dict(n_common_to_all_deletions=len(keys),original=c0,
                         min_reversal_n=min(r['reversal_n'] for r in cases),max_reversal_n=max(r['reversal_n'] for r in cases),
                         per_deletion=cases)
    return out


def run(root):
    r=root/'sensitivity'
    p=root/'primary'
    suites={}
    ex={}
    for panel in ('helm','hf'):
        roster=read_jsonl(p/f'{panel}-roster.jsonl.gz')
        primary=read_jsonl(p/f'{panel}-cases.jsonl.gz')
        panel_spec=read(p/f'{panel}-summary.json')
        expected=(4,57) if panel=='helm' else (8,6,2)
        suite={}
        loo=[]
        for folder,wanted in zip(('design','loo','linked'),expected):
            src=sorted((r/f'{panel}-{folder}').glob('*.json'))
            assert len(src)==wanted,(panel,folder,len(src),wanted)
            suite[folder]=[]
            for f in src:
                s,c=scenario_records(f,primary,roster)
                suite[folder].append(s)
                if folder=='loo':
                    loo.append((s['scenario'],c))
        assert {int(tag.split('-')[1]) for tag,_ in loo}==set(range(1,panel_spec['m']+1))
        suite['leave_one_out_common_to_all']=loo_ranges(loo,primary)
        suites[panel]=suite
        ex[panel]={name:extrema([v for v in primary.values() if name=='full' or v['near_top']],panel_spec['m'])
                   for name in ('full','near_top')}
    dump(root/'sensitivity/index.json',suites)
    dump(root/'primary/effort-extrema.json',dict(endpoint='margin',margin_aggregate_pp=.1,panels=ex))
    print('validated all 77 scenario case and membership ledgers, common leave-one-out subsets, and paired effort extrema')


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('--results',type=Path,required=True)
    run(ap.parse_args().results)
