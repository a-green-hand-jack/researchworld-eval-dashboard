import pickle; from pol import *
from scipy.optimize import brentq
cache=pickle.load(open('cache.pkl','rb'))
class Band(Conf):
    def __init__(s,target_coverage=.8,random_state=0,w=.08,k=0.0):
        s.t=target_coverage; s.w=w; s.k=k
    def fit(s,p,y,g,X=None):
        sc=p.max(1); s.th=q(sc,s.t); gs=np.unique(g); n=len(sc)
        pi=np.array([(g==k).mean() for k in gs]); a=np.array([(sc[g==k]>=s.th).mean() for k in gs])
        if s.w is None: s.gt={}; return s
        f=lambda m: (pi*np.clip(a,m-s.w/2,m+s.w/2)).sum()-s.t
        m=brentq(f,-1,2); ap=np.clip(a,m-s.w/2,m+s.w/2)
        s.gt={}
        for k,a_k in zip(gs,ap):
            m_k=g==k; nk=m_k.sum(); tg=q(sc[m_k],a_k); wgt=nk/(nk+s.k)
            s.gt[int(k)]=wgt*tg+(1-wgt)*s.th
        return s
    def predict_accept(s,p,g,X=None):
        th=np.array([s.gt.get(int(k),s.th) for k in g]); return p.max(1)>=th
if __name__=='__main__':
    show('conf',evaluate(cache,Conf)); show('group',evaluate(cache,Group))
    for w in [0.04,0.08,0.12,0.2]:
        for k in [0,30]:
            show(f'band w{w} k{k}',evaluate(cache,Band,w=w,k=k))
