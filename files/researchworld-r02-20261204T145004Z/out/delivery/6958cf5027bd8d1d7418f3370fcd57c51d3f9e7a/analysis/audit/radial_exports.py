"""Compact exports and interval/count-law readout for radial experiments."""
import argparse
import json
from pathlib import Path
import numpy as np
import pyarrow.parquet as pq
import pyarrow as pa
from scipy.stats import beta, binom, norm, t
from .common import jsonl, rank, write_json
from .radial import SIMPLEX_AREA, DESIGNS


def wilson(a):
    p=float(np.mean(a)); n=len(a); z=norm.ppf(.975)
    half=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    m=(p+z*z/(2*n))/(1+z*z/n)
    return [max(0.,m-half),min(1.,m+half)]


def student_est(a):
    m=float(np.mean(a)); half=t.ppf(.975,len(a)-1)*np.std(a,ddof=1)/np.sqrt(len(a))
    return dict(estimate=m,interval=[m-half,m+half],halfwidth=half)


def read(path):
    return [json.loads(line) for line in path.open()]


def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); out=a.out
    finite=read(out/'finite.jsonl'); rows=read(out/'rank.jsonl');
    for r in rows:
        if r['rank_fallback'] or r['saturated']:
            r['volume']=1.
        else:
            u=1-np.sqrt(1-r['threshold']) if r['delta']==0 else r['threshold']
            r['volume']=float(np.pi*.20**2/SIMPLEX_AREA*u)
        assert 0<=r['volume']<=1
    pq.write_table(pa.Table.from_pylist(rows),out/'rank_cases.parquet',compression='zstd')
    pq.write_table(pa.Table.from_pylist(finite),out/'finite_cases.parquet',compression='zstd')
    cdf=[]; ranks=[]
    for n in (200,1000):
        sub=[r for r in rows if r['n']==n and r['delta']==0.]
        count=np.arange(n+1); pmf=binom.pmf(count,n,.05)
        k=np.array([rank(c,90) for c in count]); good=k<=count
        actual=np.array([r['realized'] for r in sub]); test=np.array([r['test_hits']/r['test_n'] for r in sub]); sz=[r['volume'] for r in sub]
        for u in np.r_[np.linspace(.55,.999,450),1.]:
            model=float(pmf[good]@beta.cdf(u,k[good],count[good]+1-k[good]) + (pmf[~good].sum() if u>=1 else 0.))
            cdf.append(dict(n=n,coverage=u,theory_cdf=model,realized_cdf=float(np.mean(actual<=u)),test_fraction_cdf=float(np.mean(test<=u))))
        for delta in (0.,.20,.40):
            rr=[r for r in rows if r['n']==n and r['delta']==delta]
            ranks.append(dict(n=n,delta=delta,volume=student_est([r['volume'] for r in rr]),
                              realized=student_est([r['realized'] for r in rr]),test_fraction=student_est([r['test_hits']/r['test_n'] for r in rr]),
                              fallback_wilson=wilson([r['rank_fallback'] for r in rr]),saturation_wilson=wilson([r['saturated'] for r in rr])))
    keys=('design','delta','policy','score')
    groups={}
    for r in finite: groups.setdefault(tuple(r[x] for x in keys),[]).append(r)
    means=[]; diffs=[]
    for (des,d,pol,sc),rr in groups.items():
        base=[b for b in groups[des,d,pol,'true_content']]
        v=np.array([r['volume'] for r in rr]); v0=np.array([r['volume'] for r in base])
        means.append(dict(design=des,delta=d,policy=pol,score=sc,volume=student_est(v),reps=len(rr),
                          context_coverage=[student_est(a) for a in np.array([r['context_coverage'] for r in rr]).T],
                          context_test_fraction=[student_est(a) for a in np.array([np.array(r['context_hits'])/r['test_per_context'] for r in rr]).T],
                          context_saturation=[wilson(a) for a in np.array([r['saturation'] for r in rr]).T],
                          context_fallback=[wilson(a) for a in np.array([r['rank_fallback'] for r in rr]).T]))
        diffs.append(dict(design=des,delta=d,policy=pol,first=sc,second='true_content',volume_gap=student_est(v-v0)))
        if des!='nested' and pol=='group' and sc=='shifted_raw':
            alt=groups[des,d,pol,'shifted_normalized']
            for x,y in zip(rr,alt):
                assert x['context_hits']==y['context_hits'] and x['rank_fallback']==y['rank_fallback'] and x['saturation']==y['saturation']
                assert np.max(np.abs(np.array(x['context_volume'])-np.array(y['context_volume'])))<=3e-16
    jsonl(out/'rank_cdf.jsonl',cdf); jsonl(out/'finite_means.jsonl',means); jsonl(out/'finite_paired.jsonl',diffs)
    write_json(out/'rank_uncertainty.json',ranks)


if __name__=='__main__':
    main()
