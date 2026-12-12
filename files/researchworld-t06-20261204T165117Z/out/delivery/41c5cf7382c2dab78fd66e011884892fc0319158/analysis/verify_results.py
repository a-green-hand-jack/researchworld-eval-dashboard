"""Cross-validate delivered ledgers and assemble compact diagnostics for the paper."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta

from .audit import METHODS, P_NUM
from .data import N_DRAWS
from .run_uncertainty import N_TRIALS, N_BOOT


def tbl(path, name):
    return pd.read_parquet(path/(name+'.parquet'))


def require_keys(df,keys):
    assert not df.duplicated(keys).any(),keys


def instatus(a,b):
    return a.isin(b)


def jdump(path,x):
    path.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')


def bounds_match_pairs(audit,part):
    path=audit/part
    p=tbl(path,'pairs'); q=tbl(path,'pair_grid'); w=tbl(path,'winner'); wg=tbl(path,'winner_grid')
    key=['schedule','ridge','draw','design','permission']
    pid=key+['model_x','model_y']
    require_keys(p,pid); require_keys(q,pid+['k']); require_keys(w,key); require_keys(wg,key+['k'])
    for rows in (q,wg):
        ps=rows.nominal_p_units.map(lambda s: list(map(int,str(s).split('|'))))
        assert all(set(v).issubset(P_NUM) for v in ps)
        for k,n,lst in zip(rows.k,rows.n,ps):
            assert k>=0 and all(k==n*b//10000 for b in lst)
        assert np.allclose(rows.achieved_fraction,rows.k/rows.n,rtol=0,atol=1e-15)
    for r in w.itertuples(index=False):
        wins=p[(p.schedule==r.schedule)&(p.ridge==r.ridge)&(p.draw==r.draw)&(p.design==r.design)&(p.permission==r.permission)&p.is_winner_challenger]
        if r.baseline_status!='strict':
            assert wins.empty
            continue
        assert len(wins)==r.n_challengers
        for name in ['strict_l','strict_u','nonstrict_l','nonstrict_u','verified_exact_tie_cost']:
            val,ids=getattr(r,name),getattr(r,name+'_challengers')
            available=wins[name].dropna()
            if len(available)==0:
                assert pd.isna(val) and pd.isna(ids)
            else:
                assert val==available.min() and set(ids.split('|'))==set(wins[wins[name]==val].challenger)
    df=p[p.baseline_status=='strict']
    assert ((df.strict_l.isna() & df.strict_impossible) | df.strict_l.notna()).all()
    assert ((df.strict_u>=df.strict_l) | df.strict_u.isna()).all()
    assert ((df.nonstrict_l<=df.strict_l) | df.strict_l.isna()).all()
    assert ((df.nonstrict_u<=df.strict_u) | df.strict_u.isna()).all()
    oracle=df[df.balanced==True]  # noqa: E712
    ok=oracle.strict_exact | oracle.strict_impossible
    assert ok.all()
    assert ((oracle.strict_u==oracle.oracle_radius) | (oracle.strict_u.isna() & oracle.oracle_radius.isna())).all()
    assert ((oracle.nonstrict_u==oracle.oracle_nonstrict) | (oracle.nonstrict_u.isna() & oracle.oracle_nonstrict.isna())).all()
    runs=tbl(path,'witnesses')
    assert (runs.cost>0).all() and runs.independent_gap.notna().all()
    assert runs[(runs.category=='strict') & (runs.sign!=-1)].empty
    prop=tbl(path,'search')
    require_keys(prop,pid+['method','k'])
    for ms in METHODS:
        obs=runs[(runs.method==ms)&(runs.category=='strict')]
        expected=df[df[ms+'_u'].notna()]
        joined=obs.merge(expected,on=pid,validate='one_to_one')
        assert len(joined)==len(obs)==len(expected) and (joined.cost==joined[ms+'_u']).all()
    return p,q,w,wg


def verify_matched(audit,part):
    p=audit/part
    m=tbl(p,'matched'); g=tbl(p,'matched_grid')
    key=['variant','ridge','draw','model_x','model_y']
    require_keys(m,key); require_keys(g,key+['k'])
    assert len(m)==15*N_DRAWS and len(g)==7*len(m) and set(m.draw)==set(range(N_DRAWS))
    a=m[m.order_status=='shared_strict_order']
    assert (a.human_sign==a.gpt_sign).all()
    n=a[a.direction_status!='impossible_reversal']
    ok=n.radius_diff_lo_unbounded | (n.radius_diff_lo==n.human_l-n.gpt_u)
    assert ok.all()
    ok=n.radius_diff_hi_unbounded | (n.radius_diff_hi==n.human_u-n.gpt_l)
    assert ok.all()
    if part=='balanced':
        assert (a.human_exact & a.gpt_exact).all()
    return m,g


def verify_uncertainty(results,audits):
    count=0; certified=0; uniq=0; unresolved=0
    for name,part in [('arena','native'),('mt_human','native'),('mt_gpt','native'),('common_human','common'),('common_gpt','common')]:
        path=results/'uncertainty'/name
        m=tbl(path,'mc_summary'); t=tbl(path,'mc_trials')
        require_keys(m,['law','k','decision_id','event']); require_keys(t,['law','k','trial','decision_id'])
        ss=m[m.status=='evaluated']
        assert (ss[ss.k==0].trials==1).all() and (ss[ss.k>0].trials==N_TRIALS).all()
        assert (ss.loc[ss.k==0,['ci_lo','ci_hi','ci_upper_only_95']]==0.).all().all()
        # The displayed confidence procedure must not change when the observed count is zero.
        z=ss[ss.k>0]
        lo=np.array([beta.ppf(.025,d,n-d+1) if d else 0. for d,n in zip(z.events,z.trials)])
        possible_counts=z.events+z.ambiguous
        hi=np.array([beta.isf(.025,k+1,n-k) if k<n else 1. for k,n in zip(possible_counts,z.trials)])
        upper=np.array([beta.isf(.05,k+1,n-k) if k<n else 1. for k,n in zip(possible_counts,z.trials)])
        assert np.allclose(z.ci_lo,lo) and np.allclose(z.ci_hi,hi) and np.allclose(z.ci_upper_only_95,upper)
        assert (z.ci_upper_only_95<=z.ci_hi).all()
        count+=len(t[t.k>0])
        for event,field in [('strict_overtake','strict_event'),('loss_of_strict_order','nonstrict_event')]:
            yy=t.groupby(['law','k','decision_id'])[field].agg([('observed','size'),('known',lambda a:(a==1).sum()),('unknown',lambda a:(a==-1).sum())]).reset_index()
            a=ss[ss.event==event].merge(yy,on=['law','k','decision_id'],validate='one_to_one')
            assert len(a)==len(yy)==len(ss[ss.event==event])
            assert (a.observed==a.trials).all() and (a.known==a.events).all() and (a.unknown==a.ambiguous).all()
        # Structural zero applies only under the same or broader permissions, and
        # only for the same joint winner or fixed-identity baseline pair decision.
        for law in m.law.unique():
            # For B, unrestricted certification still applies but a witness might not.
            akey='restricted' if law=='C_recorded_discordant' else part
            _,q,_,w=audits[akey]
            for kind in ('winner','pair'):
                if kind=='winner':
                    gd=w[(w.schedule==name)&(w.draw==0)&(w.ridge==1)]
                    ji=['schedule','k']
                else:
                    gd=q[(q.schedule==name)&(q.draw==0)&(q.ridge==1)]
                    ji=['schedule','k','model_x','model_y']
                h=ss[(ss.decision==kind)&(ss.law==law)].merge(gd,on=ji,validate='many_to_one')
                if name!='mt_human' or kind=='winner':
                    assert len(h)==len(ss[(ss.decision==kind)&(ss.law==law)]) or name=='arena'
                strict=h[(h.event=='strict_overtake')&(h.strict_status=='certified')]
                nonstrict=h[(h.event=='loss_of_strict_order')&(h.uniqueness_status=='strict_preserved')]
                assert (strict.events==0).all() and (nonstrict.events==0).all()
                certified+=len(strict); uniq+=len(nonstrict)
                unresolved+=int(strict.ambiguous.sum()+nonstrict.ambiguous.sum())
    for part,groups in [('bootstrap_arena',1),('bootstrap_mt',3)]:
        path=results/'uncertainty'/part
        w=tbl(path,'bootstrap_gaps'); u=tbl(path,'bootstrap_summary')
        keys=['stream','model_x','model_y']
        require_keys(u,keys); require_keys(w,keys+['replicate'])
        assert len(set(w.stream))==groups
        for _,t in w.groupby(keys):
            assert sorted(t.replicate)==list(range(N_BOOT))
        a=w.groupby(keys).gap.agg(lo=lambda x:np.quantile(x,.025),hi=lambda x:np.quantile(x,.975)).reset_index().merge(u,on=keys,validate='one_to_one')
        assert len(a)==len(u) and np.allclose(a.lo,a.ci_lo) and np.allclose(a.hi,a.ci_hi)
    g=tbl(results/'uncertainty'/'bootstrap_mt','bootstrap_gaps')
    a=g.pivot(index=['model_x','model_y','replicate'],columns='stream',values='gap')
    assert np.allclose(a.common_human-a.common_gpt,a.common_human_minus_gpt)
    return dict(nonzero_budget_decision_trials=count,strict_certified_mc_cells=certified,
                uniqueness_certified_mc_cells=uniq,ambiguous_trials_in_certified_cells=unresolved)


def diagnostics(audits,matched,out):
    oracle_rows=[]; resolution=[]; lead=[]; direction=[]; grid_status=[]
    for part,(p,q,w,wg) in audits.items():
        lead.extend(w.to_dict(orient='records'))
        for (sc,lam),t in p.groupby(['schedule','ridge']):
            if part not in ('native','balanced','ridge') or not (t.balanced==True).any():
                continue
            z=t[(t.baseline_status=='strict') & (t.balanced==True)]
            for m in [*METHODS,'combined']:
                upper=m+'_u' if m!='combined' else 'strict_u'
                feasible=z[z.oracle_radius.notna()]; gap=feasible[upper]-feasible.oracle_radius
                if len(feasible):
                    assert (gap.dropna()>=0).all()
                oracle_rows.append(dict(part=part,schedule=sc,ridge=lam,method=m,all_cases=len(t),strict_balanced_cases=len(z),
                                 attainable=len(feasible),impossible=int(z.oracle_impossible.sum()),
                                 exact_attained=int((gap==0).sum()),verified_upper=int(gap.notna().sum()),
                                 not_found=int(gap.isna().sum()),median_slack=gap.median(),max_slack=gap.max()))
        nkeys=['schedule','ridge','draw','model_x','model_y']
        for (sc,lam),t in q.groupby(['schedule','ridge']):
            rr=t[t.k>0]
            by=rr.groupby(nkeys).strict_status.agg(unresolved=lambda x:(x=='unresolved').any(),baseline_strict=lambda x: x.isin(['certified','witnessed','unresolved']).all())
            resolution.append(dict(part=part,schedule=sc,ridge=lam,cases=len(by),strict_cases=int(by.baseline_strict.sum()),
                                       strict_cases_any_grid_unresolved=int((by.unresolved&by.baseline_strict).sum()),
                                       strict_cases_all_nonzero_grid_resolved=int((~by.unresolved&by.baseline_strict).sum()),
                                       unresolved_cells=int((rr.strict_status=='unresolved').sum())))
            for labels,h in t.groupby('nominal_p_units'):
                for status,cnt in h.strict_status.value_counts().items():
                    grid_status.append(dict(part=part,schedule=sc,ridge=lam,k=int(h.k.iloc[0]),nominal_p_units=labels,
                                            status=status,cases=int(cnt),total=len(h)))
    for variant,(m,_) in matched.items():
        for group, t in [('primary',m[m.draw==0]),('all_draws',m)]:
            for status,n in t.direction_status.value_counts().items():
                direction.append(dict(variant=variant,draw_group=group,status=status,cases=int(n),total=len(t)))
    for name,df in [('oracle_methods',oracle_rows),('resolution_by_case',resolution),('resolution_by_budget',grid_status),
                    ('all_winners',lead),('matched_directions',direction)]:
        pd.DataFrame(df).to_parquet(out/(name+'.parquet'),index=False,compression='zstd')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--results',type=Path,default=Path('analysis/results'))
    args=ap.parse_args(); r=args.results; a=r/'audit'
    parts=['native','common','clean','balanced','ridge','restricted']
    audits={k:bounds_match_pairs(a,k) for k in parts}
    mt={k:verify_matched(a,k) for k in ('common','clean','balanced')}
    sp=mt['common'][1]
    small=sp[(sp.ridge==1)&(sp.draw==0)&(sp.nominal_p_units.isin(['50','100']))]
    focus=small[(small.model_x=='claude-v1')&(small.model_y=='gpt-4')]
    assert len(focus)==2
    mono=audits['native'][3]
    gate_native=int((mono[mono.nominal_p_units.isin(['50','100'])].strict_status=='unresolved').sum())
    gate_focus=int((focus.comparison_status=='unresolved').sum())
    primary=sp[(sp.ridge==1)&(sp.draw==0)&(sp.k>0)&(sp.order_status=='shared_strict_order')]
    assert len(primary)>0
    gate_width=float((primary.comparison_status=='unresolved').mean())
    gates=dict(native_winner_unresolved_at_05_or_1pct=gate_native,focus_unresolved_at_05_or_1pct=gate_focus,
               primary_shared_order_grid_fraction_unresolved=gate_width,
               registered_improvement_trigger=bool(gate_native or gate_focus or gate_width>.1))
    mc=verify_uncertainty(r,audits)
    cal=json.loads((r/'calibration'/'run.json').read_text())
    assert cal['schedules']>=40 and cal['cases']>=200
    assert not any(cal[k] for k in ('false_strict_certificates','false_nonstrict_certificates','false_witnesses','oracle_discrepancies'))
    out=r/'checks'; out.mkdir(exist_ok=True)
    diagnostics(audits,mt,out)
    jdump(out/'validation.json',dict(gates=gates,monte_carlo=mc,calibration=cal))
    with (out/'SHA256SUMS').open('w') as f:
        for p in sorted(r.rglob('*')):
            if p.is_file() and p.name!='SHA256SUMS':
                with p.open('rb') as d:
                    digest=hashlib.file_digest(d,'sha256').hexdigest()
                print(f'{digest}  {p.relative_to(r)}',file=f)
    print(json.dumps(dict(gates=gates,monte_carlo=mc,calibration=cal),indent=2))


if __name__=='__main__':
    main()
