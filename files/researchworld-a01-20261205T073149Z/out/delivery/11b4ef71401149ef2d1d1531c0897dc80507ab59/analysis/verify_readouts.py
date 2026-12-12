"""Verify the locked manuscript illustrations and matching diagnostics from released cases."""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from inputs import parse_hf,parse_helm
from targeting import prefixes_odd


def support_fixture():
    # Every 2-subset appears as a prefix of 2!*3! full permutations. The budget
    # excludes five of six crossing-quota-satisfying supports.
    x=np.array([.40,.41,.46,.47,.51]); a=np.full(5,.10); t=np.array([.5,.5])
    pp=np.array(list(itertools.permutations(range(5))))
    h,n=prefixes_odd(x,a,t,np.array([.075,np.inf]),pp)
    observed=h[2,:,2:].sum(1)/n[2]
    np.testing.assert_allclose(observed,[.1,.6],atol=0,rtol=0)
    return dict(subsets=10,successful_at_075=1,successful_without_total_cap=6)


def by_board(b,root):
    d=b.x.shape[1]; ns=(d+3)//4
    t=pd.read_parquet(root/'targets.parquet')
    f=pd.read_parquet(root/'cases.parquet')
    g=f[(f.comparison=='median')&(f.cap==.10)&f.paired].copy()
    p=g[(g['mode']=='actual')&(g.k==ns)].merge(t[['row','rank_mean','base_mean','base_median']],on='row',validate='one_to_one')
    def hit(v,B): return np.isfinite(v)&(v<=B+1e-12)
    s0=hit(p.cost_mean,d/100); s1=hit(p.cost_other,d/100)
    p['category']=s0.astype(int)+2*s1.astype(int)
    category=3 if any(p.category==3) else -1 if any(p.category>0) else 0
    e=p[(p.category>0) if category==-1 else (p.category==category)].sort_values(['base_mean','id'],ascending=[False,True]).iloc[0]
    finite=p[np.isfinite(p.cost_mean)&np.isfinite(p.cost_other)]
    inf_pairs=finite[['cost_mean','cost_other']].to_numpy()*100
    summary={k:np.quantile(v,[.25,.5,.75]).tolist() for k,v in zip(('mean','median','difference'),[*inf_pairs.T,inf_pairs[:,1]-inf_pairs[:,0]])}
    w=np.load(root/'witnesses_3.npz')['median_actual_delta'][e.row,:,ns,:]
    finite_example=np.isfinite([e.cost_mean,e.cost_other])
    costs=np.asarray([e.cost_mean,e.cost_other])[finite_example]
    np.testing.assert_allclose(w[finite_example].sum(-1),costs,atol=1e-12,rtol=0)
    yr=b.x[e.row]+w
    agg=np.array([yr[0].mean(),np.median(yr[1])])
    target=np.array([e.t_mean,e.t_other]); assert (agg[finite_example]>=target[finite_example]-1e-12).all()
    info=dict(id=e.id,rank=int(e.rank_mean),paired=len(p),category=['neither','mean_only','median_only','both'][e.category],
              category_size=int((p.category==e.category).sum()),k=ns,d=d,cap_pp=10,budget_pp=d,
              deficits_pp=(100*(target-np.array([e.base_mean,e.base_median]))).tolist(),
              summed_spend_pp=[100*v if np.isfinite(v) else None for v in [e.cost_mean,e.cost_other]],
              witness_edits=[int(np.sum(y>1e-12)) if f else None for y,f in zip(w,finite_example)])
    matched={}
    for k in (ns,d):
        z=g[g.k==k].copy(); z['code']=hit(z.cost_mean,d/100).astype(int)+2*hit(z.cost_other,d/100).astype(int)
        pz=z.pivot(index='id',columns='mode',values='code'); pm=z.pivot(index='id',columns='mode',values='cost_mean')
        zz=pz[(pz.actual==2)&(pz.mean_gap==2)&(pz.median_gap==2)].index
        anchors=['mean_gap','median_gap']
        wants=pm.loc[zz,anchors].to_numpy()
        finite_both=np.isfinite(wants).all(axis=1)
        order=t.set_index('id').loc[zz,'row'].to_numpy()
        x=b.x[order]
        required=d*(z.pivot(index='id',columns='mode',values='t_mean').loc[zz,anchors].to_numpy()-x.mean(axis=1)[:,None])
        cap=np.sort(np.minimum(.10,1-x),axis=1)[:,-k:].sum(axis=1)[:,None]
        cap_ok=required<=cap+1e-12
        np.testing.assert_array_equal(cap_ok,np.isfinite(wants))
        matched[str(k)]=dict(actual_median_only=int((pz.actual==2).sum()),stays_median_only_all_three=len(zz),
            finite_mean_at_both_anchors=int(finite_both.sum()),finite_mean_at_both_and_exceeds_budget=int((finite_both & (wants>d/100+1e-12).all(axis=1)).sum()),
            mean_point_shortfall=dict(zip(anchors,(required>d/100+1e-12).sum(axis=0).tolist())),
            mean_preclipping_cap_shortfall=dict(zip(anchors,(required>.10*k+1e-12).sum(axis=0).tolist())),
            mean_ceiling_cap_shortfall=dict(zip(anchors,((~cap_ok)&(required<=.10*k+1e-12)).sum(axis=0).tolist())))
    return dict(finite_pairs=len(finite),quartiles_pp=summary,illustration=info,matched_persistence=matched)


def main():
    p=argparse.ArgumentParser(__doc__); p.add_argument('--data',type=Path,required=True); p.add_argument('--census',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); result=dict(crossing_budget_fixture=support_fixture())
    for b in (parse_helm(a.data),parse_hf(a.data)):
        result[b.name]=by_board(b,a.census/b.name)
    a.out.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__': main()
