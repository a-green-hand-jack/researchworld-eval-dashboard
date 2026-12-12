import sys, pickle, numpy as np, importlib
sys.path.insert(0,'/workspace/scikit-learn')
import custom_selective as cs
from custom_selective import *
cache=pickle.load(open('/workspace/scratch/cache.pkl','rb'))

class Conf:
    def __init__(s,target_coverage=.8,random_state=0): s.tc=target_coverage
    def fit(s,p,y,g,X=None):
        s.t=np.quantile(p.max(1),1-s.tc); return s
    def acceptance_score(s,p,g,X=None): return p.max(1)
    def predict_accept(s,p,g,X=None): return p.max(1)>=s.t
class Conformal(Conf):
    def fit(s,p,y,g,X=None):
        nc=1-p.max(1); n=len(nc); a=1-s.tc
        r=int(np.clip(int(np.ceil((n+1)*(1-a)))-1,0,n-1)); s.t=1-np.sort(nc)[r]; return s
class Learned(Conf):
    def fit(s,p,y,g,X=None):
        f=cs._confidence_features(p,g,X); c=(p.argmax(1)==y).astype(int)
        s.m=Pipeline([("scale",StandardScaler()),("clf",LogisticRegression(max_iter=1000,class_weight="balanced",random_state=0))]); s.m.fit(f,c)
        s.t=np.quantile(s.m.predict_proba(f)[:,1],1-s.tc); return s
    def acceptance_score(s,p,g,X=None): return s.m.predict_proba(cs._confidence_features(p,g,X))[:,1]
    def predict_accept(s,p,g,X=None): return s.acceptance_score(p,g,X)>=s.t
class Group(Conf):
    def fit(s,p,y,g,X=None):
        sc=p.max(1); q=1-s.tc; s.t=np.quantile(sc,q); s.gt={int(k):np.quantile(sc[g==k],q) for k in np.unique(g)}; return s
    def predict_accept(s,p,g,X=None):
        return p.max(1)>=np.array([s.gt.get(int(k),s.t) for k in g])

def run(cls,ds,seed,tc=0.8):
    d=cache[(ds,seed)]
    pol=cls(target_coverage=tc,random_state=seed).fit(d['cp'],d['cy'],d['cg'],X=d['cX'])
    acc=pol.predict_accept(d['tp'],d['tg'],X=d['tX']); sc=pol.acceptance_score(d['tp'],d['tg'],X=d['tX'])
    m=cs._selective_metrics(d['ty'],d['tp'].argmax(1),acc,sc,d['tg'])
    return m
KEYS=['selective_risk_at80','coverage_at80','worst_group_selective_risk','deferral_rate_gap','auroc']
def table(classes,seeds=range(10),dss=('adult','compas','law_school'),tc=0.8):
    res={}
    for name,cls in classes.items():
        for ds in dss:
            ms=[run(cls,ds,s,tc) for s in seeds]
            res[(name,ds)]={k:(np.mean([m[k] for m in ms]),np.std([m[k] for m in ms])) for k in KEYS}
    print(f"{'method':14s}{'ds':11s}"+''.join(f"{k[:14]:>16s}" for k in KEYS))
    for (n,ds),r in res.items():
        print(f"{n:14s}{ds:11s}"+''.join(f"{r[k][0]:10.4f}±{r[k][1]:.3f}" for k in KEYS))
    print('MEAN')
    for name in classes:
        print(f"{name:14s}{'':11s}"+''.join(f"{np.mean([res[(name,ds)][k][0] for ds in dss]):16.4f}" for k in KEYS))
    return res
if __name__=='__main__':
    table(dict(conf=Conf,conformal=Conformal,learned=Learned,group=Group))
