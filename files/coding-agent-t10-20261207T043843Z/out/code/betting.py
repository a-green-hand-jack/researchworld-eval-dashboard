"""Authorized PPI Proposition E.3 betting comparator on the exact locked audit sets."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse, json, hashlib, os, time
import numpy as np
from experiment import CELLS, SYN, frame, sha, ROOT, WINE_SHA
from reduce import summary_flags, ratio, write_csv, write_json
from scipy.stats import norm


def endpoint(z,M,up):
    n=z.shape[1]; t=np.arange(1,n+1); part=np.cumsum(z,axis=1)
    part2=np.cumsum(z*z,axis=1); prefix=np.column_stack((np.zeros(len(z)),part[:,:-1]))
    prefix2=np.column_stack((np.zeros(len(z)),part2[:,:-1])); mu=(prefix+.5)/t
    var=(.25+prefix2-2*mu*prefix+(t-1)*mu**2)/t
    lam=np.sqrt(2*np.log(40)/(n*var)); total=part[:,-1]
    lo=total/M; hi=(M-n+total)/M
    cutoff=np.log(40)
    # Both one-sided processes are monotone in m; final feasibility implies 0<=u<=1.
    for _ in range(22):
        mid=(lo+hi)*.5
        u=np.clip((M*mid[:,None]-prefix)/(M-t+1),0.,1.)
        if up:
            h=np.minimum(lam,.5/np.maximum(1-u,1e-300))
            reject=np.max(np.cumsum(np.log1p(h*(u-z)),axis=1),axis=1)>=cutoff
            lo=np.where(reject,lo,mid); hi=np.where(reject,mid,hi)
        else:
            h=np.minimum(lam,.5/np.maximum(u,1e-300))
            reject=np.max(np.cumsum(np.log1p(h*(z-u)),axis=1),axis=1)>=cutoff
            lo=np.where(reject,mid,lo); hi=np.where(reject,hi,mid)
    return hi if up else lo


def job(arg):
    f,n,runs,out,fp=arg; t=time.perf_counter(); cell=f'{f}-{n}'
    src=runs/f'{cell}.npz'
    with np.load(src) as q: nh,xh,M,K,ns,R=(q[k] for k in ('nh','xh','M','K','seed','reps'))
    s,y,b,_,m=frame(f,runs/'wine_frame.npz'); assert m.sum()==M and m@y==K
    sf=(m@s)/M; assert np.all((s>=0)&(s<=1)); a=-s.max(); L=1-s.min()-a; rr=(y-s-a)/L
    j=CELLS.index((f,n)); rng=np.random.default_rng(np.random.SeedSequence([int(ns),j])); order=np.random.default_rng(np.random.SeedSequence([int(ns),j,87615])); zz=np.empty((R,n))
    for i in range(R):
        if f in SYN:
            sample=rng.multivariate_hypergeometric(m,n); ii=np.repeat(np.arange(len(m)),sample)
        else: ii=rng.choice(M,n,replace=False)
        assert np.array_equal(np.bincount(b[ii],minlength=nh.shape[1]),nh[i])
        assert np.array_equal(np.bincount(b[ii],weights=y[ii],minlength=xh.shape[1]),xh[i])
        zz[i]=rr[order.permutation(ii)]
    ab=[]
    for k in range(0,R,384):
        z=zz[k:k+384]; ab.append(np.column_stack((endpoint(z,M,False),endpoint(z,M,True))))
    ab=np.concatenate(ab)*L+a+sf; x=xh.sum(1); logical=np.column_stack((x/M,(M-n+x)/M))
    bad=ab[:,0]>ab[:,1]; ab[bad]=logical[bad]; ab=np.clip(ab,logical[:,0,None],logical[:,1,None]); assert np.isfinite(ab).all()
    dest=out/f'{cell}.npz'; tmp=dest.with_suffix('.tmp.npz')
    np.savez_compressed(tmp,intervals=ab,flags=bad,parent=sha(src),fingerprint=fp,M=M,K=K)
    os.replace(tmp,dest)
    return dict(cell=cell,wall=time.perf_counter()-t,file=dest.name,sha=sha(dest))


def merge(runs,out,results):
    base=json.loads((out/'metadata.json').read_text()); fp=base.pop('fingerprint'); assert hashlib.sha256(json.dumps(base,sort_keys=True).encode()).hexdigest()==fp
    assert base['producer']==sha(ROOT/'betting.py') and base['amendment']==sha(ROOT/'AMENDMENTS.md') and base['original_run']==sha(runs/'identity.json')
    recs=json.loads((out/'receipts.json').read_text()); assert len(recs)==len(CELLS); assert {r['cell'] for r in recs}=={f'{f}-{n}' for f,n in CELLS}
    lookup={r['cell']:r for r in recs}; stats=[]; pairs=[]; terms=[]; plan=[]
    for f,n in CELLS:
        c=f'{f}-{n}'; path=out/f'{c}.npz'; assert lookup[c]['sha']==sha(path)
        with np.load(path) as b,np.load(runs/f'{c}.npz') as d:
            assert str(b['parent'])==sha(runs/f'{c}.npz') and str(b['fingerprint'])==fp
            M,K,R=(int(d[k]) for k in ('M','K','reps')); a=b['intervals']; flags=b['flags']; base_a=d['intervals'][:,4,:]
            assert a.shape==(R,2) and np.isfinite(a).all() and (a[:,1]>=a[:,0]).all() and flags.shape==(R,)
            w=np.diff(a).ravel(); cover=(a[:,0]<=K/M)&(K/M<=a[:,1]); p,l,h=summary_flags(cover)
            stats.append(dict(cell=c,frame=f,n=n,M=M,K=K,method='bet',reps=R,covered=int(cover.sum()),cov=p,covlo=l,covhi=h,width=w.mean(),
                              width_se=w.std(ddof=1)/np.sqrt(R),fallbacks=int(flags.sum()),zero_width=int((w==0).sum())))
            t=np.diff(base_a).ravel(); g,se=ratio(t,w); cv=((base_a[:,0]<=K/M)&(K/M<=base_a[:,1])).mean(); u=norm.isf(.025)*se
            pairs.append(dict(cell=c,frame=f,n=n,candidate='fisher4',reference='bet',reps=R,saving=g,lo=g-u,hi=g+u,lo97='',hi97='',diff=(w-t).mean(),diff_se=(w-t).std(ddof=1)/np.sqrt(R),cover_diff=cv-p))
            key=dict(panel=f,case=c,method='bet',config='late',seed=str(int(d['seed'])))
            plan.append(dict(**key,disposition='run')); terms.append(dict(**key,fingerprint=fp,status='ok',value=str(w.mean()),reason=''))
    write_csv(results/'bet_summary.csv',stats); write_csv(results/'bet_contrasts.csv',pairs); write_csv(results/'bet_terminal.csv',terms)
    write_json(results/'bet_expected.json',dict(fingerprint=fp,cells=plan))


def main():
    p=argparse.ArgumentParser(); p.add_argument('--runs',default='runs',type=Path); p.add_argument('--out',default='bet_runs',type=Path); p.add_argument('--results',default='results',type=Path); p.add_argument('--workers',default=3,type=int); p.add_argument('--merge-only',action='store_true'); a=p.parse_args()
    if not a.merge_only:
        a.out.mkdir(exist_ok=True); assert not list(a.out.iterdir());
        md=dict(producer=sha(ROOT/'betting.py'),amendment=sha(ROOT/'AMENDMENTS.md'),original_run=sha(a.runs/'identity.json'))
        fp=hashlib.sha256(json.dumps(md,sort_keys=True).encode()).hexdigest(); write_json(a.out/'metadata.json',dict(**md,fingerprint=fp))
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            rs=[]
            for r in pool.map(job,[(f,n,a.runs,a.out,fp) for f,n in CELLS]): print(json.dumps(r),flush=True); rs.append(r)
        write_json(a.out/'receipts.json',rs)
    merge(a.runs,a.out,a.results)

if __name__=='__main__': main()
