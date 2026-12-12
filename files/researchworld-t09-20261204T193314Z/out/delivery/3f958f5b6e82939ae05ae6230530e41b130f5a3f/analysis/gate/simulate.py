"""Write replicate-level data. No endpoint truth is used in any learner."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
from scipy.stats import binom
from threadpoolctl import threadpool_limits

from gate.design import (SPECS, closed_units, exposures, make_topology, partitions,
                         random_streams, topology_records, z_for)
from gate.estimators import (M, SIGMA, Z95, PlugIn, affine_arm, boost_evaluate,
                             exact_exposure_estimators, rarity_summary, residual_sign_factor,
                             snipe_weights)

KNOT=.73
BUMP_L=1.
SLOPE_MOD=1.5
CORE = ('affine','quadratic','cubic')


def surface(dgp,z,q,qt,g,curvature=M):
    s=2*z-1
    x=q-1
    if dgp=='flat':
        return z.astype(float)
    if dgp=='wrong_map':
        return z+s*(qt-1)
    if dgp=='vary_slopes':
        return z+s*(1+SLOPE_MOD*g)*x
    out = z+s*x
    if dgp.startswith('quadratic'):
        return out+s*curvature*x*x/2
    if dgp=='cubic':
        return out+s*curvature*x**3/6
    assert dgp=='affine'
    return out


def get_designs(spec,snap):
    a,p,l = make_topology(spec,snap)
    labels = partitions(spec,p,l)
    return a,p,labels,{d:closed_units(a,l) for d,l in labels.items()}


def record_audit(q,z,full,af):
    row={}
    for arm,a in enumerate(af):
        qa=q[z==arm]
        row.update({f'n{arm}':qa.size, f'full{arm}':np.sum(full[z==arm]),
                    f'qmin{arm}':qa.min() if qa.size else np.nan,
                    f'qmean{arm}':qa.mean() if qa.size else np.nan,
                    f'qsd{arm}':qa.std() if qa.size else np.nan,
                    f'qmax{arm}':qa.max() if qa.size else np.nan, f'arm{arm}':a.status,
                    f'U{arm}':a.u, f'D{arm}':a.d})
    u=af[0].u+af[1].u
    t=(af[0].d+af[1].d)/2
    gap=(af[0].gap**2+af[1].gap**2)/2
    a = (M/2/SIGMA)*np.sqrt(af[0].residual_sq+af[1].residual_sq)
    row.update(U=u,T=t,Tgap=gap, quad_resid_snr=a,
               lower_maxgap=SIGMA**2*u+(M*gap)**2,
               lower_ressign=SIGMA**2*u+(M*t)**2*residual_sign_factor(a),
               upper_risk=SIGMA**2*u+(M*t)**2)
    return row


def bump_rows(spec,phase,first,last,adj,degree,labels):
    # Both signs share each assignment and offset vector; affine base is identically zero.
    A=min(BUMP_L,M*(1-KNOT)**2)
    k=max(l.max()+1 for d,l in labels.items() if d!='node')
    probability_lb=max(0.,1.-binom.sf(np.floor(degree*KNOT),degree,.5).sum())
    for rep in range(first,last):
        coins,_,noise=random_streams(spec,phase,rep,k)
        for des,l in labels.items():
            z=z_for(des,l,coins)
            q,full,_=exposures(adj,degree,z)
            af=[affine_arm(q[z==a]) for a in (0,1)]
            row=dict(graph=spec.name,design=des,rep=rep,knot=KNOT,target_plus=A,target_minus=-A,
                     node_union_probability_lb=probability_lb, max_q=q.max(),
                     support_event=bool(q.max()<=KNOT),**record_audit(q,z,full,af))
            bump=(2*z-1)*(A/(2*(1-KNOT)**2))*np.maximum(q-KNOT,0)**2
            y0=SIGMA*noise
            yp,ym=y0+bump,y0-bump
            row['max_observed_gap']=np.max(np.abs(yp-ym))
            for name,y,target in [('plus',yp,A),('minus',ym,-A)]:
                e = af[1].w@y[z==1]-af[0].w@y[z==0] if all(a.w is not None for a in af) else np.nan
                row[f'estimate_{name}']=e
                row[f'error_{name}']=e-target
            yield row


def fit_rows(spec, phase, first, last, adj, degree, maps, units, extra):
    n = spec.n
    g = np.log1p(degree)
    g = (g-g.mean())/g.std() if g.std()>0 else np.zeros_like(g)
    k = max(l.max()+1 for d,l in maps.items() if d!='node')
    counts={d:np.diff(u.indptr) for d,u in units.items()}
    dgp_configs = [(d,M) for d in CORE]
    if spec.anchors:
        dgp_configs.append(('flat',M))
    stress = spec.family in ('ba','snap')
    if stress:
        dgp_configs += [('wrong_map',M),('vary_slopes',M)]
    for rep in range(first,last):
        obs,hold,noise=random_streams(spec,phase,rep,k)
        for des,l in maps.items():
            z,zf=z_for(des,l,obs),z_for(des,l,hold)
            q,full,qt=exposures(adj,degree,z,stress)
            qf,_,qtf=exposures(adj,degree,zf,stress)
            af=[affine_arm(q[z==a]) for a in (0,1)]
            a_w = all(a.w is not None for a in af)
            geom = record_audit(q,z,full,af)
            geom.update(graph=spec.name,rep=rep,design=des)
            assignment = (obs[1] if des=='node' else obs[0][:int(l.max())+1])
            w1,w3 = snipe_weights(units[des],assignment)
            fits={name:PlugIn(q,qf,z,zf,g,name) for name in ('dim','affine','quad')}
            if stress:
                fits.update(oracle=PlugIn(qt,qtf,z,zf,g,'affine'),
                            interaction=PlugIn(q,qf,z,zf,g,'interaction'))
            est = []
            cfgs=dgp_configs + (extra if des in ('aligned','shuffled','aligned_r2','shuffled_r2') else [])
            for dgp,curvature in cfgs:
                mu = surface(dgp,z,q,qt,g,curvature)
                muf = surface(dgp,zf,qf,qtf,g,curvature)
                y = mu+SIGMA*noise
                row=dict(graph=spec.name,rep=rep,design=des,dgp=dgp,target=1.,
                         M_audit=curvature, dgp_M=(curvature if dgp.startswith('quadratic') or dgp=='cubic' else 0.))
                active = ('dim','affine','quad') if dgp in CORE or dgp in ('flat','wrong_map','vary_slopes') else ('affine',)
                if dgp=='wrong_map':
                    active += ('oracle',)
                elif dgp=='vary_slopes':
                    active += ('interaction',)
                for method in active:
                    reg = fits[method]
                    e,f,status=reg.evaluate(y,muf)
                    if method=='affine':
                        assert a_w == bool(np.isfinite(e)), (spec.name,rep,des,status,geom)
                        if a_w:
                            exact=af[1].w@y[z==1]-af[0].w@y[z==0]
                            if not np.isclose(e,exact,rtol=1e-8,atol=1e-9):
                                raise ArithmeticError('SVD and affine audit fit disagree')
                            e=exact
                    row.update({f'est_{method}':e,f'factual_{method}':f,f'status_{method}':status})
                if len(active)>1:
                    ht,haj=exact_exposure_estimators(z,full,counts[des],y)
                    row.update(est_ht=ht,est_hajek=haj,est_snipe1=w1@y,est_snipe3=w3@y,
                               status_ht='defined' if np.isfinite(ht) else 'storage_overflow',
                               status_hajek='fit' if np.isfinite(haj) else 'missing_exposed_arm',
                               status_snipe1='fit',status_snipe3='fit')
                    if spec.anchors:
                        eb,fb,sb=boost_evaluate(q,z,qf,zf,y,muf)
                        row.update(est_boost=eb,factual_boost=fb,status_boost=sb)
                outcome_bias=np.nan
                if a_w:
                    outcome_bias=af[1].w@mu[z==1]-af[0].w@mu[z==0]-1
                    theory_bias=(-curvature*geom['T'] if dgp.startswith('quadratic') else 0.)
                    if (dgp in ('affine','flat') or dgp.startswith('quadratic')) and not np.isclose(
                            outcome_bias,theory_bias,rtol=1e-8,atol=1e-9):
                        raise ArithmeticError('Analytic and noiseless bias disagree')
                row.update(affine_noiseless_bias=outcome_bias,
                           affine_conditional_mse=SIGMA**2*geom['U']+outcome_bias**2)
                est.append(row)
            yield geom,est,q,z


def write_parquet(rows,out):
    tmp=out.with_suffix('.tmp')
    pd.DataFrame(rows).to_parquet(tmp,compression='zstd',index=False)
    tmp.replace(out)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snap',type=Path,default=Path('data/facebook_combined.txt.gz'))
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--graph',type=int,choices=range(len(SPECS)),required=True)
    p.add_argument('--phase',choices=('pilot','primary','bump','topology'),required=True)
    p.add_argument('--first',type=int,default=0)
    p.add_argument('--last',type=int,default=200)
    p.add_argument('--extra',type=float,nargs='*',default=[])
    a=p.parse_args()
    t=time.perf_counter()
    spec=SPECS[a.graph]
    a.out.mkdir(parents=True,exist_ok=True)
    adj,pairs,maps,units=get_designs(spec,a.snap)
    degree=np.diff(adj.indptr)
    tail=f'{spec.name}.{a.first:05d}-{a.last:05d}.parquet'
    if a.phase=='topology':
        rows=topology_records(spec,adj,pairs,maps)
        for row in rows:
            row.update(rarity_summary(units[row['design']]))
        (a.out/f'topology.{spec.name}.json').write_text(json.dumps(rows,indent=2,
             default=lambda x: x.item())+'\n')
    elif a.phase=='bump':
        assert spec.family=='linked'
        write_parquet(list(bump_rows(spec,'bump',a.first,a.last,adj,degree,maps)),a.out/f'bump.{tail}')
    else:
        assert spec.family!='linked'
        g_rows, f_rows, e_rows=[],[],[]
        if len(a.extra) not in (0,2):
            p.error('Supply zero or two extra curvature values')
        extras=list(zip(('quadratic_lo','quadratic_hi'),a.extra))
        for g,f,q,z in fit_rows(spec, a.phase,a.first,a.last,adj,degree,maps,units,extras):
            g_rows.append(g)
            f_rows.extend(f)
            if a.phase=='primary' and a.first==0 and g['rep']==0:
                e_rows.extend(dict(graph=spec.name,design=g['design'],rep=g['rep'],node=i,
                                   z=int(zi),q=float(qi),degree=int(di))
                              for i,(zi,qi,di) in enumerate(zip(z,q,degree)))
        if e_rows:
            write_parquet(e_rows,a.out/f'exposure.{tail}')
        write_parquet(g_rows,a.out/f'geometry.{tail}')
        write_parquet(f_rows,a.out/f'fits.{tail}')
    print(f'{a.phase} {spec.name} [{a.first},{a.last}) wall={time.perf_counter()-t:.2f}s',flush=True)


if __name__=='__main__':
    with threadpool_limits(limits=1):
        main()
