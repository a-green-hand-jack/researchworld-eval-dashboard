# Throwaway check by idea-review-repo (not a paper result): ER graph, n=5000, p=0.5, 300 assignments, sigma=0 (no noise),
# linear-in-(1,z,frac) OLS. Compares the measured sd of tau_hat with sqrt(resid_var*L/n) (iid-residual formula).
import numpy as np, scipy.sparse as sp, sys
rng=np.random.default_rng(1)
def er(n,d):
    m=int(n*d/2); i=rng.integers(0,n,m); j=rng.integers(0,n,m); k=i!=j
    A=sp.coo_matrix((np.ones(k.sum()),(i[k],j[k])),shape=(n,n)).tocsr(); A=((A+A.T)>0).astype(float); return A
def run(n,d,case,R=300,p=.5):
    A=er(n,d); deg=np.asarray(A.sum(1)).ravel(); deg[deg==0]=1
    P=sp.diags(1/deg)@A; P2=P@P
    # truth: all treated vs all control
    def Y(z,mode):
        g=P@z; g2=P2@z
        if mode=='lin': return z+g
        if mode=='twohop': return z+g+1.0*g2          # model omits g2 (but g2 also ~ p concentrated) 
        if mode=='conc': return z+2*np.sqrt(g)           # concave
    ones=np.ones(n); tau=(Y(ones,case)-Y(0*ones,case)).mean()
    est=[]; res=[]
    for r in range(R):
        z=(rng.random(n)<p).astype(float); y=Y(z,case); g=P@z
        X=np.c_[np.ones(n),z,g]; b=np.linalg.lstsq(X,y,rcond=None)[0]
        est.append(b[1]+b[2]); res.append((y-X@b).var())
    est=np.array(est); e=est-tau
    dh=1/np.mean(1/deg)
    Lf=(1+dh)/(p*(1-p))
    pred_sd=np.sqrt(np.mean(res)*Lf/n)
    print(f"d={d} {case}: bias={e.mean():.4f} sd={e.std():.4f} rmse={np.sqrt((e**2).mean()):.4f} pred_sd(iid resid)={pred_sd:.4f} resid_var={np.mean(res):.4f} tau={tau:.3f}")
for d in (10,40):
    for c in ('lin','twohop','conc'): run(5000,d,c)
