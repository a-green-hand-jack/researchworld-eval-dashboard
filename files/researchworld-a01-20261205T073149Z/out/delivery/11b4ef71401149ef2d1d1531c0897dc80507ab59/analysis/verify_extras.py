"""Reload and audit all secondary exports independently of their summary writers."""
import argparse
from fractions import Fraction
from itertools import product
import json
from pathlib import Path

import numpy as np
import pandas as pd

from census import ABS,BUDGET_PP
from inputs import parse_hf, parse_helm


def chk(a,b):
    np.testing.assert_allclose(np.asarray(a,dtype=float),np.asarray(b,dtype=float),rtol=0,atol=2e-10,equal_nan=True)


def verify_uniform(b,root):
    z=pd.read_parquet(root/'targeting'/f'{b.name}_supports.parquet')
    sm=pd.read_csv(root/'targeting'/f'{b.name}_targeting.csv')
    tr=pd.read_parquet(root/'census'/b.name/'targets.parquet').set_index('id')
    p=pd.read_csv(root/'census'/b.name/'paired_grid.csv')
    p=p[(p.comparison=='median')&(p['mode']=='actual')].set_index(['cohort','cap','k','budget_avg_pp'])
    assert set(z.id)==set(tr.index[tr.paired_median])
    assert not z.duplicated(['cap','id','k','budget_avg_pp']).any()
    hh=z[['neither','mean_only','median_only','both']].to_numpy()
    assert (hh.sum(-1)==z.n_support).all() and (hh>=0).all()
    assert (z.near.to_numpy()==tr.loc[z.id,'near']).all()
    x=pd.DataFrame(b.x,index=b.ids)
    # Independently check every no-total-budget HF count, using saturated supports.
    if b.name=='hf':
        no=z[z.budget_avg_pp==np.inf]
        subs=np.array(list(product([False,True],repeat=6)))
        sizes=subs.sum(1)
        for (c,k),g in no.groupby(['cap','k']):
            xx=x.loc[g.id].to_numpy()
            subset=subs[sizes==k]
            cap=(1-xx).clip(max=c); assert (cap>0).all()
            yy=xx[:,None,:]+subset[None,:,:]*cap[:,None,:]
            m=yy.mean(-1)>=tr.loc[g.id,'t_mean'].to_numpy()[:,None]-1e-12
            q=np.median(yy,axis=-1)>=tr.loc[g.id,'t_median'].to_numpy()[:,None]-1e-12
            np.testing.assert_array_equal(g[['neither','mean_only','median_only','both']],np.array([(~m&~q).sum(1),(m&~q).sum(1),(~m&q).sum(1),(m&q).sum(1)]).T)
    secols=['se_mean','se_median','se_median_minus_mean']
    for (cap,k,bp),g1 in z.groupby(['cap','k','budget_avg_pp']):
        records=sm[(sm.cap==cap)&(sm.k==k)&(sm.budget_avg_pp==bp)].set_index('cohort')
        for tag,m in [('all',np.ones(len(g1),bool)),('near',g1.near)]:
            g=g1[m]; rec=records.loc[tag]; c0=p.loc[tag,cap,k,bp]; n=len(g)
            assert n==c0.n==rec.n and g.exact.sum()==rec.n_exact
            assert g.oracle_mean.sum()==c0.both+c0.mean_only
            assert g.oracle_median.sum()==c0.both+c0.other_only
            probs=g[['mean_only','median_only','both']].to_numpy()/g.n_support.to_numpy()[:,None]
            variances=np.array([np.diag(v)-np.outer(v,v) for v in probs]);
            denom=np.where(g.exact,np.inf,g.n_support-1)
            cov=(variances/denom[:,None,None]).sum(0)/n**2
            zz=np.array([[1,0,1],[0,1,1],[-1,1,0]])
            chk(rec[secols],np.sqrt(np.maximum(0.,np.diag(zz@cov@zz.T))))
            m0,m1=(zz@probs.mean(0))[:2]; o0,o1=g[['oracle_mean','oracle_median']].mean()
            chk(rec[['oracle_mean','oracle_median','uniform_mean','uniform_median','oracle_minus_uniform_mean',
                     'oracle_minus_uniform_median','uniform_median_minus_mean','uniform_both']],
                [o0,o1,m0,m1,o0-m0,o1-m1,m1-m0,probs[:,2].mean()])
            hw=np.sqrt(2*np.log(40)*(~g.exact).sum()/2048)/n
            chk(rec[['hoeffding95_halfwidth_median_minus_mean','hoeffding95_halfwidth_marginal']],[hw,hw/2])
    return {'support_rows':len(z),'summary_rows':len(sm)}


