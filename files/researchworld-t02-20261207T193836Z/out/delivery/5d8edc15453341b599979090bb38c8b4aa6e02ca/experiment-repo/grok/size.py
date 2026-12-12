"""Development-only power sensitivity using registered bounded-mean decisions.

Fork scenarios retain sampled same-block direction bounds. Native scenarios use
scale (not direction) of development differences. This is a model sensitivity,
not a guarantee and emphatically not an experimental outcome.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.special import logsumexp
from scipy.stats import beta

from .analyze import DELTA, MIX, TAIL, WEIGHTS


def empirical_fork(rows, target, stress):
    profiles=[]
    for row in rows:
        p,m=float(row['C_plus']),float(row['C_minus'])
        a,v=int(row['A']=='True'),int(row['V']=='True')
        profiles.append((p,m,a,v,1.))
    if stress=='low_overlap':
        # One fifth of each profile fails verification. Preserve its capacity
        # to show a policy effect but not the negative interpretation gate.
        profiles=[(p,m,a,v,.8) for p,m,a,v,_ in profiles] + [
            (p,m,a,0,.2) for p,m,a,v,_ in profiles]
    elif stress=='more_headroom':
        # Sensitivity to the prevalence of bound-positive blocks in a six-block
        # pilot. Reweight empirical profiles, not any observed treatment effect.
        profiles=[(p,m,a,v,3. if p>0 else 1.) for p,m,a,v,_ in profiles]
    x=[]; w=[]; A=[]; VC=[]; VCneg=[]
    mass_total=sum(mass for *_,mass in profiles)
    for plus,minus,a,v,mass in profiles:
        x.append(np.array([-minus,-.5*minus,0,.5*plus,plus]))
        w.append(np.array([.1,.2,.4,.2,.1]) * mass/mass_total)
        A.extend([a]*5); VC.extend([v*plus]*5); VCneg.extend([v*minus]*5)
    x=np.asarray(x); w=np.asarray(w)

    def tilted(tilt):
        # Tilt within each opportunity profile, never reweight profiles.
        logp=np.log(w) + tilt*x
        return (np.exp(logp-logsumexp(logp,axis=-1,keepdims=True)) * w.sum(axis=-1,keepdims=True)).ravel()
    x1=x.ravel()
    if not np.dot(x1,tilted(-1024))<target<np.dot(x1,tilted(1024)):
        return None
    theta=brentq(lambda q:np.dot(x1,tilted(q))-target,-1024,1024)
    return x1,tilted(theta),np.array(A),np.array(VC),np.array(VCneg)


def native_mu(rows, target, mode):
    # Symmetric scale envelope around predeclared truths, not the observed sign.
    observed_scale=float(np.std([float(r['native_L']) for r in rows],ddof=1))
    if mode=='pilot_scale':
        gap=max(.06,observed_scale)/np.sqrt(.8)
        x=np.array([-gap,0.,gap])+target; w=np.array([.4,.2,.4])
    elif mode=='sd18_or_wider':
        gap=max(.18,observed_scale)/np.sqrt(.8)
        x=np.array([-gap,0.,gap])+target; w=np.array([.4,.2,.4])
    else:
        # A rare asymmetric tail can defeat weak negative claims.
        shift=.8
        mass=.05
        x=np.array([target-mass*shift/(1-mass),target+shift]); w=np.array([1-mass,mass])
    if np.max(np.abs(x))>1:
        return None
    return x,w,np.ones_like(x),np.ones_like(x),np.ones_like(x)


def simulate(law,n,reps,rng):
    x,p,a,vc,vcn=law
    count=rng.multinomial(n,p,size=reps)
    mx=np.dot(x,p); sd=np.sqrt(np.dot((x-mx)**2,p))
    def reject(m,s):
        logf=np.log1p((s*(x-m)/(1+s*m))[:,None]*MIX)
        return logsumexp(count @ logf + np.log(WEIGHTS),axis=1)>=-np.log(TAIL)
    support=reject(DELTA,1); exclude=reject(DELTA,-1); equiv=exclude & reject(-DELTA,1)
    reverse_support=reject(-DELTA,-1)
    eligible=(count @ a)/n>=.5
    joint=eligible & ((count @ vc)/n>=.1)
    reverse=eligible & ((count @ vcn)/n>=.1)
    # Support for a positive bounded mean does not require a negative-interpretation caveat.
    return dict(sd=sd,mean_A=np.dot(a,p),mean_VC_plus=np.dot(vc,p),mean_VC_minus=np.dot(vcn,p),
            **{name:float(z.mean()) for name,z in dict(support=support,exclude=exclude,equiv=equiv,
                support_reverse=reverse_support,gate_positive=joint,gate_negative=reverse,
                exclude_joint=exclude&joint,equiv_joint=equiv&joint).items()},
            **{name+'_mc_lower95':float(beta.ppf(.05,k,reps-k+1)) if k else 0. for name,k in dict(
                support=int(support.sum()),support_reverse=int(reverse_support.sum()),exclude=int(exclude.sum()),
                exclude_joint=int((exclude&joint).sum())).items()})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pilot-summary',type=Path,required=True)
    p.add_argument('--blocks',type=Path,required=True)
    p.add_argument('--n',nargs='+',type=int,default=[128,160,192,256,384,512])
    p.add_argument('--reps',type=int,default=20000)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    import json
    assert json.loads(a.pilot_summary.read_text())['phase']=='development'
    with a.blocks.open(newline='') as f:
        rows=list(csv.DictReader(f))
    assert all(1001<=int(row['block'])<=1999 for row in rows)
    rng=np.random.Generator(np.random.PCG64(815301))
    results=[]
    for contrast,maker,variants in [('fork_G',empirical_fork,('pilot_overlap','low_overlap','more_headroom')),
        ('native_L',native_mu,('pilot_scale','sd18_or_wider','rare_tail'))]:
        for mode in variants:
            for mu in (-.15,0.,.01,.05,.10,.15):
                law=maker(rows,mu,mode)
                for n in a.n:
                    results.append(dict(contrast=contrast,scenario=mode,n=n,true_mean=mu,
                         status='infeasible_truth' if law is None else 'simulated',replicates=a.reps) |
                         ({} if law is None else simulate(law,n,a.reps,rng)))
    fields=list(dict.fromkeys(k for r in results for k in r))
    with a.out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(results)


if __name__=='__main__':
    main()
