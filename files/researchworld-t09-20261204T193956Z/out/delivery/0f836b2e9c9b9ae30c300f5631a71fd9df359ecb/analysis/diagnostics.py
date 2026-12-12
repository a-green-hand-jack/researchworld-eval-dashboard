"""Supplemental exact diagnostics on the already frozen graphs and primary trials."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

from graphs import BOARDS, DESIGNS, Network
from summarize import cp


def exact_rate_difference(a,b):
    """Bonferroni exact binomial intervals; a and b contain binary/NaN trial values."""
    a,b=np.asarray(a,dtype=float),np.asarray(b,dtype=float)
    ma,mb=np.isfinite(a),np.isfinite(b)
    na,nb,nj=int(ma.sum()),int(mb.sum()),int((ma&mb).sum())
    ka,kb=int(a[ma].sum()),int(b[mb].sum())
    both=ma&mb
    pos,neg=int(sum(a[both]>b[both])),int(sum(a[both]<b[both]))
    lo=hi=value=np.nan
    if not na or not nb:
        mode='undefined_empty_denominator'
    elif np.array_equal(ma,mb):
        mode='paired_discordance_exact_bonferroni'
        la,ha=cp(pos,nj,.025)
        lb,hb=cp(neg,nj,.025)
        lo,hi,value=la-hb,ha-lb,(pos-neg)/nj
    else:
        mode='own_eligible_exact_bonferroni'
        la,ha=cp(ka,na,.025)
        lb,hb=cp(kb,nb,.025)
        lo,hi,value=la-hb,ha-lb,ka/na-kb/nb
    return dict(attempted=len(a),n_a=na,n_b=nb,n_joint=nj,hits_a=ka,hits_b=kb,
                discordance_positive=pos,discordance_negative=neg,lo=lo,hi=hi,value=value,method=mode)


def rate_checks(primary):
    rows=[]
    for b in BOARDS:
        p=primary/b.name
        g=pd.read_parquet(p/'geometry.parquet',columns=['graph','rep','design','success'])
        A,B=[g[g.design==d].sort_values('rep') for d in ('aligned','shuffled')]
        assert np.array_equal(A.rep,B.rep)
        rows.append(dict(graph=b.name,family=b.family,design='aligned_minus_shuffled',scenario='all',fit='affine',
                         target='availability_a_minus_b',**exact_rate_difference(A.success,B.success)))
        f=pd.read_parquet(p/'fits.parquet',columns=['rep','design','scenario','method','plain_cover','aware_cover'])
        f=f[f.method.isin(['affine','oracle_map'])]
        for (d,sc,fit),v in f.groupby(['design','scenario','method']):
            rows.append(dict(graph=b.name,family=b.family,design=d,scenario=sc,fit=fit,
                target='conditional_coverage_aware_minus_plain',**exact_rate_difference(v.aware_cover,v.plain_cover)))
    return pd.DataFrame(rows)


def outside_two_step_mass(A, op, batch=128):
    """Two-step walk mass reaching a coin outside the unit's one-hop closed coin set."""
    degree=np.asarray(A.sum(1)).ravel()
    P=sparse.diags(1/np.maximum(degree,1))@A
    n=len(degree)
    alloc=sparse.csr_matrix((np.ones(n),(np.arange(n),op.labels)),shape=(n,op.n_coins))
    one=P@alloc
    seen=np.empty(n)
    for i in range(0,n,batch):
        two=P[i:i+batch]@one
        seen[i:i+batch]=np.asarray(two.multiply(op.membership[i:i+batch]).sum(1)).ravel()
    assert np.all((seen>=-1e-12)&(seen<=1+1e-12))
    return np.where(degree>0,np.clip(1-seen,0.,1.),0.)


def wrong_map_expectations(primary,snap):
    rows=[]
    for b in BOARDS:
        if not b.stress:
            continue
        net=Network(b,snap)
        archived=pd.read_json(primary/b.name/'partitions.json')
        for d in ('aligned','shuffled'):
            assert np.array_equal(net.ops[d].labels,archived[d])
        for d in DESIGNS:
            a=outside_two_step_mass(net.A,net.ops[d]); abar=float(a.mean())
            # The slope difference b1-b0 is 2 and q_true gives two-step
            # concordance weight .5. On local all-a, unknown coins are fair
            # and hence outside walk mass is converted to a gap of abar/2.
            bias=-.5*abar
            for method in ('ht','snipe1','snipe3'):
                rows.append(dict(graph=b.name,family=b.family,design=d,scenario='wrong_map',method=method,
                    mean_outside_two_step_mass=abar,bias_exact=bias,expectation_exact=1+bias,truth=1.))
    return pd.DataFrame(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--primary',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--snap',default='cache/facebook_combined.txt.gz')
    p.add_argument('--which',default='all',choices=('all','rates','maps'))
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    if a.which in ('all','rates'):
        rate_checks(a.primary).to_csv(a.out/'rate_exact_fixed_graph.csv',index=False,float_format='%.10g')
    if a.which in ('all','maps'):
        wrong_map_expectations(a.primary,a.snap).to_csv(a.out/'wrong_map_expectation.csv',index=False,float_format='%.10g')


if __name__=='__main__':
    main()
