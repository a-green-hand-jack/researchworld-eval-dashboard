"""Assemble paper-facing indices and matched width conclusions from raw results."""
import argparse
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path

from .cases import real_frames, sha, synthetic_frames
from .evaluate import PRIMARY
from .tables import cond_file, pair, write_json

DELTA=Fraction(1,100)


def bounds(r):
    return tuple(Fraction(r[k+'_rational']) for k in ('lo','hi'))


def minus(a,b,nonnegative=False):
    a0,a1=bounds(a)
    b0,b1=bounds(b)
    lo,hi=a0-b1,a1-b0
    if nonnegative:
        assert hi>=0
        lo=max(Fraction(0),lo)
    return pair(lo,hi)


def decision(lo,hi):
    if lo>DELTA:
        return 'gain_exceeds_margin'
    if hi<DELTA:
        return 'gain_of_margin_excluded_in_stated_scope'
    return 'unresolved_at_margin'


def anchor(out):
    source=cond_file(out,(24,24,16),8).with_suffix('.json')
    a=json.loads(source.read_text()); p=a['policy'];r=a['design_risk'];b=a['risk_class_bounds']
    C1=minus(r['lr']['directional'],r[p['directional']]['directional'])
    C2=minus(b['count_directional'],b['directional'],True)
    C1_best=minus(r['lr']['directional'],b['directional'],True)
    return {'source':str(source.relative_to(out)),'risk_law':'directional','n1':8,
            'C1_savings_vs_joint_randomized_LR':C1,'C1_decision':decision(*bounds(C1)),
            'C1_headroom_total_from_LR':C1_best,
            'C1_remaining_beyond_directional_deployment':minus(r[p['directional']]['directional'],b['directional'],True),
            'C2_value_of_score_split':C2,'C2_decision':decision(*bounds(C2)),
            'risk_brackets':b,'policy':p,'design_risk':r,
            'off_design_candidate_savings_vs_LR':{j:minus(r['lr'][j],r[p['directional']][j]) for j in r['lr']}}


def _ratio(f):
    p0=f.K[0]/f.N0 if f.N0 else 0.
    p1=f.K[1]/f.N1 if f.N1 else 0.
    p=sum(f.K)/f.N
    if p==0 or p==1:
        return None
    return 1-(f.N0*f.N1/f.N**2)*(p1-p0)**2/(p*(1-p))


