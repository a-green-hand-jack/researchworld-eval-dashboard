"""Run native/matched audits and write pair, winner, bracket, witness and search ledgers."""
import argparse
from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path
import platform
import time

import numpy as np
import pandas as pd

from .audit import Auditor, METHODS, P_DENOM, decision
from .data import load, SOURCES


class Ledger:
    def __init__(self):
        self.tables = defaultdict(list)

    def add(self, name, row):
        self.tables[name].append(row)

    def write(self,out):
        out.mkdir(parents=True,exist_ok=True)
        for name,rows in self.tables.items():
            df = pd.DataFrame(rows)
            df.to_parquet(out/f'{name}.parquet',index=False,compression='zstd')


def strict_status(r,k):
    return decision(k,r['strict_l'],r['strict_u']) if r['baseline_status']=='strict' else r['baseline_status']


def nonstrict_status(r,k):
    if r['baseline_status']!='strict':
        return r['baseline_status']
    s=decision(k,r['nonstrict_l'],r['nonstrict_u'])
    return {'certified':'strict_preserved','witnessed':'tie_or_overtake_witnessed','unresolved':'unresolved'}[s]


def minimum_pair(pairs, key):
    val_ids = [(r[key],r['challenger']) for r in pairs if r.get(key) is not None]
    if not val_ids:
        return None, None
    value = min(v for v,_ in val_ids)
    return value,'|'.join(sorted(c for v,c in val_ids if v==value))


def record_winner(ledger,aud,pairs,run,leader,lead_status):
    w = dict(run, schedule=aud.sc.name, ridge=aud.b.lam, n=len(aud.sc),
             baseline_winner=aud.sc.models[leader] if lead_status=='strict' else None,
             baseline_status=lead_status, n_challengers=len(pairs),
             baseline_top_model=aud.sc.models[leader], adjacent_model=aud.sc.models[aud.rank[1]],
             baseline_top_gap=float(aud.f.theta[aud.rank[0]]-aud.f.theta[aud.rank[1]]))
    if lead_status=='strict':
        expected = {a for a in aud.sc.models if a != w['baseline_winner']}
        assert {p['challenger'] for p in pairs} == expected and all(p['baseline_status']=='strict' for p in pairs)
        for field in ('strict_l','strict_u','nonstrict_l','nonstrict_u','verified_exact_tie_cost'):
            w[field],w[field+'_challengers'] = minimum_pair(pairs,field)
        w.update(strict_impossible=w['strict_l'] is None,nonstrict_impossible=w['nonstrict_l'] is None,
                 strict_exact=w['strict_l'] is not None and w['strict_l']==w['strict_u'],
                 nonstrict_exact=w['nonstrict_l'] is not None and w['nonstrict_l']==w['nonstrict_u'],
                 strict_upper_status='impossible' if w['strict_l'] is None else ('censored' if w['strict_u'] is None else 'verified'))
    ledger.add('winner',w)
    for k,p in aud.grid.items():
        ledger.add('winner_grid',dict(run,schedule=aud.sc.name,ridge=aud.b.lam,n=len(aud.sc),k=k,achieved_fraction=k/len(aud.sc),
                                      nominal_p_units='|'.join(map(str,p)),strict_status=strict_status(w,k),
                                      uniqueness_status=nonstrict_status(w,k),baseline_status=lead_status,
                                      exact_tie_attainable=w.get('verified_exact_tie_cost') is not None and w['verified_exact_tie_cost']<=k))


def run_schedule(ledger,sc,lam,draw,design,alternative=None,all_pairs=False,extra=False):
    aud=Auditor(sc,lam,alternative)
    run=dict(draw=draw,design=design,permission='unrestricted' if alternative is None else 'gpt_relabel_only')
    leader, lead_status=aud.leading()
    if lead_status!='strict':
        # Export signed score diagnostics without treating arbitrary list ordering as a strict winner.
        winner_pairs=set()
    else:
        winner_pairs={tuple(sorted((leader,v))) for v in aud.rank[1:]}
    adjacencies={tuple(sorted((u,v))) for u,v in zip(aud.rank[:5],aud.rank[1:5])}
    targets = (list(combinations(range(len(sc.models)),2)) if all_pairs else sorted(winner_pairs|adjacencies))
    fit_check=aud.b.fit_independent(aud.s,initial=aud.f.theta)
    if np.max(np.abs(fit_check-aud.f.theta)) > 4*aud.b.fit_error(aud.f):
        raise AssertionError('Independent baseline disagreement')
    for ix,m in enumerate(aud.rank):
        ledger.add('scores',dict(run,schedule=sc.name,ridge=lam,row_order=ix+1,
                                  model=sc.models[m],score=float(aud.f.theta[m]),independent=float(fit_check[m]),
                                  incident_rows=int(aud.b.exposure[m].sum()),
                                  score_residual=float(aud.f.residual[m]),fit_steps=aud.f.steps))
    pair_rows={}
    for x,y in targets:
        row,witnesses,trials=aud.pair(x,y,extra=extra)
        row.update(run,is_winner_challenger=(x,y) in winner_pairs,is_top5_adjacent=(x,y) in adjacencies)
        pair_rows[x,y]=row
        key={k:row[k] for k in ('schedule','ridge','design','draw','permission','model_x','model_y')}
        ledger.add('pairs',row)
        for k,p in aud.grid.items():
            z=dict(key,n=len(sc),k=k,achieved_fraction=k/len(sc),nominal_p_units='|'.join(map(str,p)),
                   strict_status=strict_status(row,k),uniqueness_status=nonstrict_status(row,k),
                   exact_tie_attainable=row.get('verified_exact_tie_cost') is not None and row['verified_exact_tie_cost']<=k,
                   universe_certifies=row['baseline_status']=='strict' and (row.get('universal_l') is None or k<row['universal_l']),
                   arithmetic_certifies=row['baseline_status']=='strict' and (row.get('arithmetic_l') is None or k<row['arithmetic_l']),
                   static_predicted_overtake=row.get('local_static_predicted') is not None and row['local_static_predicted']<=k)
            z.update({m+'_witnessed':row.get(m+'_u') is not None and row[m+'_u']<=k for m in METHODS})
            ledger.add('pair_grid',z)
        for w in witnesses:
            ledger.add('witnesses',dict(key,**w))
        for t in trials:
            ledger.add('search',dict(key,**t))
    record_winner(ledger,aud,[pair_rows[key] for key in winner_pairs],run,leader,lead_status)
    return pair_rows


