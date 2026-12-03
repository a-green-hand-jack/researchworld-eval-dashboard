from harness import *
import itertools
class P:
    lam=0.5; k=50.0
    def __init__(self,target_coverage=0.8,random_state=0): self.tc=target_coverage
    def fit(self,probs,y,g,X=None):
        s=np.max(probs,1); self.sa=np.sort(s); self.sg={int(k):np.sort(s[g==k]) for k in np.unique(g)}
        u=self.acceptance_score(probs,g); self.t=float(np.quantile(u,1-self.tc)); return self
    def _ecdf(self,arr,s): return (np.searchsorted(arr,s,side='right')+0.5)/(len(arr)+1)
    def acceptance_score(self,probs,g,X=None):
        s=np.max(probs,1); fa=self._ecdf(self.sa,s); out=np.empty_like(fa)
        for k in np.unique(g):
            m=g==k
            if int(k) in self.sg:
                n=len(self.sg[int(k)]); w=n/(n+self.k); fg=w*self._ecdf(self.sg[int(k)],s[m])+(1-w)*fa[m]
            else: fg=fa[m]
            out[m]=(1-self.lam)*fa[m]+self.lam*fg
        return out
    def predict_accept(self,probs,g,X=None): return self.acceptance_score(probs,g)>=self.t
if __name__=='__main__':
    print('fields: risk/worst/gap/auroc/cov')
    for lam,k in itertools.product([0,0.25,0.5,0.75,1.0],[0,30,100,300]):
        if lam in (0,) and k>0: continue
        P.lam=lam;P.k=k
        r=evaluate(P)
        print('lam',lam,'k',k,' '.join(f"{ds[:3]}:" + '/'.join(f"{v:.3f}" for v in r[ds].mean(0)) for ds in r))