def result(out,data,source):
    cases=list(synthetic_frames())+real_frames(data,source=source)[0]
    ev={}; u1={}; F=[]; scope=defaultdict(list)
    for f in cases:
        for a in (None,*f.cond):
            name='SRS' if a is None else f'cond-n1-{a}'
            path=out/'evaluation'/f.name/(name+'.json')
            row=json.loads(path.read_text())
            assert row['table_lock_sha256']==sha(out/'lock.json')
            rr=row['exact_fixed_risk'];mc=row['MC']
            ev.setdefault(f.name,{})[name]=str(path.relative_to(out))
            scope[(f.family,f.N,f.n)].append((name,row))
            if a is not None:
                rrhd=row['fixed_frame_certificate']['LR_headroom_bracket']
                p=mc['paired_savings']['lr_rand']['exact_savings']
                F.append({'case':f.name,'n1':a,'source':str(path.relative_to(out)),
                          'headroom_LR':rrhd,'LR_savings_directional':p,
                          'headroom_excludes_1pp':Fraction(rrhd['hi_rational'])<DELTA,
                          'candidate_loss_gt_1pp':Fraction(p['rational'])<-DELTA,
                          'variance_ratio_proportional_approx':_ratio(f)})
            if f.confirmatory and a is None:
                u={}
                for k in ('pooled_opt','ppi_betting'):
                    el=mc['paired_savings'][k]
                    if k=='pooled_opt':
                        z=Fraction(el['exact_savings']['rational']); lo=hi=z
                        basis='exact_fixed_composition_SRS'
                    else:
                        lo,hi=el['bounded_ci'];basis='family4_empirical_Bernstein_SRS'
                    u[k]=el | {'decision':decision(lo,hi),'decision_basis':basis}
                u1[f.name]={'source':str(path.relative_to(out)),'comparisons':u,'MC':mc,'exact':rr}
    uA,uB=u1.values()
    eq={}
    for k in ('pooled_opt','pooled_equal_tail','blw'):
        eq[k]={z:uA['exact'][k][z] for z in ('width','coverage')}
        assert all(uB['exact'][k][z]==eq[k][z] for z in eq[k])
    layouts=[]
    for (family,N,n),records in sorted(scope.items(),key=lambda x:x[0]):
        srs=[r for a,r in records if a=='SRS'];cond=[r for a,r in records if a!='SRS']
        r0=srs[0]
        d=(r0['N0'],r0['N1'],n)
        from .tables import tag
        audit_path=out/'deployment_audit'/f'{tag(d)}.json'
        audit=json.loads(audit_path.read_text())['coverage']
        layouts.append({'family':family,'N':N,'n':n,'N0':d[0],'N1':d[1],
                        'count_fixed_frames':len(srs),'count_conditional_cases':len(cond),
                        'SRS_names':[r['case'] for r in srs],
                        'SRS_fallback_probability':audit[PRIMARY]['fallback'],
                        'SRS_worst_coverage_directional':audit[PRIMARY]['SRS_coverage_min'],
                        'SRS_worst_coverage_directional_argmin':audit[PRIMARY]['argmin_K'],
                        'smallest_Wald_MC_coverage':{k:min((r['MC']['coverage_width_by_method'][k]['coverage'] for r in srs),default=None)
                                                     for k in ('ppi_plus','poststrat_wald')},
                        'audit_source':str(audit_path.relative_to(out))})
    aud_cnt=defaultdict(int); ti=0.; maxima={}; nf=0; part=[]
    lock=json.loads((out/'lock.json').read_text())
    for record in lock['records']:
        a=json.loads((out/(record['path']+'.json')).read_text())
        gate=record['gate'];aud_cnt[gate]+=1
        if 'fit_seconds' in a:
            ti+=a['fit_seconds']
        for m,z in a.get('audit',{}).items():
            if 'mix_cells' in z:
                maxima[m]=max(maxima.get(m,0),z['mix_cells'])
            if z.get('box_failed_totals'):
                part.append({'path':record['path'],'method':m,'failed_totals':z['box_failed_totals']})
        if a.get('compact_enabled'):
            nf+=sum(k+'_compact' not in record['by_rule'] for k in
                    ('directional','neutral','count_directional','count_neutral'))
    info={'units':'fractions of full prevalence scale; δ=0.01',
          'C1_C2':anchor(out),'U1':u1,'equal_total_pooled_exact_check':eq,
          'case_index':ev,'scope_layouts':layouts,'conditional_fixed_K_limits':F,
          'case_status':{'fixed_frame_count':len(ev),'evaluated_regimes':sum(map(len,ev.values())),
             'fit_gate_counts':dict(aud_cnt),'table_payload_bytes':sum(r.get('table_bytes',0) for r in lock['records']),
             'sum_fit_seconds':ti,'audit_maximum_mix_cells_by_method':maxima,'failed_box_totals':part,
             'missing_enabled_compact_policy_tables':nf,'cdf_quantization_cells':lock['cdf_grid']},
          'table_lock_sha256':sha(out/'lock.json')}
    write_json(out/'reports'/'evidence.json',info)
    return info


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--data',type=Path,required=True)
    p.add_argument('--source',default='galaxies'); p.add_argument('--anchor-only',action='store_true')
    a=p.parse_args()
    if a.anchor_only:
        write_json(a.out/'reports'/'anchor.json',anchor(a.out))
    else:
        result(a.out,a.data,a.source)
