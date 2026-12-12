"""Validate case archive and create analysis CSVs. Run with python -m src.summarize."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.stats import t, norm
from .run import POP, N, CAL, SCORES, REF, P, rank, exact_group, sigma


def mean_ci(v):
    n = len(v)
    m = np.mean(v)
    d = t.ppf(.975, n-1)*np.std(v, ddof=1)/np.sqrt(n)
    return m, m-d, m+d


def wilson(v):
    n, m = len(v), np.mean(v)
    z = norm.ppf(.975)
    d = 1+z*z/n
    c = (m+z*z/(2*n))/d
    w = z*np.sqrt(m*(1-m)/n+z*z/(4*n*n))/d
    return m, max(0,c-w), min(1,c+w)


def row(keys, v, ci=mean_ci, **extras):
    m, l, h = ci(v)
    return dict(**keys, batches=len(v), est=m, lo=l, hi=h, **extras)


def load(exp):
    note = json.loads((exp/'COMPLETE.json').read_text())
    assert hashlib.sha256((exp/'cases.npz').read_bytes()).hexdigest() == note['cases_sha256']
    with np.load(exp/'cases.npz', allow_pickle=False) as f:
        z = dict(f)
    r = note['reps']
    a = note['audit']
    assert z['counts'].shape == (len(POP),r,len(N),2)
    assert z['q'].shape == (len(POP),r,len(N),len(CAL),2,3)
    assert (z['counts'].sum(axis=-1)==N).all() and (z['counts']>=0).all()
    for k in ('coverage','set_mass','matched_mass'):
        assert np.isfinite(z[k]).all() and (z[k]>=0).all() and (z[k]<=1+1e-12).all()
    for i,n in enumerate(N):
        x = z['counts'][:,:,i]
        assert (np.isposinf(z['q'][:,:,i,1]) == (rank(x)>x)[...,None]).all()
        assert (z['q'][:,:,i,0,0]==z['q'][:,:,i,0,1]).all()
    if a:
        assert z['audit_coverage'].shape == (len(POP),a,len(N),len(CAL),2,3)
    return note,z


def reduce(note,z):
    rel, delta, geo, cmp, deploy, audit = [],[],[],[],[],[]
    for i,pop in enumerate(POP):
        for j,n in enumerate(N):
            for s,score in enumerate(SCORES[:3]):
                for g,grp in enumerate(('common','rare')):
                    diff = z['coverage'][i,:,j,1,g,s] - z['coverage'][i,:,j,0,g,s]
                    delta.append(row(dict(pop=pop,n=n,score=score,group=grp),diff))
                for m,cal in enumerate(CAL):
                    key = dict(pop=pop,n=n,score=score,cal=cal)
                    c = z['coverage'][i,:,j,m,:,s]
                    rel.append(row(dict(**key,group='marginal',metric='mean'),c @ P,
                                   theory=rank(n)/(n+1) if m==0 else sum(P[g]*exact_group(n,P[g])[0] for g in range(2))))
                    for g,grp in enumerate(('common','rare')):
                        x = dict(**key,group=grp)
                        th = exact_group(n,P[g]) if m==1 else (np.nan,np.nan,0.)
                        for metric,v,ci,truth in zip(('mean','tail','full'), (c[:,g],c[:,g]<.85,np.isposinf(z['q'][i,:,j,m,g,s])), (mean_ci,wilson,wilson), th):
                            rel.append(row(dict(**x,metric=metric),v,ci,theory=truth,events=int(v.sum()) if metric!='mean' else ''))
                        for f,ref in enumerate(REF):
                            deploy.append(row(dict(**x,ref=ref),z['set_mass'][i,:,j,m,g,s,f]))
        if i < 4:
            for g,grp in enumerate(('common','rare')):
                for f,ref in enumerate(REF):
                    val=z['matched_mass'][i,:,g,:,f]
                    x=dict(pop=pop,group=grp,ref=ref)
                    for s,score in enumerate(SCORES):
                        geo.append(row(dict(**x,score=score),val[:,s]))
                    for a,b in ((2,3),(1,0),(2,0)):
                        cmp.append(row(dict(**x,a=SCORES[a],b=SCORES[b]),val[:,a]-val[:,b]))
    a = note['audit']
    if a:
        def check(metric, diff):
            audit.append(dict(metric=metric,batches=a,entries=diff.size,
                              avg_abs=np.abs(diff).mean(),max_abs=np.abs(diff).max()))
        coarse, fine = z['coverage'][:,:a], z['audit_coverage']
        check('rare content',fine[:,:,:,:,1]-coarse[:,:,:,:,1])
        check('rare tail indicator',(fine[:,:,:,:,1]<.85).astype(int)-(coarse[:,:,:,:,1]<.85).astype(int))
        check('content at coarse matched radius',z['audit_content_at_coarse'][:4]-.9)
        check('matched mass',z['audit_matched_mass'][:4]-z['matched_mass'][:4,:a])
        for f,ref in enumerate(REF):
            m0,m1=z['matched_mass'][:4,:a,:,: ,f],z['audit_matched_mass'][:4,:,:,:,f]
            for x,y in ((2,3),(1,0),(2,0)):
                check(f'{ref}: {SCORES[x]} minus {SCORES[y]}', (m1[...,x]-m1[...,y])-(m0[...,x]-m0[...,y]))
            v0, v1 = m0[3,:,1,2]-m0[3,:,1,3], m1[3,:,1,2]-m1[3,:,1,3]
            audit.append(dict(metric=f'{ref}: L-edge rare oracle sensitivity',batches=a,entries=a,
                              avg_abs=np.mean(np.abs(v1-v0)),max_abs=np.max(np.abs(v1-v0)),
                              mean_coarse=np.mean(v0),mean_fine=np.mean(v1)))
        for label,power,mass,qs in [('coarse',0,z['matched_mass'][:,:a],z['matched_q'][:,:a]),('fine',2,z['audit_matched_mass'],z['audit_matched_q'])]:
            check(f'logratio Aitchison integration ({label})',mass[:4,:,:,2,1]+np.expm1(-qs[:4,:,:,2]**2/(2*.9**2)))
        check('logratio Aitchison matched mass (vs exact population)',z['matched_mass'][2:4,:a,:,2,1]-(1-.1**((np.array([sigma(2,0),sigma(2,1)])/.9)**2)))
    for i in (2,3,4):
        q=z['q'][i,...,2]
        scales=np.array([sigma(i,g) for g in (0,1)])
        diff=z['coverage'][i,...,2]+np.expm1(-q**2/(2*scales**2))
        audit.append(dict(metric=f'{POP[i]} Aitchison coverage vs analytic',batches=note['reps'],
                          entries=diff.size,avg_abs=np.abs(diff).mean(),max_abs=np.abs(diff).max()))
    return dict(reliability=rel,delta=delta,shape_mass=geo,shape_diff=cmp,deployed_mass=deploy,audit=audit)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('exp',type=Path)
    a=ap.parse_args()
    note,z=load(a.exp)
    for k,rows in reduce(note,z).items():
        if not rows:
            continue
        # Marginal rows omit events; take the ordered union.
        fields=list(dict.fromkeys(col for r in rows for col in r))
        with (a.exp/f'{k}.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields)
            w.writeheader(); w.writerows(rows)


if __name__=='__main__':
    main()
