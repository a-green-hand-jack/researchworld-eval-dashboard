from harness import *
import itertools
class P:
    delta=0.1; minn=20; center=None
    def __init__(self,target_coverage=0.8,random_state=0): self.tc=target_coverage
    def acceptance_score(self,probs,g,X=None): return np.max(probs,1)
    def fit(self,probs,y,g,X=None):
        s=self.acceptance_score(probs,g); N=len(s); q=1-self.tc
        ids=[int(k) for k in np.unique(g)]
        sg={k:np.sort(s[g==k]) for k in ids}; ids=[k for k in ids if len(sg[k])>=self.minn]
        small=~np.isin(g,ids)
        self.t0=float(np.quantile(s,q)); self.gt={}
        if self.delta>=1: self.gt={}; return self
        n=np.array([len(sg[k]) for k in ids],float); ns=small.sum()
        c0=q if self.center is None else self.center; lo,hi=max(0,c0-self.delta/2),min(1,c0+self.delta/2)
        def rates(t): return np.clip(np.array([np.searchsorted(sg[k],t,'left')/len(sg[k]) for k in ids]),lo,hi)
        def tot(t):
            small_def=(s[small]<t).sum() if ns else 0
            return ((rates(t)*n).sum()+small_def)/N
        a,b=s.min()-1e-9,s.max()+1e-9
        for _ in range(60):
            m=(a+b)/2
            if tot(m)<q: a=m
            else: b=m
        t=(a+b)/2; self.t0=float(t); r=rates(t)
        self.gt={k:float(np.quantile(sg[k],ri)) for k,ri in zip(ids,r)}; self.rates={k:float(ri) for k,ri in zip(ids,r)}
        return self
    def predict_accept(self,probs,g,X=None):
        s=self.acceptance_score(probs,g); t=np.array([self.gt.get(int(k),self.t0) for k in g]); return s>=t
if __name__=='__main__':
    print('fields: risk/worst/gap/auroc/cov')
    for dl in [0.0,0.05,0.1,0.15,0.2,0.3,1.0]:
        P.delta=dl
        r=evaluate(P)
        print('delta',dl,' '.join(f"{ds[:3]}:" + '/'.join(f"{v:.3f}" for v in r[ds].mean(0)) for ds in r))
