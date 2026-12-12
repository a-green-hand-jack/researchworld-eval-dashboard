"""Post-lock mechanism check: identical interventions versus changes that offset."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from summarize import by_family, ci, index_draws, normalize


def analyse(run, ds, k):
    curves, output = [], []
    fit_id=['seed','fold','rotation']
    fit_case=[*fit_id,'row','family']
    policy=['pooled','family_mean','family_tail']
    for file in sorted((run/ds).glob('*/blocked/*/fit.json')):
        f=file.parent
        p = pd.read_parquet(f/'panels.parquet')
        p=p[(p.protocol=='common')&(p.k==k)&p.policy.isin(policy)&(p.decoder=='cov')]
        r = pd.read_parquet(f/'row_cases.parquet')
        r=normalize(r[(r.protocol=='common')&(r.k==k)&r.policy.isin(policy)&(r.decoder=='cov')])
        curves.append((p,r))
    p,r=(pd.concat([one[i] for one in curves],ignore_index=True) for i in (0,1))
    for ref in ('pooled','family_mean'):
        def match(z,key):
            return z[z.policy==ref].merge(z[z.policy=='family_tail'],on=key,suffixes=('_ref','_tail'),
                                         how='outer',validate='one_to_one',indicator=True)
        pp = match(p,fit_id)
        assert pp._merge.eq('both').all() and pp.target_ref.eq(pp.target_tail).all()
        identical=pp.panel_ref.map(lambda s:tuple(sorted(s.split(','))))==pp.panel_tail.map(lambda s:tuple(sorted(s.split(','))))
        xx=match(r,fit_case)
        assert xx._merge.eq('both').all() and xx.n_targets_ref.eq(xx.n_targets_tail).all()
        xx=xx[xx.n_targets_ref>0].copy()
        xx['changed']=(xx.returned_bits_ref!=xx.returned_bits_tail).astype(float)
        xx['signed']=xx.mae_ref-xx.mae_tail
        xx['absolute']=xx.signed.abs()
        same_max=xx.loc[xx.changed==0,'absolute'].max()
        if np.isfinite(same_max): assert same_max<1e-10
        xx['signed_on_changes']=xx.signed*xx.changed
        xx['abs_on_changes']=xx.absolute*xx.changed
        xx['positive_on_changes'] = xx.signed.clip(lower=0)*xx.changed
        xx['negative_on_changes'] = -xx.signed.clip(upper=0)*xx.changed
        metrics=['changed','signed','signed_on_changes','abs_on_changes','positive_on_changes','negative_on_changes']
        f,_ = by_family(xx,metrics)
        q,all_signed,signed,absolute,pos,neg=f[metrics].mean()
        assert np.isclose(all_signed,signed,atol=1e-12)
        ix=index_draws(len(f))
        dist_q=f.changed.to_numpy()[ix].mean(axis=1)
        def divide(a,b):
            return np.divide(a,b,out=np.full(np.shape(a),np.nan),where=b>0)
        def cond_interval(key):
            dist=divide(f[key].to_numpy()[ix].mean(axis=1),dist_q)
            return ci(dist)
        qlo,qhi=ci(dist_q)
        slo,shi=cond_interval('signed_on_changes'); alo,ahi=cond_interval('abs_on_changes')
        output.append(dict(dataset=ds,protocol='common',regime='blocked',diagnostic='post_lock_panel_overlap',
                           k=k,reference=ref,proposal='family_tail',decoder='cov',
                           fit_rotation_events=len(pp),identical_attempted_sets=identical.sum(),
                           fraction_identical_attempted_sets=identical.mean(),fraction_identical_attempted_order=pp.panel_ref.eq(pp.panel_tail).mean(),
                           scored_row_events=len(xx),distinct_rows=xx.row.nunique(),family_n=len(f),
                           q_changed_returned=q,q_lo=qlo,q_hi=qhi,all_rows_signed_points=all_signed,
                           changed_subset_signed_points=signed/q if q else np.nan,changed_subset_signed_lo=slo,changed_subset_signed_hi=shi,
                           changed_subset_mean_abs_points=absolute/q if q else np.nan,changed_subset_mean_abs_lo=alo,changed_subset_mean_abs_hi=ahi,
                           changed_subset_positive_mass_points=pos/q if q else np.nan,changed_subset_negative_mass_points=neg/q if q else np.nan,
                           max_identical_input_abs_mae_diff=same_max,
                           all_diff_minus_q_times_changed_diff=all_signed-signed))
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    out=pd.DataFrame(analyse(a.runs,'mteb',4)+analyse(a.runs,'oll',2))
    out.to_csv(a.output/'panel_overlap.csv',index=False,float_format='%.10g')
    print(out[['dataset','reference','identical_attempted_sets','fit_rotation_events','q_changed_returned','all_rows_signed_points',
               'changed_subset_signed_points','changed_subset_mean_abs_points']].to_string(index=False))


if __name__=='__main__':
    main()
