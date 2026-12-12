"""Independent numerical cross-checks of reported paired components and regenerated identity."""
import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.stats import betabinom, poisson_binom, sem, t

from . import audit, design as dsg, run


def rows(p):
    with p.open(newline='') as f:
        return list(csv.DictReader(f))


def independent(results):
    claims={'C-COVER','C-BLIND','C-CHOICE'}
    prof={}
    for row in rows(results/'estimates.csv'):
        if row['family'] in claims:
            key=tuple(row[z] for z in ('cell','endpoint','method','reference'))
            assert key not in prof
            prof[key]=row
    all_cells=set(k[0] for k in prof)
    tab=pq.read_table(results/'block_metrics.parquet',columns=['cell','block','method','endpoint','point'],
                       filters=[('cell','in',sorted(all_cells)),('endpoint','in',['C_I','C_B','V_I','V_B'])])
    raw={}
    for cell, block, method, ep, point in zip(*(tab[c].to_pylist() for c in tab.column_names)):
        d=raw.setdefault((cell,method,ep),{})
        if block in d:
            raise ValueError(f'duplicate endpoint row: {cell}/{method}/{ep}/{block}')
        d[block]=point
    checks=[]
    for (c,e,a,b),r in prof.items():
        ar=raw[c,a,e]; br=raw[c,b,e] if b else None
        if br is not None and set(ar)!=set(br):
            raise ValueError('mismatched frozen block keys')
        data=np.array([ar[k]-br[k] if b else ar[k] for k in sorted(ar)])
        if len(data)!=int(r['n_expected']) or len(data)!=int(r['n_used']):
            raise ValueError('endpoint roster mismatch')
        point=math.fsum(data)/len(data)
        errors=[abs(point-float(r['point']))]
        if r['interval'] in ('block-t','paired-block-t'):
            lo,hi=t.interval(confidence=float(r['level']),df=len(data)-1,loc=point,scale=sem(data))
            errors+=[abs(lo-float(r['lower'])),abs(hi-float(r['upper']))]
        if max(errors)>1e-12:
            raise ValueError(f'independent estimate discrepancy {c,e,a,b,errors}')
        checks.append(dict(cell=c,endpoint=e,method=a,reference=b,components=len(errors),
                           maximum_abs_diff=max(errors),n=len(data)))
    return checks


def verify_decomposition(results):
    levels={(r['cell'],r['method'],r['endpoint']): float(r['point']) for r in rows(results/'estimates.csv')
            if r['family'] in ('descriptive','C-REAL') and not r['reference'] and r['point']}
    grouped={}
    for r in rows(results/'decomposition.csv'):
        k=tuple(r[i] for i in ('cell','method','endpoint'))
        grouped.setdefault(k,[]).append(r)
    n=0
    for k,g in grouped.items():
        assert sum(int(r['n_blocks']) for r in g)==int(g[0]['n_total'])
        if k in levels and all(r['contribution'] for r in g):
            val=math.fsum(float(r['contribution']) for r in g)
            assert abs(val-levels[k])<1e-13
            n+=1
    return n


def verify_real_pairs(results):
    p=results/'real_images.parquet'
    if not p.exists():
        return 0
    ta=pq.read_table(p).to_pylist()
    keyed={}
    for r in ta:
        d=keyed.setdefault((r['cell'],r['method']),{})
        assert r['image_id'] not in d
        d[r['image_id']]=r
    ok=0
    for r in rows(results/'estimates.csv'):
        if r['family']!='C-REAL' or not r['reference']:
            continue
        a=keyed[r['cell'],r['method']]; b=keyed[r['cell'],r['reference']]
        assert a.keys()==b.keys()
        ep=r['endpoint']; vals=[]
        for k in sorted(a):
            x,y=a[k],b[k]
            s=x['support']; h=x['h']
            assert s==y['support'] and h==y['h']
            if ep.startswith('C_'):
                use={'C_all':True,'C_g1':s==1,'C_g23':2<=s<=3,'C_g4plus':s>=4,'C_h0':h==0,'C_h1':h==1}
                if ep.startswith('C_k'):
                    eligible=s==int(ep[3:])
                else:
                    eligible=use[ep]
                if eligible:
                    vals.append(int(x['covered'])-int(y['covered']))
            elif ep in ('V_I','V_B'):
                vals.append(x[ep]-y[ep])
            else:
                # Per-k/weighted size metrics are available from raw probe planes.
                continue
        if not vals and ep.startswith('V_'):
            continue
        assert len(vals)==int(r['n_used'])
        if vals:
            mean=math.fsum(vals)/len(vals); assert abs(mean-float(r['point']))<1e-13
            if r['interval']=='paired-image-t-approx':
                low,high=t.interval(confidence=float(r['level']),df=len(vals)-1,loc=mean,scale=sem(vals))
                assert max(abs(low-float(r['lower'])),abs(high-float(r['upper'])))<1e-12
        ok+=1
    return ok


