"""Exact design sensitivities with original ranks, new rival fields, stable comparisons."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from fractions import Fraction as F
from pathlib import Path
from time import perf_counter

from .census import (CAPS, CLASSES, MARGIN, PAIR, RULES, baseline, booleans, jsonl_writer,
                     paired, q, read_jsonl, widths)
from .frontier import compare, inverse
from .linked_hf import panel as linked_leaves
from .sources import dump, helm, hf, verify


@dataclass
class Setup:
    name: str
    panel: object
    note: str
    margin: F = MARGIN
    mode: str = 'absolute'
    weights: tuple = None
    axis: str = 'original_absolute_score_pp'


def restrict(panel, ids):
    return replace(panel,rows={k:v for k,v in panel.rows.items() if k in ids},
                   metadata={k:v for k,v in panel.metadata.items() if k in ids},
                   native={k:v for k,v in panel.native.items() if k in ids})


def canonical(panel):
    bucket=defaultdict(list)
    for k,r in panel.metadata.items():
        bucket[r['model']].append(k)
    p={'bfloat16':0,'float16':1,'4bit':2}
    chosen={min(v,key=lambda k:(p.get(panel.metadata[k]['precision'],3),k)) for v in bucket.values()}
    return restrict(panel,chosen)


def setups(panel, partition, cache, start, step):
    if partition.endswith('loo'):
        for j in range(start,len(panel.tasks),step):
            t=panel.tasks[j]
            yield Setup(f'loo-{j+1:02d}-{t}',replace(panel,tasks=panel.tasks[:j]+panel.tasks[j+1:],
                      rows={k:x[:j]+x[j+1:] for k,x in panel.rows.items()}),f'Delete {t}; keep eligible field, rederive all leaders')
        return
    if partition=='hf-linked':
        lp=linked_leaves(cache)
        yield Setup('linked-six',restrict(panel,lp.rows.keys()),'Original six adjusted tasks, exactly the linked complete field')
        yield Setup('linked-bbh',lp,'Change to 24 raw BBH leaf acc_norm metrics on exactly the linked complete field',axis='raw_BBH_leaf_score_pp')
        return
    yield Setup('margin-0p01pp',panel,'0.01 aggregate pp buffer',margin=F(1,10000))
    yield Setup('margin-1pp',panel,'1 aggregate pp buffer',margin=F(1,100))
    yield Setup('proportional-headroom',panel,'Cap c times remaining task headroom',mode='headroom',axis='percentage_of_remaining_headroom')
    if partition=='helm-design':
        ec=panel.auxiliary['exact_counts']
        assert all(set(ec[k])==set(panel.tasks) for k in panel.rows)
        w_columns = [{ec[k][t][1] for k in panel.rows} for t in panel.tasks]
        assert all(len(w)==1 for w in w_columns)
        w=tuple(F(next(iter(v))) for v in w_columns)
        yield Setup('mean-subject-eval-count-weighted',panel,'Weight mean by each subject released # eval, constant across eligible models; median unchanged.',weights=w)
    else:
        yield Setup('raw-score-scale',hf(cache,raw=True),'Six published raw score fractions, no below-chance flooring/adjustment here',axis='raw_task_score_pp')
        yield Setup('mean-double-BBH-weight',panel,'Mean assigns weight 2 to BBH and 1 to each other task; median unchanged',weights=tuple(F(2 if j=='BBH' else 1) for j in panel.tasks))
        yield Setup('include-flagged',hf(cache,flags=True),'Include flagged where all six scores valid')
        yield Setup('one-per-model-name',canonical(panel),'One per fullname, prefer bfloat16 then float16 then 4bit then other; ties lexical eval_name; no score used')
        yield Setup('hub-available-only',restrict(panel,{k for k,v in panel.metadata.items() if v['available']}),
                    'Require available-on-Hub metadata; availability is not required in primary')


def mwidths(m0,m1):
    return sorted({min(k,m1) for k in widths(m0)})


def frontier_grid(rows, ks):
    counts = {(c,k):Counter() for c in CAPS for k in ks}
    for a,b in rows:
        for (c,k),cnt in counts.items():
            cnt[booleans(a[k] is not None and a[k]<=c,b[k] is not None and b[k]<=c)] += 1
    return [dict(cap=float(c*100),k=k,counts={v:cnt[v] for v in PAIR}) for (c,k),cnt in counts.items()]


def front(r):
    return tuple(tuple(None if v is None else F(v) for v in r['fronts'][a]) for a in RULES)


def tabulate(records):
    ct=Counter(r['class'] for r in records)
    return {v:ct[v] for v in CLASSES}


def summary_comparison(ref_rows, cur, ids, labels, base_m, new_m, comparative_axis, ids_ref=None):
    sums=[]
    old_targets=ref_rows.keys()
    for cohort in ('full','near_top'):
        chosen=lambda k: cohort=='full' or labels[k]['in_rank_cutoff']
        current={k for k in cur if chosen(k)}
        old={k for k in old_targets if chosen(k)}
        stable=sorted(current & old)
        new_only=current-old
        base_only=old-current
        status=Counter((ref_rows[k]['class'],cur[k]['class']) for k in stable)
        grid_k=mwidths(base_m,new_m)
        if ids_ref is None:
            ids_ref=labels.keys()
        sums.append(dict(cohort=cohort,n_base_targets=len(old),n_scenario_targets=len(current),n_stable_targets=len(stable),
                         n_exited_missing=len(base_only-ids),n_exited_leading=len(base_only & ids),
                         n_entered_absent_from_reference_roster=len(new_only-ids_ref),n_entered_from_reference_leaders=len(new_only & ids_ref),
                         classes_scenario_all=tabulate([cur[k] for k in current]),
                         classes_scenario_stable=tabulate([cur[k] for k in stable]),
                         classes_base_stable=tabulate([ref_rows[k] for k in stable]),
                         class_transitions=[dict(reference=b,scenario=s,n=n) for (b,s),n in sorted(status.items())],
                         matched_fixed_cuts=dict(reference=frontier_grid((front(ref_rows[k]) for k in stable),grid_k),
                                                scenario=frontier_grid((front(cur[k]) for k in stable),grid_k),
                                                same_cap_units=comparative_axis, k_policy='same absolute k=min(primary reporting k, scenario m)')))
    return sums


def scenario(setup,roster,primary,base_m,out,ref=None):
    then=perf_counter()
    p=setup.panel
    name=setup.name
    m=len(p.tasks)
    agg,gd,ids=baseline(p,weights=setup.weights)
    target=paired(agg,gd)
    t={r:gd[r]+setup.margin for r in RULES}
    labels={k:{'rank':v['baseline_mean_rank'],'in_rank_cutoff':v['baseline_mean_rank']<=v['rank_cutoff']} for k,v in roster.items()}
    assert set(primary)<=labels.keys()
    labels.update({k:dict(rank=None,in_rank_cutoff=False) for k in p.rows if k not in labels})
    current={}
    for k in sorted(target):
        x=p.rows[k]
        f={r:inverse(x,t[r],r,setup.mode,setup.weights if r=='mean' else None) for r in RULES}
        assert all(len(z)==m+1 and (z[-1] is None)==(t[r]>1) for r,z in f.items())
        cat,dr=compare(*[f[r] for r in RULES])
        current[k]=dict(id=k,scenario=name,baseline_mean_rank=labels[k]['rank'],near_top=labels[k]['in_rank_cutoff'],
                        **{'class':cat},fronts={r:[q(a) for a in f[r]] for r in RULES},status='exact',
                        max_one_way_width={r:q(dr[r]['max_width']) for r in RULES},
                        gaps={r:q(gd[r]-agg[r][k]) for r in RULES},in_primary=k in primary)
    summaries=summary_comparison(primary,current,p.rows.keys(),labels,base_m,m,setup.axis=='original_absolute_score_pp',roster.keys())
    extra=None
    if ref is not None:
        rr,rids,rm=ref
        extra=summary_comparison(rr,current,p.rows.keys(),labels,rm,m,False,rids)
    field_status=[]
    for k in sorted(set(roster)|p.rows.keys()):
        if k in target:
            status='target'
        elif k in p.rows:
            status='first_or_tied_in_a_rule'
        else:
            status='absent'
        field_status.append(dict(id=k,status=status,eligible=k in p.rows,baseline_mean_rank=labels[k]['rank'],
                                 frozen_in_rank_cutoff=labels[k]['in_rank_cutoff'],
                                 primary_eligible=k in roster,primary_target=k in primary))
    grid=frontier_grid((front(r) for r in current.values()),widths(m))
    hdr = dict(panel=p.name,scenario=name,description=setup.note,cap_axis=setup.axis,cap_mode=setup.mode,
               margin_pp=float(setup.margin*100),m=m,tasks=p.tasks,weights=[q(w) for w in setup.weights] if setup.weights else None,
               field_n=len(p.rows),paired_n=len(target),full_cohort_own_grid=grid,
               scenario_leaders={r:dict(score_exact=q(gd[r]),ids=ids[r],threshold_above_ceiling=t[r]>1) for r in RULES},
               vs_original=summaries,vs_linked_six=extra)
    dump(out/f'{name}.json',hdr)
    with jsonl_writer(out/f'{name}-cases.jsonl.gz') as add:
        for r in current.values():
            add(r)
    with jsonl_writer(out/f'{name}-membership.jsonl.gz') as add:
        for r in field_status:
            add(r)
    print(f'{p.name}/{name}: {len(target)}/{len(p.rows)} common nonleaders in {perf_counter()-then:.2f}s',flush=True)
    return current,p.rows.keys(),m


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('--cache',type=Path,required=True)
    ap.add_argument('--primary',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--partition',choices=('helm-design','helm-loo','hf-design','hf-loo','hf-linked'),required=True)
    ap.add_argument('--start',type=int,default=0)
    ap.add_argument('--step',type=int,default=1)
    a=ap.parse_args()
    assert 0<=a.start<a.step
    verify(a.cache)
    p=helm(a.cache) if a.partition.startswith('helm') else hf(a.cache)
    rr=read_jsonl(a.primary/f'{p.name}-roster.jsonl.gz')
    pp=read_jsonl(a.primary/f'{p.name}-cases.jsonl.gz')
    ref=None
    for s in setups(p,a.partition,a.cache,a.start,a.step):
        r=scenario(s,rr,pp,len(p.tasks),a.out/a.partition,ref)
        if s.name=='linked-six':
            ref=r
