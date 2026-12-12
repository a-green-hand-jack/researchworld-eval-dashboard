import numpy as np, glob, re, pandas as pd, sys
R='/hutian/raw/runs/'
def agree_matrix(phi, eps=0.1):
    # phi: (n, R, d). returns per-instance mean over ordered pairs of distinct runs
    n,r,d=phi.shape
    a=np.abs(phi)
    jstar=a.argmax(2)             # (n,r) top of run a
    mx=a.max(2)                   # (n,r)
    out=np.zeros(n)
    for i in range(r):
        for k in range(r):
            if i==k: continue
            ja=jstar[:,i]
            pb=phi[np.arange(n),k,:]
            va=phi[np.arange(n),i,ja]
            vb=pb[np.arange(n),ja]
            reg=(mx[:,k]-np.abs(vb))/np.where(mx[:,k]>0,mx[:,k],1)
            ok=(reg<=eps)&(np.sign(va)==np.sign(vb))
            out+=ok
    return out/(r*(r-1))
def load(ds,mod,ex,m,rng):
    d=np.load(f'{R}{ds}__{mod}__{ex}__m{m}__prob__i{rng}.npz')
    return d['phi'], d['inst']
def boot(x,B=2000,seed=0):
    rs=np.random.default_rng(seed); n=len(x)
    idx=rs.integers(0,n,(B,n)); mm=x[idx].mean(1)
    return np.percentile(mm,[2.5,97.5])
if __name__=='__main__':
    c=pd.read_csv('/hutian/paper/analysis/results/cells.csv')
    h=c[(c.table=='headline')&(c.model_class!='calibration')]
    print(len(h))
    bad=0
    rows=[]
    for _,r in h.iterrows():
        ex=r.explainer; ds=r.dataset; mod=r.model; m=int(r.m)
        lim=int(r.N)
        files=sorted(glob.glob(f'{R}{ds}__{mod}__{ex}__m{m}__prob__i*__k0-10.npz'))
        def ok(f):
            a,b=map(int,re.search(r'__i(\d+)-(\d+)__k',f).groups()); return b<=lim
        files=[f for f in files if ok(f)]
        phi=[];inst=[]
        for f in files:
            d=np.load(f); phi.append(d['phi']); inst.append(d['inst'])
        phi=np.concatenate(phi); inst=np.concatenate(inst)
        s=agree_matrix(phi)
        lo,hi=boot(s)
        rows.append((ds,mod,ex,m,len(s),s.mean(),lo,hi,r.N,r.p_agree,r.ci_lo,r.ci_hi,r.verdict))
        if abs(s.mean()-r.p_agree)>1e-9 or len(s)!=r.N: bad+=1; print('MISMATCH',ds,mod,ex,len(s),r.N,s.mean(),r.p_agree)
    df=pd.DataFrame(rows,columns='ds mod ex m N p lo hi Np pp plo phi_ v'.split())
    df.to_csv('/hutian/scripts/headline_recomp.csv',index=False)
    print('bad',bad, 'maxCIdiff', (df.lo-df.plo).abs().max(), (df.hi-df.phi_).abs().max())
    print(df.groupby('ex').agg(n=('p','size'),minp=('p','min'),suff=('lo',lambda x:(x>=0.95).sum())))
    print(df[df.lo<0.95])
