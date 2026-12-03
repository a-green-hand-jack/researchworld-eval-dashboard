from harness import *
from exp4 import P as Band
class A(Band):
    grid=[0.0,0.05,0.1,0.15,0.2,0.3,1.0]; eps=0.002; epsw=0.005; nw=100
    def _exp_metrics(self,p,s,g):
        acc=self._acc(s,g); e=1-s
        r=e[acc].mean(); w=max([e[acc&(g==k)].mean() for k in np.unique(g) if (g==k).sum()>=self.nw and (acc&(g==k)).any()])
        return r,w
    def _acc(self,s,g):
        t=np.array([self.gt.get(int(k),self.t0) for k in g]); return s>=t
    def fit(self,probs,y,g,X=None):
        s=self.acceptance_score(probs,g); ref=None; chosen=None
        for dl in sorted(self.grid,reverse=True):
            self.delta=dl; Band.fit(self,probs,y,g,X); r,w=self._exp_metrics(probs,s,g)
            if dl==1.0 or dl>=1: ref=(r,w); chosen=dl; continue
            if r<=ref[0]+self.eps and w<=ref[1]+self.epsw: chosen=dl
            else: break
        self.delta=chosen; self.chosen_=chosen; Band.fit(self,probs,y,g,X); return self
if __name__=='__main__':
    for eps,epsw in [(0.001,0.003),(0.002,0.005),(0.003,0.008),(0.005,0.01)]:
        A.eps=eps;A.epsw=epsw
        r=evaluate(A)
        print('eps',eps,epsw,' '.join(f"{ds[:3]}:" + '/'.join(f"{v:.3f}" for v in r[ds].mean(0)) for ds in r))