def verify_sensitivity_diagnostics(results):
    """Cross-check the actual amendment using separately keyed counts and SciPy."""
    if not (results/'post_result_sensitivity.csv').exists():
        return None
    bound, = rows(results/'post_result_sensitivity.csv')
    cell=bound['cell']
    bt=pq.read_table(results/'block_metrics.parquet',columns=['block','method','point'],
        filters=[('cell','=',cell),('endpoint','=','V_B'),('method','in',['HX-B','HX-P'])]).to_pylist()
    br={}
    for r in bt:
        v=br.setdefault(r['block'],{})
        assert r['method'] not in v
        v[r['method']]=r['point']
    vals=[v['HX-B']-v['HX-P'] for v in br.values()]
    n=int(bound['independent_blocks'])
    assert n==len(vals) and float(bound['block_min'])==min(vals) and float(bound['block_max'])==max(vals)
    assert int(bound['blocks_at_least_99pp'])==sum(v>=.99 for v in vals)
    point=math.fsum(vals)/n
    assert abs(point-float(bound['point'])) < 1e-14
    z,l=(1+point)/2,(1+float(bound['lower']))/2
    kl=z*math.log(z/l)+(1-z)*math.log((1-z)/(1-l))
    assert abs(n*kl+math.log1p(-float(bound['level'])))<1e-11
    audited=[]
    far=dsg.CHOICE_FAR
    metrics=pq.read_table(results/'block_metrics.parquet',columns=['block','endpoint','numerator','denominator'],
        filters=[('cell','=',far),('method','=','HX-S'),('endpoint','in',['C_I','C_B'])]).to_pylist()
    cutoff=pq.read_table(results/'cutoffs.parquet',columns=['block','key','n','rank','overflow'],
        filters=[('cell','=',far),('method','=','HX-S')]).to_pylist()
    ix={(v['block'],v['key']):v for v in cutoff}
    for r in rows(results/'theory_checks.csv'):
        if (r['cell'],r['method'],r['check']) != (far,'HX-S','finite-fraction-below-.85'):
            continue
        total=0; ps=[]
        group={'C_I':'0','C_B':'1'}[r['endpoint']]
        for b in metrics:
            if b['endpoint']!=r['endpoint']:
                continue
            co=ix[b['block'],group]
            if co['overflow']:
                continue
            M=b['denominator']; k=co['rank']; m=co['n']
            total+=int(100*b['numerator'] < 85*M)
            ps.append(betabinom.cdf(math.ceil(.85*M)-1,M,k,m+1-k))
        assert total==int(r['observed_count']) and len(ps)==int(r['n_finite'])
        assert abs(math.fsum(ps)-float(r['predicted_count'])) < 1e-10
        dist=poisson_binom(np.array(ps))
        assert abs(dist.cdf(total)-float(r['tail_below_inclusive'])) < 1e-10
        assert abs(dist.sf(total-1)-float(r['tail_above_inclusive'])) < 1e-10
        # Bracket the quantiles with the independent CDF. SciPy's generic
        # ppf vectorizer cannot take 1280 separate Bernoulli probabilities.
        for q, field in ((.025,'predictive_count_lower'),(.975,'predictive_count_upper')):
            k=int(r[field]); assert dist.cdf(k-1)<q <= dist.cdf(k)
        audited.append(r['endpoint'])
    return dict(bounded_block_identity='passed',conditional_count_endpoints=audited)


def compare_replay(reference, regenerated):
    def members(p):
        t={row['relative_path']:row['membership_sha256'] for row in rows(p/'inventory.csv')}
        return t
    a,b = members(reference),members(regenerated)
    if a!=b:
        diff=[x for x in a.keys() | b.keys() if a.get(x)!=b.get(x)]
        raise ValueError(f'{len(diff)} membership keys disagree under replay. Examples {diff[:5]}')
    def keyed(p):
        return sorted(rows(p/'estimates.csv'),key=lambda r:tuple(r[k] for k in (
            'phase','dataset','cell','family','endpoint','method','reference')))
    c,d = keyed(reference),keyed(regenerated)
    if c!=d:
        raise ValueError('estimates differ')
    names=('choices','primary_decisions','decomposition','invariants','cutoff_summary','theory_checks',
           'post_result_sensitivity')
    for name in names:
        if (reference/(name+'.csv')).read_bytes()!=(regenerated/(name+'.csv')).read_bytes():
            raise ValueError(f'{name} differs')
    return {'membership_hashes_equal':len(a),'estimate_rows_equal':len(c),'equal_csv_companions':list(names)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--reference',type=Path)
    a=p.parse_args()
    info={'registered_components':independent(a.results),
          'balanced_finite_overflow_components':verify_decomposition(a.results),
          'fixed_image_pair_checks':verify_real_pairs(a.results),
          'sensitivity_diagnostic_reconstruction':verify_sensitivity_diagnostics(a.results)}
    if a.reference:
        info['replay']=compare_replay(a.reference,a.results)
    audit.write_json(a.out,info)
    print(f'verified {len(info["registered_components"])} interval components',flush=True)


if __name__=='__main__':
    main()
