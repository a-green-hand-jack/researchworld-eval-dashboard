from evalh import *
def mkpol(lam=1.0,k=0.0,smooth=0):
    class P:
        def __init__(s,target_coverage=.8,random_state=0): s.tc=target_coverage
        def fit(s,p,y,g,X=None):
            sc=p.max(1); s.t=np.quantile(sc,1-s.tc); s.ids=np.unique(g)
            dconf=np.array([np.mean(sc[g==k_]<s.t) for k_ in s.ids]); n=np.array([np.sum(g==k_) for k_ in s.ids])
            w=lam*n/(n+k); d0=(1-w)*dconf+w*(1-s.tc)
            def thr(delta):
                return np.array([np.quantile(sc[g==k_],np.clip(d0[i]+delta,0,1)) for i,k_ in enumerate(s.ids)])
            def cov(delta):
                th=thr(delta); tt=dict(zip(s.ids,th)); return np.mean(sc>=np.array([tt[k_] for k_ in g]))
            lo,hi=-0.5,0.5
            for _ in range(30):
                mid=(lo+hi)/2
                if cov(mid)>s.tc: lo=mid
                else: hi=mid
            s.gt=dict(zip(s.ids,thr(lo))); return s
        def acceptance_score(s,p,g,X=None): return p.max(1)
        def predict_accept(s,p,g,X=None): return p.max(1)>=np.array([s.gt.get(int(k_),s.t) for k_ in g])
    return P
if __name__=='__main__':
    cl=dict(conf=Conf,group=Group)
    for lam in [0.5,1.0]:
        for k in [0,30,100]:
            cl[f'l{lam}k{k}']=mkpol(lam,k)
    table(cl)
