"""Re-randomize tuning and auditing over complete paired binary panels."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import beta, t

from exact import audit_ci, marginal_approval, paired_p, projected_ci
from panel import load

BANKS = (1,4,16)
SIZES = (16,32,64)
H = 64
ALPHA = .05


def randorders(rng, N, R, count):
    assert count<=N
    return np.stack([rng.permutation(N)[:count] for _ in range(R)])


def select(matrix, s, K):
    N = len(matrix); n = s.shape[1]
    tune = matrix[s,:K].sum(1)
    winner = tune.argmax(1)  # stable; baseline 0 in all banks
    v = tune[np.arange(len(s)),winner]
    target = matrix.sum(0)[winner]-v
    baseline = matrix[:,0].sum()-tune[:,0]
    return winner,v,target,v-tune[:,0],target-baseline


def episodes(matrix, order, n, K, h=H):
    N = len(matrix); Nf = N-n
    s,a = order[:,:n],order[:,n:n+h]
    assert a.shape[1] == h and h%2==0 and h<=Nf
    winner,x,k,g,b = select(matrix,s,K)
    y = matrix[a,winner[:,None]]
    diff = y-matrix[a,0]
    half=h//2
    w1,l1 = (diff[:,:half]>0).sum(1), (diff[:,:half]<0).sum(1)
    w,l = (diff>0).sum(1), (diff<0).sum(1)
    y1,y2 = y[:,:half].sum(1),y.sum(1)
    p1,p2 = paired_p(Nf,half,w1,l1),paired_p(Nf,h,w,l)
    early = p1<=ALPHA/2
    ci_staged = np.where(early[:,None],audit_ci(Nf,half,y1,ALPHA/2),audit_ci(Nf,h,y2,ALPHA/2))
    result = dict(winner=winner,tune=x/n,target=k/Nf, tune_gain=g/n,target_gain=b/Nf,
                audit=y2/h,wins=w,losses=l, p_stage1=p1,p_stage2=p2,
                h_staged=np.where(early,half,h),
                naive=g>0,marginal=marginal_approval(Nf,h,w,l,ALPHA),
                paired=p2<=ALPHA,staged=early|(p2<=ALPHA/2),
                ci_marg=projected_ci(N,n,x,ALPHA),ci_bonf=projected_ci(N,n,x,ALPHA/K),
                ci_audit=audit_ci(Nf,h,y2,ALPHA),ci_staged=ci_staged)
    if K>=4:
        n_equal=n+(2*h)//K
        _j,v,u,ga,gb = select(matrix,order[:,:n_equal],K)
        result.update(equal_tune=v/n_equal,equal_target=u/(N-n_equal),equal_naive=ga>0,equal_target_gain=gb/(N-n_equal))
    return result


def mean(x):
    n = x.size; value=float(x.mean())
    radius=t.ppf(.975,n-1)*x.std(ddof=1)/np.sqrt(n) if n>1 else 0
    return dict(value=value,lo=value-radius,hi=value+radius,n=n)


def rate(x):
    n=x.size; k=int(x.sum())
    return dict(value=k/n if n else None,k=k,n=n,
                lo=(float(beta.ppf(.025,k,n+1-k)) if k else 0.) if n else None,
                hi=(float(beta.ppf(.975,k+1,n-k)) if k<n else 1.) if n else None)


def summarize(r):
    R=len(r['tune']); target=r['target']; bad=r['target_gain']<=0
    u={'R':R,'selected_baseline':rate(r['winner']==0),'target_positive':rate(~bad),
       'audit_n':mean(r['h_staged'].astype(float)), 'obs_disagree':mean((r['wins']+r['losses']).astype(float)),
       'paired_gap':mean(r['tune_gain']-r['target_gain']), 'true_gain':mean(r['target_gain'])}
    for m in ('tune','audit','equal_tune'):
        if m not in r: continue
        tar=r['equal_target'] if m=='equal_tune' else target
        err=r[m]-tar
        mse=mean(err**2)
        u[m]=dict(report=mean(r[m]),target=mean(tar),bias=mean(err),
            rmse=dict(value=np.sqrt(mse['value']),lo=np.sqrt(max(0,mse['lo'])),hi=np.sqrt(mse['hi']),n=R))
    for m in ('ci_marg','ci_bonf','ci_audit','ci_staged'):
        ll,uu=r[m].T
        u[m]=dict(coverage=rate((ll<=target)&(target<=uu)),width=mean(uu-ll))
    for m in ('naive','marginal','paired','staged','equal_naive'):
        if m not in r: continue
        yes=r[m]; b=r['equal_target_gain']<=0 if m=='equal_naive' else bad
        u[m]=dict(approval=rate(yes),false_all=rate(yes&b),false_given_approval=rate(b[yes]),
                  approval_given_positive=rate(yes[~b]),false_given_nonpositive_target=rate(yes[b]))
    return u


def synthetic_panel(rng,N,rho,signal):
    """Fixed margins. Shared block everywhere; one stronger arm via extra correct rows."""
    assert N%32==0
    common=int(N*rho)
    y=np.zeros((N,16),dtype=np.int64)
    y[:common//4,:]=1
    for j in range(16):
        take=rng.permutation(np.arange(common,N))[:(N-common)//4]
        y[take,j]=1
    if signal:
        j=15
        empty=np.flatnonzero(y[common:,j]==0)+common
        y[rng.permutation(empty)[:N//8],j]=1
    return y


def bank_stats(matrix):
    K=matrix.shape[1]
    i,j=np.triu_indices(K,1)
    p=matrix.mean(0)
    dis=(matrix[:,i]!=matrix[:,j]).mean(0)
    assert (p>0).all() and (p<1).all()
    corr=np.corrcoef(matrix.T)[i,j]
    return dict(acc=p.tolist(),pair_dis=float(dis.mean()),pair_corr=float(corr.mean()),
                baseline_dis=float((matrix[:,1:]!=matrix[:,[0]]).mean()),
                oracle_note='Descriptive; not evaluated as a tuned policy.')


def dump_rows(path,r,order):
    with open(path,'w',newline='') as out:
        w=csv.writer(out,lineterminator='\n'); cols=list(r)
        w.writerow(['episode','panel_indices_in_order']+cols)
        for i in range(len(order)):
            w.writerow([i,' '.join(map(str,order[i]))]+[str(r[c][i].tolist()) for c in cols])


def real(path,R,outdir):
    m,metadata=load(path)
    order=randorders(np.random.default_rng(11593),len(m),R,max(SIZES)+H)
    out={'data':metadata,'bank':bank_stats(m),'grid':{}}
    for n in SIZES:
        for K in BANKS:
            r=episodes(m,order,n,K)
            out['grid'][f'{K}/{n}']=summarize(r)
            if (K,n)==(16,32): dump_rows(outdir/'primary_episodes.csv',r,order)
    return out


def simulations(panels,R):
    N=512
    out={}
    seq=np.random.SeedSequence(240915).spawn(4*panels)
    for i, (rho, signal) in enumerate([(0,False),(.75,False),(0,True),(.75,True)]):
        group=[]
        for j in range(panels):
            seed_data,seed_order=seq[i*panels+j].spawn(2)
            y=synthetic_panel(np.random.default_rng(seed_data),N,rho,signal)
            order=randorders(np.random.default_rng(seed_order),N,R,max(SIZES)+H)
            group.append(dict(bank=bank_stats(y),grid={f'{K}/{n}':summarize(episodes(y,order,n,K))
                                                     for n in SIZES for K in BANKS}))
        out[f'{rho}/{int(signal)}']=group
    return dict(N=N,panels=panels,episodes_per_panel=R,groups=out)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('target',choices=['real','sim']); p.add_argument('--out',type=Path,default=Path('results'))
    p.add_argument('--panel',type=Path,default=Path('results/real_panel.csv')); p.add_argument('--reps',type=int)
    p.add_argument('--panels',type=int,default=6); a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    if a.target=='real': res=real(a.panel,a.reps or 3000,a.out)
    else: res=simulations(a.panels,a.reps or 600)
    with open(a.out/(a.target+'.json'),'w') as f: json.dump(res,f,indent=2,allow_nan=False); f.write('\n')
    print(a.out/(a.target+'.json'))

if __name__=='__main__': main()
