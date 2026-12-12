"""Convert measured analysis summaries to presentation's normalized v1 input."""
import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from estimators import PRECISION
from lock import read
from study import dump

DATASET = {'german':'German Credit','acs':'ACSIncome CA'}
MODEL = {'rf':'RF','boost':'Boost','mlp':'MLP'}
SHORT_DATA = {'german':'German','acs':'ACS'}
SCORE = {'probability':'Probability','raw_margin':'Raw margin'}
METHOD = {'antithetic':'Antithetic','kernel_default':'KernelSHAP','kernel_wls':'Kernel WLS','leverage_fixed':'LeverageSHAP'}
POLICY = {'contrast':'Min. contrast','raw_margin':'Raw margin','max_se':'Margin/max SE','always':'Always display',
          'split_half':'Split-half','random':'Random','gh_membership':'Rank verifier','gh_signed':'Rank + sign'}
MODAL = {'signed_displays':'Signed displays','verified_unsigned_risk':'Verified unsigned','verified_unsigned_joint':'Joint unsigned'}


def finite(x):
    return float(x) if np.isfinite(x) else None


def estimate(row, key, default_note=None):
    v = finite(row[key])
    l, h = finite(row.get(key+'_lo',np.nan)),finite(row.get(key+'_hi',np.nan))
    assert (l is None) == (h is None)
    a = dict(estimate=v,lower=l,upper=h)
    kind = row.get(key+'_interval')
    if isinstance(kind,str) and kind:
        a['interval_kind'] = kind
    if l is None:
        a['note'] = a.get('interval_kind',default_note or 'descriptive point estimate')
    return a


def style(labels):
    return [dict(id=k,label=v) for k,v in labels.items()]


def lookup(table, **q):
    a = table
    for k,v in q.items():
        a = a[a[k] == v]
    assert len(a)==1, (q,len(a))
    return a.iloc[0]


def focal(a):
    return a[(a.dataset=='acs') & (a.model=='boost') & (a.scale=='raw_margin')]


