"""Frozen cell roster, provenance, paired finite-frame sampling and CI evaluation."""
import argparse, csv, hashlib, io, json, os, platform, time, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingClassifier
from exact import lower, project, rectifier

ROOT=Path(__file__).resolve().parent
WINE_SHA='3ed56667f4b828242bd732d7d1dd7f2861e54432239d7fa63877014cbb0304d4'
SYN=('flat','bend20','bend40','bend495','affine','rare')
REAL=('wine','red','white')
CELLS=[(f,n) for f in SYN+REAL for n in ((64,256,1024) if f in SYN else (64,256,512))]
METHODS=('hg','fpfn','fisher2','sidak4','fisher4','wald','fixed','greg','post')
Z=norm.isf(.025)

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def synthetic(f):
    s=np.array([.125,.375,.625,.875]); m=np.full(4,1024)
    if f in SYN[:4]: p=.5+np.array([-1,1,1,-1])*dict(zip(SYN[:4],[0,.2,.4,.495]))[f]
    elif f=='affine': p=s
    else: m=np.array([2867,819,328,82]); p=[.015,.02,.10,.98]
    k=np.rint(m*p).astype(int)
    return s,m,k

def freeze_wine(out):
    path=ROOT/'data/winequality.zip'
    if sha(path)!=WINE_SHA: raise ValueError('Wine download checksum mismatch')
    chunks=[]
    stream=np.random.default_rng(50483)
    with zipfile.ZipFile(path) as z:
        for c,name in enumerate(('red','white')):
            with z.open(f'winequality-{name}.csv') as fr:
                a=np.loadtxt(fr, delimiter=';',skiprows=1)
            train=np.zeros(len(a),bool); train[stream.permutation(len(a))[:len(a)//3]]=True
            chunks.append((np.column_stack((a[:,:-1],np.full(len(a),c))),a[:,-1]>=6,train))
    x,y,t=[np.concatenate(i) for i in zip(*chunks)]
    model=HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=15,min_samples_leaf=20,
                                         learning_rate=.08,l2_regularization=1.,early_stopping=False,
                                         random_state=50483)
    model.fit(x[t],y[t]); s=model.predict_proba(x[~t])[:,1]
    out.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(out/'wine_frame.npz',s=s,y=y[~t],color=x[~t,-1],ids=np.flatnonzero(~t))
    # These roles are the fixed predictor split, not the within-frame audit.
    with (out/'wine_membership.csv').open('w',newline='') as fs:
        w=csv.writer(fs); w.writerow(['fold','role','row_id','group_id']);
        for i,b in enumerate(t): w.writerow(['wine','train' if b else 'test',i,i])


def frame(f, wine):
    if f in SYN:
        s,m,k=synthetic(f)
        y=np.tile([0,1],4); bins=np.repeat(np.arange(4),2)
        return np.repeat(s,2),y,bins,np.repeat([0,1],4),np.column_stack((m-k,k)).ravel()
    with np.load(wine) as d:
        mask=np.ones(len(d['s']),bool) if f=='wine' else d['color']==(f=='white')
        s,y=d['s'][mask],d['y'][mask].astype(int)
    q=np.quantile(s,[.25,.5,.75]); b=np.searchsorted(np.unique(q),s,side='left')
    b=np.unique(b,return_inverse=True)[1]
    return s,y,b,(s>q[1]).astype(int),np.ones(len(s),int)


def put_wald(center, variance):
    r=Z*np.sqrt(max(0.,variance)); return center-r,center+r


def run_cell(task):
    cell,reps,ns,out,fingerprint=task; f,n=cell
    s,y,b,b2,micro=frame(f,out/'wine_frame.npz')
    M=micro.sum(); K=micro@y; sf=micro@s/M; pred=s>=.5
    mp=micro@pred; m=np.bincount(b,weights=micro).astype(int); m2=np.bincount(b2,weights=micro).astype(int)
    kh=np.bincount(b,weights=micro*y).astype(int)
    rng=np.random.default_rng(np.random.SeedSequence([ns,CELLS.index(cell)])); start=time.perf_counter()
    ab=np.empty((reps,len(METHODS),2)); flags=np.zeros((reps,len(METHODS)),bool)
    centers=np.full((reps,len(METHODS)),np.nan); N_h=np.empty((reps,len(m)),np.int16); X_h=np.empty_like(N_h)
    fpc=(1/n-1/M); mu=K/M
    for j in range(reps):
        if f in SYN:
            a=rng.multivariate_hypergeometric(micro,n)
            sl,yl,bl,b2l,pl=s,y,b,b2,pred
        else:
            i=rng.choice(M,n,replace=False); sl,yl,bl,b2l,pl=(v[i] for v in (s,y,b,b2,pred)); a=np.ones(n,int)
        nh=np.bincount(bl,weights=a,minlength=len(m)).astype(int)
        xh=np.bincount(bl,weights=a*yl,minlength=len(m)).astype(int)
        nh2=np.bincount(b2l,weights=a,minlength=len(m2)).astype(int)
        xh2=np.bincount(b2l,weights=a*yl,minlength=len(m2)).astype(int)
        N_h[j],X_h[j]=nh,xh
        x=xh.sum(); fpl=a@(pl*(1-yl)); fnl=a@((~pl)*yl)
        ab[j,0,:]=project(np.array([M]),np.array([n]),np.array([x]))[:2]
        ab[j,1,:]=rectifier(M,n,int(fpl),int(fnl),mp)
        for idx,mm,nn,xx,isf in ((2,m2,nh2,xh2,True),(3,m,nh,xh,False),(4,m,nh,xh,True)):
            lo,hi,flags[j,idx]=project(mm,nn,xx,isf); ab[j,idx,:]=lo,hi
        ab[j,:5,:]/=M
        ylbar=x/n; slbar=a@sl/n
        yc,sc=yl-ylbar,sl-slbar
        ss=a@(sc**2); sy=a@(sc*yc); yy=x*(1-ylbar)
        beta=sy/ss if ss>1e-14 else 0.
        for idx,coef in enumerate((0.,1.,beta),5):
            center=ylbar+coef*(sf-slbar); centers[j,idx]=center
            ab[j,idx,:]=put_wald(center,fpc*(yy-2*coef*sy+coef**2*ss)/(n-1))
        if np.any(nh<2):
            ab[j,8,:]=0.,1.; flags[j,8]=True
        else:
            p=xh/nh; w=m/M; center=w@p; centers[j,8]=center
            v=np.sum(w**2*(1/nh-1/m)*p*(1-p)*nh/(nh-1))
            ab[j,8,:]=put_wald(center,v)
        ab[j]=np.clip(ab[j],x/M,(M-n+x)/M)
    assert np.isfinite(ab).all() and np.all(ab[:,:,1]>=ab[:,:,0])
    fname=out/f'{f}-{n}.npz'; tmp=fname.with_suffix('.tmp.npz')
    np.savez_compressed(tmp,intervals=ab, flags=flags, centers=centers, nh=N_h, xh=X_h,
                       M=M,K=K,nhframe=m,khframe=kh,reps=reps,method=METHODS,fingerprint=fingerprint,
                       field=f, n=n, seed=ns)
    os.replace(tmp,fname)
    return dict(cell=f'{f}-{n}',sec=time.perf_counter()-start,sha256=sha(fname),file=fname.name, M=int(M),K=int(K))


def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',default='runs'); p.add_argument('--smoke',action='store_true'); p.add_argument('--workers',type=int,default=3); args=p.parse_args()
    out=Path(args.out).resolve(); reps,ns=(64,30261207) if args.smoke else (6000,20261207)
    roster=CELLS if not args.smoke else [CELLS[i] for i in [0,11,16,18,23]]
    out.mkdir(parents=True,exist_ok=True)
    keys=[dict(panel=f,case=f'{f}-{n}',method=m,config='v1',seed=str(ns)) for f,n in roster for m in METHODS]
    expected={'schema_version':1,'expected':keys}; (out/'expected.json').write_text(json.dumps(expected,indent=2))
    if any(f.suffix=='.npz' for f in out.iterdir()): raise ValueError('use an empty run directory (existing shards untouched)')
    freeze_wine(out)
    versions={k:__import__(mod).__version__ for k,mod in [('numpy','numpy'),('scipy','scipy'),('scikit-learn','sklearn')]}
    identity={'sources':{f:sha(ROOT/f) for f in ('experiment.py','exact.py','PROTOCOL.md')},'wine_input':WINE_SHA,
              'wine_frame':sha(out/'wine_frame.npz'),'seed':ns,'reps':reps,'python':platform.python_version(),**versions}
    fingerprint=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
    (out/'identity.json').write_text(json.dumps(dict(identity,fingerprint=fingerprint),indent=2)+'\n')
    tasks=[(cell,reps,ns,out,fingerprint) for cell in roster]; receipts=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for r in pool.map(run_cell,tasks): print(json.dumps(r),flush=True); receipts.append(r)
    (out/'receipts.json').write_text(json.dumps(receipts,indent=2)+'\n')

if __name__=='__main__': main()
