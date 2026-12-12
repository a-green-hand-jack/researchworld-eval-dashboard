"""Labeled synthetic controls: stationary vs direction reversal and two perturbations of availability."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from design import pooled_panel, rng
from models import Covariance, query_view


def sim(rep):
    # The first two probes measure different axes, with a third noisy proxy. Raw coordinates are Gaussian.
    # Mechanism checks must be unclipped; no benchmark data or value of an outer empirical score is used.
    g = rng(73349,rep)
    def sample(n):
        z = .5 + .07 * (g.normal(size=(n,2)) @ np.array([[1.,.15],[0.,.98]]))
        a,b = (z-.5).T
        y = np.column_stack([a, .9*b, .45*a+.30*b, .9*a+.2*b, .65*a+.1*b, .75*b, .3*a-.5*b])
        return y + g.normal(scale=.022,size=y.shape) + .5
    tr,te = sample(600),sample(2200)
    cov = Covariance.fit(tr)
    target = np.arange(3,7)
    p = pooled_panel(cov,np.arange(3),target,2)
    s,j = p[:-1],p[-1]
    post = cov.posterior(s)
    h = post[target,j]/post[j,j]
    predicted = np.mean(post[target,j]**2/post[j,j])
    rows=[]
    for regime in ('stationary','last_probe_direction_reversal'):
        x = te.copy()
        if regime!='stationary':
            x[:,j] = 1. - x[:,j]
        before = cov.predict(query_view(x,s),s)
        after = cov.predict(query_view(x,p),p)
        r = x[:,target]-before[:,target]
        u = (x[:,j]-before[:,j])[:,None]*h
        aa = (2*r*u).mean(); cost = (u*u).mean()
        gain = (r*r).mean() - ((x[:,target]-after[:,target])**2).mean()
        assert abs(gain-aa+cost)<1e-12
        base_abs=np.abs(x[:,target]-cov.mean[target]).mean()
        qe = query_view(x,p)
        iid_mask = np.ones(x.shape,dtype=bool)
        iid_mask[:,p] = g.random((len(x),len(p)))>=.5
        structured = np.ones(x.shape,dtype=bool)
        # Both exactly one expected observation out of two, but one policy can systematically lose an axis.
        structured[:,p[0]]=False
        for masks,allowed in [('all',np.ones(x.shape,dtype=bool)),('independent',iid_mask),('key_first_probe_missing',structured)]:
            xx = np.where(allowed,qe,np.nan)
            pp = cov.predict(xx,p)
            mae=np.abs(x[:,target]-pp[:,target]).mean()
            rows.append(dict(rep=rep,distribution=regime,avail=masks,n_train=len(tr),n_test=len(x),
                             attempted_probes=2,returned=np.isfinite(xx).sum(axis=1).mean(),
                             first_probe=p[0],last_probe=j,mae_points=100*mae,empty_minus_panel=100*(base_abs-mae),
                             forecast_gain=predicted*1e4 if masks=='all' else np.nan,
                             realized_gain=gain*1e4 if masks=='all' else np.nan,
                             signed_alignment=aa*1e4 if masks=='all' else np.nan,
                             squared_cost=cost*1e4 if masks=='all' else np.nan,
                             identity_discrepancy=(gain-aa+cost)*1e4 if masks=='all' else np.nan))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    df=pd.DataFrame([x for i in range(100) for x in sim(i)])
    dfs=df.melt(id_vars=['rep','distribution','avail'],value_vars=['mae_points','forecast_gain','realized_gain',
        'signed_alignment','squared_cost','identity_discrepancy','returned','empty_minus_panel'],var_name='metric').dropna()
    est=dfs.groupby(['distribution','avail','metric']).value.agg(['size','mean','std',lambda z:z.quantile(.025),lambda z:z.quantile(.975)])
    est.columns=['reps','estimate','replication_sd','replication_p025','replication_p975']
    est.reset_index().to_csv(a.output/'synthetic.csv',index=False,float_format='%.10g')
    df.to_csv(a.output/'synthetic_repetitions.csv',index=False,float_format='%.10g')


if __name__=='__main__':
    main()
