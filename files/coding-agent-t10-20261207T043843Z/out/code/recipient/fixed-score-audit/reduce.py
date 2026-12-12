"""Validate complete paired shards, then write numerical records and audit exports."""
import argparse, csv, json, hashlib
from pathlib import Path
import numpy as np
from scipy.stats import norm
from experiment import CELLS, METHODS, ROOT, sha, frame


def write_csv(p,rows):
    assert rows
    with Path(p).open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0])); w.writeheader(); w.writerows(rows)


def write_json(p,x): Path(p).write_text(json.dumps(x,indent=2)+'\n')


def summary_flags(c):
    n=len(c); p=c.mean(); z=norm.isf(.025); q=z*z/n
    h=z*np.sqrt(p*(1-p)/n+q/(4*n))/(1+q); c=(p+q/2)/(1+q)
    return p, max(0.,c-h),min(1.,c+h)


def ratio(a,b):
    r=a.mean()/b.mean(); phi=(a-r*b)/b.mean()
    se=phi.std(ddof=1)/np.sqrt(len(a))
    return 1-r,se


def reduce(src,out):
    src=Path(src); out=Path(out); out.mkdir(parents=True,exist_ok=True)
    meta=json.loads((src/'identity.json').read_text()); digest=meta.pop('fingerprint'); R,ns=meta['reps'],meta['seed']
    assert hashlib.sha256(json.dumps(meta,sort_keys=True).encode()).hexdigest()==digest
    assert meta['wine_frame']==sha(src/'wine_frame.npz')
    for p,h in meta['sources'].items(): assert sha(ROOT/p)==h
    smoke=ns==30261207 and R==64
    if not smoke: assert ns==20261207 and R==6000
    names=CELLS if not smoke else [CELLS[i] for i in [0,11,16,18,23]]
    ledger,results,planned,contrasts,diagnostics,endpoints=[],[],[],[],[],[]
    receipt=json.loads((src/'receipts.json').read_text()); index={a['file']:a for a in receipt}
    assert len(index)==len(receipt)==len(names)
    assert {f'{f}-{n}.npz' for f,n in names}==set(index)=={p.name for p in src.glob('*.npz') if p.name!='wine_frame.npz'}
    combos=[('fisher4',b) for b in METHODS[:4]]+[('post','greg'),('greg','wald'),('post','wald')]
    for f,n in names:
        cell=f'{f}-{n}'; path=src/f'{cell}.npz'; assert sha(path)==index[path.name]['sha256']
        with np.load(path) as d:
            assert str(d['fingerprint'])==digest and int(d['reps'])==R and int(d['seed'])==ns
            assert str(d['field'])==f and int(d['n'])==n and list(d['method'])==list(METHODS)
            M,K=int(d['M']),int(d['K']); truth=K/M; X,N=d['xh'],d['nh']; a=d['intervals']; z=d['centers']; fl=d['flags']
            s,y,b,_,m=frame(f,src/'wine_frame.npz'); assert (m.sum(),m@y)==(M,K)
            assert np.array_equal(np.bincount(b,weights=m),d['nhframe']) and np.array_equal(np.bincount(b,weights=m*y),d['khframe'])
            assert len(N)==len(X)==R and np.all(N.sum(1)==n) and np.all((X>=0)&(X<=N))
            assert a.shape==(R,len(METHODS),2) and np.all(np.isfinite(a)) and np.all(a[:,:,1]>=a[:,:,0])
            assert (a[:,:,0]>=X.sum(1)[:,None]/M-1e-12).all() and (a[:,:,1]<=(M-n+X.sum(1)[:,None])/M+1e-12).all()
            w=a[:,:,1]-a[:,:,0]; cover=(a[:,:,0]<=truth)&(truth<=a[:,:,1])
            for j,method in enumerate(METHODS):
                p,lo,hi=summary_flags(cover[:,j]); theta=w[:,j].mean(); count=int(cover[:,j].sum())
                kk=dict(panel=f,case=cell,method=method,config='v1',seed=str(ns))
                results.append(dict(cell=cell,frame=f,n=n,M=M,K=K,method=method,reps=R,covered=count,cov=p,covlo=lo,covhi=hi,
                                    width=theta,width_se=w[:,j].std(ddof=1)/np.sqrt(R),fallbacks=int(fl[:,j].sum()),
                                    zero_width=int((w[:,j]==0).sum())))
                ledger.append(dict(**kk,fingerprint=digest,status='ok',value=str(theta),reason=''))
                planned.append(dict(**kk,disposition='run'))
                if method in ('hg','fisher4'):
                    endpoints.extend(dict(stratum=cell,block_id=f'{cell}:{k}',method=method,status='ok',numerator=int(v),denominator=1) for k,v in enumerate(cover[:,j]))
            for aa,bb in combos:
                i,j=METHODS.index(aa),METHODS.index(bb); gain,se=ratio(w[:,i],w[:,j]); dd=w[:,j]-w[:,i]
                g=norm.isf(.025)*se; h=norm.isf(.0125)*se
                contrasts.append(dict(cell=cell,frame=f,n=n,candidate=aa,reference=bb,reps=R,saving=gain,
                                      lo=gain-g,hi=gain+g,lo97=gain-h,hi97=gain+h,
                                      diff=dd.mean(),diff_se=dd.std(ddof=1)/np.sqrt(R),cover_diff=cover[:,i].mean()-cover[:,j].mean()))
            sc=s-np.average(s,weights=m); yc=y-truth; v=np.average(sc**2,weights=m)
            beta=np.average(sc*yc,weights=m)/v if v>0 else 0
            mh=np.bincount(b,weights=m); ph=np.bincount(b,weights=m*y)/mh
            fpc=(1/n-1/M)*M/(M-1)
            truth_var=[fpc*np.average(t*t,weights=m) for t in (yc,yc-beta*sc,y-ph[b])]
            diagnostics.append(dict(cell=cell,n=n,oracle_beta=beta,pop_var_wald=truth_var[0],pop_var_scalar=truth_var[1],
                                    pop_var_post_first_order=truth_var[2],emp_var_wald=z[:,5].var(ddof=1),emp_var_greg=z[:,7].var(ddof=1),
                                    emp_var_post_complete=z[~fl[:,8],8].var(ddof=1),
                                    bias_greg=z[:,7].mean()-truth,bias_post_complete=z[~fl[:,8],8].mean()-truth,
                                    empty_bin_draws=int((N==0).any(1).sum()),rare_bin_draws=int((N<2).any(1).sum()),
                                    bin_M=';'.join(map(str,mh.astype(int))),bin_p=';'.join(map(str,ph))))
    initial=json.loads((src/'expected.json').read_text())
    assert initial['expected']==[{k:v for k,v in a.items() if k!='disposition'} for a in planned]
    for name,rows in [('summary',results),('contrasts',contrasts),('diagnostics',diagnostics),('terminal',ledger),('endpoints',endpoints)]:
        write_csv(out/(name+'.csv'),rows)
    write_json(out/'expected.json',dict(fingerprint=digest,cells=planned))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--runs',default='runs'); p.add_argument('--out',default='results'); a=p.parse_args(); reduce(a.runs,a.out)