def main(summary, raw, proto, dst):
    lock = read(proto)
    sig = hashlib.sha256()
    for p in sorted(summary.glob('*.csv')):
        sig.update(p.read_bytes())
    s = dict(schema_version=1, provenance=f'Test; summaries SHA-256 prefix {sig.hexdigest()[:16]}; protocol v{lock["version"]}')
    file = lambda k: pd.read_csv(summary/f'{k}.csv')
    acc, agree, mode = map(file,['accuracy','agreement','modal'])
    po, pc, curve = map(file,['policy_points','policy_contrasts','policy_curves'])
    co, oa, fits = map(file,['cost','oracle_cost','models'])
    cores = [('german','rf'),('german','boost'),('acs','rf'),('acs','boost'),('acs','mlp')]
    cells, one, two, fs = [],[],[],[]
    for d,m in cores:
        sc = 'probability' if m=='rf' else 'raw_margin'
        cell, label = f'{d}_{m}',f'{SHORT_DATA[d]} {MODEL[m]}'
        cells.append(dict(id=cell,label=label))
        for p in lock['pairs']:
            for k in METHOD:
                w = lookup(acc,dataset=d,model=m,scale=sc,p=p,method=k)
                one.append(dict(cell=cell,pairs=p,estimator=k,booked_masks=int(w.booked_masks),failure=estimate(w,'dedicated_failure')))
        q = dict(dataset=d,model=m,scale=sc,p=8,method='antithetic')
        a = lookup(agree,**q)
        proxy = {k: estimate(lookup(mode,metric=k,**q),'delta') for k in MODAL}
        two.append(dict(cell=cell,label=label,agreement=estimate(a,'agreement'),wrong_agreement=estimate(a,'wrong_agreement'),
                        risk_given_agreement=estimate(a,'wrong_given_agree'),mode_minus_exact=proxy))
        fit = lookup(fits,dataset=d,model=m,scale=sc)
        fs.append(dict(dataset=DATASET[d],model=MODEL[m],score=SCORE[sc],
                       exact_route={'grouped_leaf':'Grouped leaf','exhaustive':'Exhaustive'}[fit.exact_route],
                       auroc=finite(fit.test_auroc),balanced_accuracy=finite(fit.test_balanced_accuracy)))
    s['one_shot'] = dict(cells=cells,estimators=style(METHOD),rows=one,risk_limit=.10,
                         focus=dict(cell='acs_boost',pairs=8,estimator='antithetic'))
    s['agreement'] = dict(rows=two,modal_metrics=style(MODAL))
    fpo, fpc, fc = (focal(a).query('p == 8') for a in (po,pc,curve))
    names = {'always':'Always','split_half':'Split-half','contrast':'Min. contrast (matched)',
             'contrast_65':'Min. contrast (65% cal.)','raw_margin':'Raw margin (matched)','max_se':'Margin/max SE (matched)',
             'random':'Random (matched)','gh_membership':'Rank verifier','gh_signed':'Rank + sign'}
    pts = []
    for k,label in names.items():
        a = lookup(fpo,policy=k)
        pts.append(dict(id=k,policy='contrast' if k=='contrast_65' else k,label=label,filled=k!='contrast_65',
                        attempted=int(a.independent_attempted),accepted=int(a.independent_accepted),wrong=int(a.independent_wrong),
                        coverage=estimate(a,'dedicated_coverage'),risk=estimate(a,'dedicated_risk')))
    cs = []
    for k in ('contrast','raw_margin','max_se'):
        a = fc[fc.policy==k].sort_values('descriptive_target')
        cs.append(dict(policy=k,points=[dict(coverage=estimate(v,'coverage'),risk=estimate(v,'risk',
                                'zero coverage' if v.coverage==0 else None)) for _,v in a.iterrows()]))
    cts = []
    for k, l in [('contrast','Min. contrast'),('raw_margin','Raw margin'),('max_se','Margin/max SE'),('random','Random')]:
        a = lookup(fpc,policy=k)
        cts.append(dict(label=f'{l} − split-half',coverage=estimate(a,'coverage_delta'),risk=estimate(a,'risk_delta')))
    s['fixed_budget'] = dict(policies=style(POLICY),curves=cs,operating_points=pts,paired_contrasts=cts)
    ref = focal(oa).iloc[0]
    costs = []
    for k,l in METHOD.items():
        a = lookup(focal(co),method=k,p=8)
        costs.append(dict(configuration=l,booked_masks=int(a.booked_masks),unique_masks_median=finite(a.unique_masks_p50),
                          predictor_rows_median=finite(a.predictor_rows_p50),latency_ms_p50=finite(a.wall_ms_p50),latency_ms_p95=finite(a.wall_ms_p95)))
    costs.append(dict(configuration='Exhaustive exact',booked_masks=None,unique_masks_median=finite(ref.primary_black_box_masks),
                      predictor_rows_median=finite(ref.primary_rows_p50),latency_ms_p50=finite(ref.primary_ms_p50),latency_ms_p95=finite(ref.primary_ms_p95)))
    costs.append(dict(configuration='Grouped-leaf exact',booked_masks=None,unique_masks_median=None,
                      predictor_rows_median=0.,latency_ms_p50=finite(ref.grouped_ms_p50),latency_ms_p95=finite(ref.grouped_ms_p95)))
    cohorts = [dict(dataset=DATASET[k],fields=len(v['fields']),fit=v['counts']['fit'],calibration=v['counts']['cal'],
                    test=v['counts']['test'],background=v['counts']['background']) for k,v in lock['cohorts'].items()]
    s['audit_tables'] = dict(cohorts=cohorts,fits=fs,focal_cost=costs)
    rr = pd.read_parquet(raw/'test/acs_boost_runs.parquet')
    rr = rr[(rr.p==8)&(rr.repeat==lock['binomial_seed'])&(rr.method=='antithetic')]
    cc = pd.read_parquet(raw/'test/acs_boost_case.parquet')
    x = cc.merge(rr[['case','linf','failure_to_deliver']],on='case',validate='one_to_one')
    assert len(x)==len(cc)==640
    geom = [dict(case=str(v.case),exact_boundary=finite(v.true_margin),sup_error=finite(v.linf),correct=not v.failure_to_deliver,
                 **({'note':'Estimator did not return a finite vector'} if not np.isfinite(v.linf) else {})) for _,v in x.iterrows()]
    s['boundary'] = dict(cases=geom,units='raw score',numerical_tolerance=2*PRECISION,symlog_threshold=.003)
    dump(s,dst)


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--results',type=Path,required=True)
    ap.add_argument('--raw',type=Path,required=True)
    ap.add_argument('--lock',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a = ap.parse_args()
    main(a.results,a.raw,a.lock,a.output)
