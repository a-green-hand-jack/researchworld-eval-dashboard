from pol1 import *
def mkpol2(lam,k,cap=1.0):
    # w_g = 1-(1-lam)*n/(n+k): tiny groups fully equalized, big groups blended with weight lam
    class P(mkpol(0,0)):
        def fit(s,p,y,g,X=None):
            sc=p.max(1); s.t=np.quantile(sc,1-s.tc); s.ids=np.unique(g)
            dconf=np.array([np.mean(sc[g==k_]<s.t) for k_ in s.ids]); n=np.array([np.sum(g==k_) for k_ in s.ids])
            w=1-(1-lam)*n/(n+k); d0=(1-w)*dconf+w*(1-s.tc)
            def thr(delta): return np.array([np.quantile(sc[g==k_],np.clip(d0[i]+delta,0,1)) for i,k_ in enumerate(s.ids)])
            def cov(delta):
                tt=dict(zip(s.ids,thr(delta))); return np.mean(sc>=np.array([tt[k_] for k_ in g]))
            lo,hi=-0.5,0.5
            for _ in range(30):
                mid=(lo+hi)/2
                if cov(mid)>s.tc: lo=mid
                else: hi=mid
            s.gt=dict(zip(s.ids,thr(lo))); return s
    return P
if __name__=='__main__':
    cl=dict(conf=Conf,group=Group)
    for lam in [0,0.25,0.5]:
        for k in [100,300,1000]:
            cl[f'l{lam}k{k}']=mkpol2(lam,k)
    table(cl)