def matched_record(ledger,h,g,draw,variant):
    assert set(h)==set(g)
    for ids,hr in h.items():
        gr=g[ids]
        assert hr['model_x']==gr['model_x'] and hr['model_y']==gr['model_y'] and hr['n']==gr['n'] and hr['ridge']==gr['ridge']
        n=hr['n']
        r = dict(variant=variant,draw=draw,gpt_draw=gr['draw'],n=n,ridge=hr['ridge'],model_x=hr['model_x'],model_y=hr['model_y'],
                 human_gap=hr['baseline_gap'],gpt_gap=gr['baseline_gap'],human_sign=hr['baseline_sign'],gpt_sign=gr['baseline_sign'],
                 human_status=hr['baseline_status'],gpt_status=gr['baseline_status'],
                 human_l=hr.get('strict_l'),human_u=hr.get('strict_u'),gpt_l=gr.get('strict_l'),gpt_u=gr.get('strict_u'),
                 human_upper_status=hr.get('strict_upper_status'),gpt_upper_status=gr.get('strict_upper_status'),
                 human_exact=hr.get('strict_exact',False),gpt_exact=gr.get('strict_exact',False),
                 human_nonstrict_l=hr.get('nonstrict_l'),human_nonstrict_u=hr.get('nonstrict_u'),
                 gpt_nonstrict_l=gr.get('nonstrict_l'),gpt_nonstrict_u=gr.get('nonstrict_u'))
        if hr['baseline_status']=='ambiguous' or gr['baseline_status']=='ambiguous':
            r['order_status']='ambiguous_baseline'
        elif hr['baseline_status']=='tie' or gr['baseline_status']=='tie':
            r['order_status']='baseline_tie'
        elif hr['baseline_sign']!=gr['baseline_sign']:
            r['order_status']='opposite_strict_order'
        else:
            r['order_status']='shared_strict_order'
        if r['order_status']!='shared_strict_order':
            r['direction_status']='not_same_estimand'
        elif hr['strict_impossible'] or gr['strict_impossible']:
            r['direction_status']='impossible_reversal'
        else:
            # A missing upper endpoint is positive infinity for the original radius.
            lb = hr['strict_l']-gr['strict_u'] if gr['strict_u'] is not None else None
            ub = hr['strict_u']-gr['strict_l'] if hr['strict_u'] is not None else None
            d='human_larger' if lb is not None and lb>0 else ('gpt_larger' if ub is not None and ub<0 else ('exact_equal' if lb==0 and ub==0 else 'overlap'))
            r.update(radius_diff_lo=lb,radius_diff_hi=ub,radius_diff_lo_unbounded=lb is None,
                     radius_diff_hi_unbounded=ub is None,direction_status=d,
                     radius_frac_diff_lo=lb/n if lb is not None else None,radius_frac_diff_hi=ub/n if ub is not None else None)
        ledger.add('matched',r)
        from .audit import grid
        for k,p in grid(n).items():
            hs,gs=strict_status(hr,k),strict_status(gr,k)
            if r['order_status']!='shared_strict_order':
                status=r['order_status']
            elif 'unresolved' in (hs,gs):
                status='unresolved'
            elif hs==gs:
                status='joint_protection' if hs=='certified' else 'joint_vulnerability'
            else:
                status='human_more_vulnerable' if hs=='witnessed' else 'gpt_more_vulnerable'
            ledger.add('matched_grid',dict(variant=variant,draw=draw,ridge=hr['ridge'],n=n,k=k,achieved_fraction=k/n,
                                           nominal_p_units='|'.join(map(str,p)), model_x=hr['model_x'],model_y=hr['model_y'],
                                           order_status=r['order_status'],human_status=hs,gpt_status=gs,comparison_status=status))


