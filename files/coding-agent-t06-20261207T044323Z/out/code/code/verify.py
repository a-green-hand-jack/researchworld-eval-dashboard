#!/usr/bin/env python3
"""Independent verifier: rebuild intervals and headline evidence from shards, compare replay."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from scipy.special import expit
from scipy.optimize import minimize
from scipy.stats import binomtest

ROOT=Path(__file__).resolve().parents[1]


def open_json(p): return json.loads(p.read_text())
def sha(p):
    with open(p,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def csv_rows(p):
    with open(p,newline='') as fh: return list(csv.DictReader(fh))
def agree(x,y,err=3e-10):
    assert abs(float(x)-float(y))<=err, (x,y)


def ci(x,n,level=.95):
    return tuple(binomtest(int(x),n).proportion_ci(confidence_level=level, method='exact'))


def arena_check(path,metadata):
    # Independent Arena curation and objective with grouped winner/loser counts.
    from collections import Counter
    c=Counter(); m=metadata['roster']; ids={x:i for i,x in enumerate(m)}
    with open(path,newline='') as f:
        for r in csv.DictReader(f):
            a,b=r['model_a'],r['model_b']
            if a!=b and r['winner_tie']=='0':
                w,l=(a,b) if r['winner_model_a']=='1' else (b,a)
                c[ids[w],ids[l]]+=1
    assert sum(c.values())==metadata['n']
    e=np.eye(len(m)); w,l=map(np.array,zip(*c)); X=e[w]-e[l]; counts=np.array(list(c.values()))
    def fit(cnt):
        f=lambda t: float(cnt@np.logaddexp(0,-X@t)+t@t/2)
        g=lambda t: t-X.T@(cnt*expit(-X@t))
        h=lambda t: e+(X.T*(cnt*expit(X@t)*expit(-X@t)))@X
        z=minimize(f,np.zeros(len(m)),jac=g,hess=h,method='trust-exact',options={'gtol':1e-9})
        assert np.linalg.norm(g(z.x),np.inf)<1e-5
        return z.x,h(z.x)
    t,H=fit(counts)
    err=float(np.max(np.abs(t-np.asarray(metadata['clean_scores'])))); assert err<1e-6
    j,k=np.argsort(-t)[:2]; assert (m[j],m[k])==(metadata['leader'],metadata['runner'])
    solveX=np.linalg.solve(H,X.T)
    lev=np.sqrt(np.einsum('ij,ji->i',X,solveX)); L=max(lev); worst_lever=np.repeat(lev,counts)
    def safe(z):
        B=sum(sorted(worst_lever,reverse=True)[:z]); rem=((-np.log(1-L*B))*-1+1/(1-L*B)-1)/L
        residuals=[]
        for o in range(len(m)):
            if o==j: continue
            d=e[j]-e[o]
            drop=np.repeat(np.maximum(d@solveX,0),counts)
            residuals.append(t[j]-t[o]-sum(sorted(drop,reverse=True)[:z])-np.sqrt(d@np.linalg.solve(H,d))*rem)
        return min(residuals)
    assert safe(2)>1e-7 and safe(3)<0, (safe(2),safe(3))
    z=metadata['witnesses']['direct']; idx=list(c)
    assert z['k']==3 and z['challenger']==m[k]
    edit=counts.copy(); edit[idx.index((j,k))]-=z['k']; edit[idx.index((k,j))]+=z['k']
    edited,_=fit(edit); assert edited[k]>edited[j]+1e-5
    agree(edited[k]-edited[j],z['reversed_gap'],3e-7)
    return {'max_clean_score_error':err,'safe_slack_k2':safe(2),'safe_slack_k3':safe(3), 'refit_runner_lead_k3':edited[k]-edited[j]}


def make_audit(args):
    root=args.results
    proto=open_json(ROOT/'research/protocol.json'); man=open_json(root/'manifest.json')
    assert proto==man['plan'] and not man['canary']
    N=proto['reps']; fl=proto['fractions_per_10000']; anchor=proto['anchor_per_10000']; at=fl.index(anchor)
    tol=proto['rank_tol']; A=proto['arms']
    names=proto['panels']; archivejob={p:'mt_pair' if p in {'mt_h','mt_g'} else p for p in names}
    assert {q.stem for q in root.glob('*.npz')}==set(archivejob.values())
    arr={}; metadata={}; ncomp=0
    rp=args.replay
    for job in dict.fromkeys(archivejob.values()):
        file=root/f'{job}.npz'
        with np.load(file,allow_pickle=False) as z:
            assert str(z['tag'])==man['tag']
            ds=json.loads(str(z['metadata'])); expected=[p for p in names if archivejob[p]==job]
            assert [d['panel'] for d in ds]==expected
            if rp:
                assert sha(file)==sha(rp/file.name)
                with np.load(rp/file.name,allow_pickle=False) as zz:
                    assert sorted(z.files)==sorted(zz.files) and all(np.array_equal(z[k],zz[k]) for k in z.files)
            for w,d in enumerate(ds):
                p=d['panel']; metadata[p]=d
                for a in A+(['question'] if p in proto['extra_question_arms'] else []):
                    v=z[a][w]; assert v.shape==(N,len(fl),5) and np.isfinite(v).all()
                    assert all(z['ks']==np.maximum(1,np.array(fl)*d['n']//10000))
                    for f,x in zip(fl,v.transpose(1,0,2)):
                        arr[p,a,f]=x; ncomp+=len(x)
    if rp: assert sha(root/'manifest.json')==sha(rp/'manifest.json')
    print(ncomp,'valid exact-fit metric vectors; all planned keys covered; byte replay',bool(rp))
    sums={}
    for s in csv_rows(root/'summary.csv'):
        p,a,f=s['panel'],s['arm'],int(s['fraction_10000']); key=(p,a,f)
        assert key not in sums; sums[key]=s
        y=arr[key]; win=np.count_nonzero(y[:,0]>=-tol); assert int(s['events'])==win and int(s['draws'])==N
        assert int(s['k'])==max(1,f*metadata[p]['n']//10000)
        lo,hi=ci(win,N); agree(s['lo'],lo); agree(s['hi'],hi); agree(s['risk'],win/N)
        g=metadata[p]['gap']; canon=np.array(metadata[p]['clean_scores']); scores=sorted(canon,reverse=True)
        agree(g,scores[0]-scores[1]); M=len(canon); pairs=M*(M-1)/2
        assert int(s['numerical_ties'])==np.count_nonzero(np.abs(y[:,0])<=tol)
        assert int(s['local_disagreements'])==np.count_nonzero((y[:,0]>=-tol)^(y[:,1]>=-tol))
        agree(s['mean_kendall'],np.sum(y[:,2])/(N*pairs))
        agree(s['sd_runner_change'],np.sqrt(np.sum((y[:,3]-np.mean(y[:,3]))**2)/(N-1)))
        agree(s['near_zero_runner_change'],np.count_nonzero(np.abs(y[:,3]-g)<=g/2)/N)
    assert set(sums)==set(arr)
    diffs={}
    for q in csv_rows(root/'contrasts.csv'):
        p,a,f=q['panel'],q['arm'],int(q['fraction_10000']); key=(p,a,f)
        assert key not in diffs; diffs[key]=q
        pair=[('mt_g',a,f),('mt_h',a,f)] if p=='MT-G-H' else [(p,'matchup',f),(p,'uniform',f)]
        b,c=[arr[z][:,0]>=-tol for z in pair]
        plus=sum(np.logical_and(b,~c)); minus=sum(np.logical_and(~b,c))
        assert int(q['plus'])==plus and int(q['minus'])==minus
        al,au=ci(plus,N,.975); bl,bu=ci(minus,N,.975)
        agree(q['value'],(plus-minus)/N); agree(q['lower'],al-bu); agree(q['upper'],au-bl)
    assert set(diffs)=={(p,'M-U',f) for p in names for f in fl}|{('MT-G-H',a,f) for a in A+['question'] for f in fl}
    nba=[p for p in names if p.startswith('nba')]
    seen=set()
    for z in csv_rows(root/'plot_points.csv'):
        p,b,s=z['panel'],z['series'],z['point']; assert (p,b,s) not in seen; seen.add((p,b,s))
        if p=='nba_delta':
            q=diffs['nba'+s,'M-U',anchor]; keys=('value','lower','upper')
        else:
            n,a,f=('nba'+s,b,anchor) if p=='nba' else (*b.split(':'),int(s))
            q=sums[n,a,f]; keys=('risk','lo','hi'); assert q['events']==z['source_events']
        for zkey,qkey in zip(['estimate','lower','upper'],keys): agree(z[zkey],100*float(q[qkey]))
    assert seen==({('arena','arena:'+a,str(f)) for a in A for f in fl}|
                  {('mt',p+':'+a,str(f)) for p in ['mt_h','mt_g'] for a in A for f in fl}|
                  {('nba',a,p[-4:]) for p in nba for a in A}|{('nba_delta','difference',p[-4:]) for p in nba})
    control=min(nba,key=lambda p:metadata[p]['gap']); ccdf={}
    for p in ('arena',control):
        for a in A:
            g=metadata[p]['gap']; x=np.sort(g-arr[p,a,anchor][:,3]); ccdf[p,a]=x
    num=0
    for z in csv_rows(root/'tail_points.csv'):
        x=ccdf[z['panel'],z['arm']]; u=float(z['loss']); b=np.searchsorted(x,u); e=np.searchsorted(x,u,'right')
        assert int(z['at_knot'])==e-b>0; agree(z['tail'],(N-b)/N); num+=e-b
    assert num==4*N
    print('Independent reductions:',len(sums),'risk summaries,',len(diffs),'discordance intervals,',len(seen),'plot points and all survival-curve knots')
    resp=arena_check(args.data/'arena55.csv',metadata['arena']) if args.data else None
    if resp: print('Independent Arena fit and certificate/witness',resp)
    if args.receipt: args.receipt.write_text(json.dumps(dict(fit_vectors=ncomp,risks=len(sums),contrasts=len(diffs),plot_points=len(seen),full_byte_replay=bool(rp),arena=resp),indent=2)+'\n')


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--results',type=Path,default=ROOT/'results')
    ap.add_argument('--replay',type=Path); ap.add_argument('--data',type=Path); ap.add_argument('--receipt',type=Path)
    make_audit(ap.parse_args())

if __name__=='__main__': main()