def verify_variants(casepath,gridpath):
    cases=pd.read_parquet(casepath)
    grid=pd.read_csv(gridpath,keep_default_na=False)
    cols=['board','design','omitted','d','eps','cap_law','mode','cap','k']
    indexed={k:g.set_index(['cohort','budget_avg_pp']).sort_index() for k,g in grid.groupby(cols)}
    for key,f in cases.groupby(cols):
        assert f.id.is_unique
        summary=indexed.pop(key)
        truth=f[['cost_mean','cost_median']].to_numpy()
        assert (truth>=0).all()
        for name in summary.index.get_level_values(0).unique():
            group=summary.loc[name]
            names=name.split('_')
            m=(f.fixed if 'fixed' in names else f.paired).to_numpy(copy=True)
            if 'near' in names: m&=(f.fixed_near if 'fixed' in names else f.near)
            if 'valid' in names: m&=f.valid
            f0,f1=truth[m].T
            vf=np.isfinite(f0)&np.isfinite(f1)
            b=np.asarray(group.index)*key[3]/100
            l=(f0[:,None]<=b+1e-12)&np.isfinite(f0[:,None])
            r=(f1[:,None]<=b+1e-12)&np.isfinite(f1[:,None])
            np.testing.assert_array_equal(group[['both','mean_only','other_only','neither']],[(u.sum(),(a&~z).sum(),(z&~a).sum(),(~a&~z).sum()) for u,a,z in zip((l&r).T,l.T,r.T)])
            assert (group.n==m.sum()).all() and (group.n_finite_pairs==vf.sum()).all()
            if vf.any():
                qq=np.quantile(100*(f1[vf]-f0[vf]),[.1,.5,.9]); chk(group[['diff_pp_q10','diff_pp_q50','diff_pp_q90']],np.tile(qq,(len(group),1)))
    assert not indexed
    return dict(case_rows=len(cases),summary_rows=len(grid))


def verify_hf_archive(root):
    loc=root/'hf_archive'
    j=pd.read_parquet(loc/'archive_joins.parquet').set_index('id')
    p=pd.read_parquet(loc/'audit_population.parquet').set_index('eval_name')
    a=pd.read_parquet(loc/'archive_candidates.parquet')
    o=json.loads((loc/'audit_overview.json').read_bytes());
    eligible=j.status=='verified'
    assert int(eligible.sum())==o['verified_count'] and len(j)==o['selected']
    assert set(p.index[p.sampled])==set(j.index) and len(p)==o['full_eligible']
    residual=j.loc[:,j.columns.str.endswith('_residual')]
    assert residual[eligible].notna().all(axis=None) and np.max(np.abs(residual[eligible]))<=o['absolute_tolerance']
    for col in [c for c in j if c.endswith('_file')]:
        fam=col.removesuffix('_file')
        latest=a[a[fam+'_cfg']=='eligible'].groupby('id').path.max()
        assert (j[col].where(j[col]!='').dropna()==latest.reindex(j.index).dropna()).all()
    return dict(rows=len(j),candidates=len(a),verified=int(eligible.sum()))