def dataset_rows(lg, schedules, matched, ingest):
    for md in ingest:
        lg.add('ingest',md)
    for sc in schedules.values():
        lg.add('schedule',sc.summary())
    for variant in matched.subset_indices:
        h,g=matched.streams(variant,0)
        for sc in (h,g):
            lg.add('schedule',sc.summary())
    for c,(group,gid) in enumerate(zip(matched.groups,matched.gpt.row_id)):
        g=matched.gpt
        lg.add('matched_cells',dict(cell=c, gpt_row=int(gid),question=int(g.question[c]),turn=int(g.turn[c]),
                model_x=g.models[g.i[c]],model_y=g.models[g.j[c]],n_human=len(group),
                clean_member=not g.inconsistent[c],balanced_member=c in set(matched.subset_indices['balanced'])))
    for draw,hrows in enumerate(matched.human_draws):
        for cell,hidx in enumerate(hrows):
            lg.add('human_draws',dict(draw=draw,cell=cell,human_row=int(matched.human.row_id[hidx])))
    h,g=matched.streams('common',0)
    for old in range(3):
        for new in range(3):
            lg.add('discordance',dict(draw=0,schedule='common',human_label=old,gpt_label=new,
                    count=int(np.sum((h.y==old)&(g.y==new))),n=len(h)))
    for sc in list(schedules.values())+[matched.streams(v,0)[1] for v in matched.subset_indices]:
        a=Auditor(sc)
        for x,y in combinations(range(len(sc.models)),2):
            lg.add('exposure',dict(schedule=sc.name,model_x=sc.models[x],model_y=sc.models[y],n=int(a.b.exposure[x,y])))


def main():
    pa=argparse.ArgumentParser(description=__doc__)
    pa.add_argument('--data',default='data')
    pa.add_argument('--out',required=True,type=Path)
    pa.add_argument('--part',required=True,choices=['native','common','clean','balanced','ridge','restricted'])
    a=pa.parse_args()
    start=time.monotonic()
    nons,mt,ingest=load(a.data)
    lg=Ledger()
    if a.part=='native':
        dataset_rows(lg,nons,mt,ingest)
        for name, sc in nons.items():
            print(f'Auditing {name}',flush=True)
            run_schedule(lg,sc,1.,0,'native',all_pairs=name=='mt_gpt')
    elif a.part=='ridge':
        for lam in [.1,10.]:
            for name,sc in nons.items():
                run_schedule(lg,sc,lam,0,'native',all_pairs=name=='mt_gpt')
            h,g=mt.streams()
            hr=run_schedule(lg,h,lam,0,'common_ridge',all_pairs=True)
            gr=run_schedule(lg,g,lam,0,'common_ridge',all_pairs=True)
            matched_record(lg,hr,gr,0,'common')
    elif a.part=='restricted':
        h,g=mt.streams()
        run_schedule(lg,h,1.,0,'common',alternative=g.y,all_pairs=True,extra=True)
        a0,a1=Auditor(h),Auditor(g)
        plan=a0.b.outcome(g.y)
        f=a0.b.fit(plan,initial=a0.f.theta)
        assert np.max(np.abs(f.theta-a1.f.theta))<=a0.b.fit_error(f)+a1.b.fit_error(a1.f)
        for i,m in enumerate(h.models):
            lg.add('replacement_endpoint',dict(model=m,baseline_human=float(a0.f.theta[i]),after_all_discordances=float(f.theta[i]),
                  baseline_gpt=float(a1.f.theta[i]),changed_rows=int(np.sum(h.y!=g.y)),n=len(h)))
        for u,v in combinations(range(len(h.models)),2):
            s0=a0.b.sign(a0.s,a0.f,u,v); s1=a0.b.sign(plan,f,u,v)
            lg.add('replacement_decisions',dict(model_x=h.models[u],model_y=h.models[v],baseline_sign=s0,changed_sign=s1,
                                                 strict_reversal=s0 in (-1,1) and s1==-s0))
    else:
        _,g=mt.streams(a.part)
        gr=run_schedule(lg,g,1.,0,a.part,all_pairs=True)
        for j in range(len(mt.human_draws)):
            h,_=mt.streams(a.part,j)
            hr=run_schedule(lg,h,1.,j,a.part,all_pairs=True)
            matched_record(lg,hr,gr,j,a.part)
            if j%10==9:
                print(f'{a.part}: {j+1} human label draws audited',flush=True)
    lg.write(a.out)
    dt=time.monotonic()-start
    provenance=dict(part=a.part,elapsed_seconds=dt,python=platform.python_version(),numpy=np.__version__,
                    grid_fraction_denominator=P_DENOM,source_manifest=SOURCES,matched=mt.summary,
                    n_tables=len(lg.tables),table_rows={k:len(v) for k,v in lg.tables.items()})
    (a.out/'run.json').write_text(json.dumps(provenance,indent=2)+'\n')
    print(f'{a.part} completed in {dt:.1f} s; {provenance["table_rows"]}',flush=True)


if __name__=='__main__':
    main()
