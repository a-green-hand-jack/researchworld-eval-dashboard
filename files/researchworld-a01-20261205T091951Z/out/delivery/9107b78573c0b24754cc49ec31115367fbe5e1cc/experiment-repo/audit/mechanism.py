"""Pivotal order-statistic checks and matched-shortfall diagnostic (C2)."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from statistics import median
from time import perf_counter

from .census import (CLASSES, MARGIN, RULES, baseline, jsonl_writer, pack_directions, q,
                     read_jsonl, fnum)
from .frontier import capped, compare, inverse, rank
from .sources import dump, helm, hf, verify

ALL_RULES = (*RULES,'lower_median','lower_quartile')


def decode(c):
    return [None if a is None else F(a) for a in c]


def classify_cmp(aa,bb):
    if aa and bb:
        return 'reversal'
    return 'mean_only' if aa else 'median_only' if bb else 'equal_nonempty'


def primary_row(x,k,stored,aggregates,leader):
    fs = {r:decode(stored['fronts'][r]) for r in RULES}
    threshold = {r:leader[r]+MARGIN for r in RULES}
    gaps = {r:leader[r]-aggregates[r][k] for r in ALL_RULES}
    d = len(x)*(gaps['mean']+MARGIN)
    median_onset_k, median_onset_c = next((i,v) for i,v in enumerate(fs['median']) if v is not None)
    reach = reach_at(x,median_onset_k,median_onset_c)
    m_need_matched = aggregates['median'][k]+gaps['mean']+MARGIN
    matched_med = inverse(x,m_need_matched,'median')
    class_match, dirs = compare(fs['mean'],matched_med)
    diag = dict(class_=class_match,front_median=[q(v) for v in matched_med],directions=pack_directions(dirs),
                threshold_median=q(m_need_matched),ceiling_median=m_need_matched>1,
                ceiling_mean=threshold['mean']>1,status='exact')
    diag['class']=diag.pop('class_')
    ordered = {}
    for rule in ('lower_median','lower_quartile'):
        if gaps[rule] > 0:
            ordered[rule] = order_row(x,k,rule,leader[rule]+MARGIN,fs['mean'],d)
    distinction = None
    if 'lower_median' in ordered:
        lower = inverse(x,leader['lower_median']+MARGIN,'lower_median')
        c,dr = compare(fs['median'],lower)
        labels = {'mean_only':'ordinary_only','median_only':'lower_only'}
        distinction = dict(ordinary_vs_lower_class=labels.get(c,c), ordinary_vs_mean_class=stored['class'],
                           lower_vs_mean_class=ordered['lower_median']['class_'],
                           ordinary_only_max_span=q(dr['mean']['max_width']),lower_only_max_span=q(dr['median']['max_width']))
    cap20 = {r:any(F(a['lo'])<=F(1,5) for a in stored['directions'][r]['intervals']) for r in RULES}
    capped_class = (classify_cmp(cap20['mean'],cap20['median']) if any(v[-1] is not None and v[-1]<=F(1,5) for v in fs.values())
                    else 'both_empty')
    return dict(id=k,near_top=stored['near_top'],baseline_mean_rank=stored['baseline_mean_rank'],
                baseline={r:q(aggregates[r][k]) for r in ALL_RULES},gap={r:q(gaps[r]) for r in ALL_RULES},
                d_mean=q(d),first_support_median=median_onset_k,cap_at_first_support_median=q(median_onset_c),
                mean_gain_at_first_support_median=q(reach),observed_class=stored['class'],
                descriptive_class_at_cap_at_most_20pp=capped_class,
                observed_ceiling={r:threshold[r]>1 for r in RULES},status='exact',
                matched_shortfall=diag,order_statistic=ordered,ordinary_lower_comparison=distinction)


def reach_at(x,k,c):
    return sum(sorted((b-a for a,b in zip(x,capped(x,c,'absolute'))),reverse=True)[:k],F(0))


def order_row(x,k,rule,t,mean,d):
    r = rank(len(x),rule)
    deficits = sorted((t-a,j) for j,a in enumerate(x) if a<t)
    n = max(0,len(deficits)-r+1)
    qq = inverse(x,t,rule)
    cat,_ = compare(mean,qq)
    assert n>0 and t>0 and all(w is None for w in qq[:n])
    if t>1:
        return dict(id=k,rule=rule,pivot_r=r,first_support=None,cap=None,threshold=q(t),class_=cat,ceiling=True)
    c = deficits[n-1][0]
    assert qq[n:]==[c]*(len(x)+1-n)
    reach = reach_at(x,n,c)
    mean_only = mean[n-1] is not None or (mean[-1] is not None and mean[-1]<c)
    qonly = reach<d
    assert qonly==(mean[n] is None or mean[n]>c)
    assert cat==classify_cmp(mean_only,qonly)
    total = sum((d for d,_ in deficits[:n]),F(0))
    return dict(id=k,rule=rule,pivot_r=r,first_support=n,cap=q(c),threshold=q(t),class_=cat,ceiling=False,
                mean_gain_at_onset=q(reach),d_mean=q(d),onset_q_only=qonly,mean_only_region=mean_only,
                mean_only_by_narrower_width=mean[n-1] is not None,
                mean_only_by_lower_cap=mean[-1] is not None and mean[-1]<c,
                minimum_total_gain=q(total),minimum_total_gain_witness=[[j,q(g)] for g,j in deficits[:n]])


def counts(rows,key):
    c = Counter(key(r) for r in rows)
    return {k:c[k] for k in CLASSES}


def stats_q(a):
    return dict(min=fnum(min(a,default=None)),median=fnum(median(a) if a else None),max=fnum(max(a,default=None)))


def study(panel, primary, out):
    then = perf_counter()
    name = panel.name
    agg,lg,ids = baseline(panel,ALL_RULES)
    roster = read_jsonl(primary/f'{name}-roster.jsonl.gz')
    native = read_jsonl(primary/f'{name}-cases.jsonl.gz')
    assert roster.keys()==panel.rows.keys()
    core = {k:primary_row(panel.rows[k],k,r,agg,lg) for k,r in native.items()}
    order = {}
    for rule in ('lower_median','lower_quartile'):
        for k,x in panel.rows.items():
            if agg['mean'][k]>=lg['mean'] or agg[rule][k]>=lg[rule]:
                continue
            f = decode(native[k]['fronts']['mean']) if k in native else inverse(x,lg['mean']+MARGIN,'mean')
            d = len(x)*(lg['mean']-agg['mean'][k]+MARGIN)
            row = order_row(x,k,rule,lg[rule]+MARGIN,f,d)
            row['class']=row.pop('class_')
            row['near_top']=roster[k]['baseline_mean_rank']<=roster[k]['rank_cutoff']
            row['baseline_mean_rank']=roster[k]['baseline_mean_rank']
            row['in_core']=k in native
            row['gap_rule'] = q(lg[rule]-agg[rule][k])
            row['gap_mean'] = q(lg['mean']-agg['mean'][k])
            row['status'] = 'exact'
            order[(rule,k)] = row
    for k,v in core.items():
        for rule,obj in v['order_statistic'].items():
            assert obj['class_']==order[(rule,k)]['class']
        del v['order_statistic']  # standalone order file also includes other paired cohorts
    sums=[]
    for cohort in ('full','near_top'):
        rows = [r for r in core.values() if cohort=='full' or r['near_top']]
        transition = Counter((r['observed_class'],r['matched_shortfall']['class']) for r in rows)
        qstats = []
        common_keys = {k for k in native if all((rule,k) in order for rule in ('lower_median','lower_quartile'))}
        for rule in ('lower_median','lower_quartile'):
            for compare_cohort in ('comparison_pair','common_all_cardinal'):
                o = [v for (a,k),v in order.items() if a==rule and (cohort=='full' or v['near_top']) and
                     (compare_cohort=='comparison_pair' or k in common_keys)]
                qstats.append(dict(rule=rule,comparison_cohort=compare_cohort,n=len(o),counts=counts(o,lambda r:r['class']),
                                   q_only_onset=sum(bool(r.get('onset_q_only')) for r in o),
                                   smaller_width_mean=sum(bool(r.get('mean_only_by_narrower_width')) for r in o),
                                   lower_cap_mean=sum(bool(r.get('mean_only_by_lower_cap')) for r in o),
                                   first_support=stats_q([r['first_support'] for r in o if not r['ceiling']]),
                                   depth_pp=stats_q([F(r['cap'])*100 for r in o if not r['ceiling']]),
                                   minimum_total_gain_sum_pp=stats_q([F(r['minimum_total_gain'])*100 for r in o if not r['ceiling']])))
        distinction = [r['ordinary_lower_comparison'] for r in rows if r['ordinary_lower_comparison'] is not None]
        by_pair=Counter((r['ordinary_vs_mean_class'],r['lower_vs_mean_class']) for r in distinction)
        direct=Counter(r['ordinary_vs_lower_class'] for r in distinction)
        sums.append(dict(cohort=cohort,n=len(rows),observed=counts(rows,lambda r:r['observed_class']),
                         ordinary_lower_comparison=dict(n=len(distinction),direct_classes=dict(direct),
                                 against_mean_joint_class=[dict(ordinary=a,lower=b,n=n) for (a,b),n in sorted(by_pair.items())]),
                         median_first_support=stats_q([r['first_support_median'] for r in rows]),
                         median_depth_at_first_support_pp=stats_q([F(r['cap_at_first_support_median'])*100 for r in rows]),
                         mean_feasible_at_median_onset=sum(F(r['mean_gain_at_first_support_median'])>=F(r['d_mean']) for r in rows),
                         median_advantage_at_onset=sum(F(r['mean_gain_at_first_support_median'])<F(r['d_mean']) for r in rows),
                         paired_gap_pp={rule:stats_q([F(r['gap'][rule])*100 for r in rows]) for rule in RULES},
                         minimum_total_mean_gain_sum_pp=stats_q([F(r['d_mean'])*100 for r in rows]),
                         matched=counts(rows,lambda r:r['matched_shortfall']['class']),
                         matched_median_ceiling_n=sum(r['matched_shortfall']['ceiling_median'] for r in rows),
                         transitions=[dict(observed=a,matched=b,n=n) for (a,b),n in sorted(transition.items())],
                         descriptive_cap_at_most_20pp=counts(rows,lambda r:r['descriptive_class_at_cap_at_most_20pp']),
                         order_statistics=qstats))
    dump(out/f'{name}-mechanism.json',dict(panel=name,leaders={r:dict(ids=ids[r],score_exact=q(lg[r])) for r in ALL_RULES},
                                         cap_model='absolute',margin_pp=float(MARGIN*100),subsets=sums))
    with jsonl_writer(out/f'{name}-mechanism-cases.jsonl.gz') as add:
        for v in core.values():
            add(v)
    with jsonl_writer(out/f'{name}-order-cases.jsonl.gz') as add:
        for v in order.values():
            add(v)
    print(f'{name}: {len(core)} matched-shortfall cases and {len(order)} exact order-statistic cases in {perf_counter()-then:.2f}s',flush=True)


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--primary',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a = p.parse_args()
    verify(a.cache)
    for data in (helm(a.cache),hf(a.cache)):
        study(data,a.primary,a.out)