def verify_items(b,root):
    loc=root/'helm_item'
    F=Fraction
    a=pd.read_parquet(loc/'item_joins.parquet'); assert (a.status=='verified').all()
    cases=pd.read_parquet(loc/'item_cases.parquet')
    grid=pd.read_csv(loc/'item_grid.csv').set_index(['cap','k','budget_avg_pp','cohort'])
    vals=[a.pivot(index='id',columns='subject',values=col).loc[b.ids,b.tasks].to_numpy(np.int64) for col in ('items','correct')]
    num=[tuple(F(int(q),int(n)) for q,n in zip(m,nn)) for m,nn in zip(vals[1],vals[0])]
    d=len(b.tasks); n=len(b.ids)
    baseline=[[sum(r)/d,sorted(r)[d//2]] for r in num]
    thresholds=[[max(rr[q] for j,rr in enumerate(baseline) if i!=j)+F('0.000001') for q in (0,1)] for i in range(n)]
    ww=0
    for ix,cap in enumerate(ABS):
        z=np.load(loc/f'item_witnesses_{ix}.npz')
        gains,limits=z['gained_correct'],z['max_gain_items']
        assert (gains>=0).all() and (gains<=limits[:,None,None,:]).all()
        assert ((gains>0).sum(-1)<=np.arange(d+1)).all()
        cs=cases[(cases.cap==cap)&(cases.budget_avg_pp==np.inf)]
        assert len(cs)==n*(d+1)
        upper=cs[['mean_upper','median_upper']].to_numpy().reshape(d+1,n,2).transpose(1,2,0)
        for i,q,k in zip(*np.nonzero(np.isfinite(upper))):
            g=[F(int(v),int(nn)) for v,nn in zip(gains[i,q,k],vals[0][i])]
            assert abs(float(sum(g))-upper[i,q,k])<1e-12
            assert max(g)<=F(str(cap))
            y=[v+a for v,a in zip(num[i],g)]
            r=sum(y)/d if q==0 else sorted(y)[d//2]
            assert r>=thresholds[i][q]
            ww+=1
        assert not (gains[~np.isfinite(upper)]>0).any()
    for (cap,k,bp),f in cases.groupby(['cap','k','budget_avg_pp']):
        assert f.id.is_unique
        for tag,z in [('all',f.paired),('near',f.paired & f.near)]:
            g=grid.loc[cap,k,bp,tag]; a0=f.original_mean[z]; a1=f.original_median[z]; f0=f.discrete_mean[z]; f1=f.discrete_median[z]
            assert tuple(g[['cont_both','cont_mean_only','cont_median_only','cont_neither']])==((a0&a1).sum(),(a0&~a1).sum(),(~a0&a1).sum(),(~a0&~a1).sum())
            assert tuple(g[['cert_both','cert_mean_only','cert_median_only','cert_neither','ambiguous']])==tuple(m.sum() for m in [(f0=='success')&(f1=='success'),(f0=='success')&(f1=='failure'),(f0=='failure')&(f1=='success'),(f0=='failure')&(f1=='failure'),(f0=='ambiguous')|(f1=='ambiguous')])
            assert g.n==z.sum() and g.exact_median_reach==f.median_exact_success[z].sum()
    return dict(verified_item_witnesses=ww,case_rows=len(cases),summary_rows=len(grid))


def main():
    p=argparse.ArgumentParser(__doc__); p.add_argument('--data',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); root=a.out; he=parse_helm(a.data); hf=parse_hf(a.data)
    r=dict(targeting={b.name:verify_uniform(b,root) for b in (he,hf)})
    r['variant']=verify_variants(root/'sensitivity'/'variant_cases.parquet',root/'sensitivity'/'variant_grid.csv')
    r['task_unit']=verify_variants(root/'hf_archive'/'task_unit_cases.parquet',root/'hf_archive'/'task_unit_grid.csv')
    r['archive']=verify_hf_archive(root)
    r['item_resolution']=verify_items(he,root)
    (root/'verification_secondary.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(r,indent=2))


if __name__=='__main__':
    main()
