import sys, numpy as np
sys.path.insert(0,'/workspace/scikit-learn')
import custom_selective as cs
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

def q(s,t): return float(np.quantile(s,np.clip(1-t,0,1)))

class Conf:
    def __init__(s,target_coverage=.8,random_state=0): s.t=target_coverage
    def fit(s,p,y,g,X=None): s.th=q(p.max(1),s.t); return s
    def acceptance_score(s,p,g,X=None): return p.max(1)
    def predict_accept(s,p,g,X=None): return s.acceptance_score(p,g,X)>=s.th
class Group(Conf):
    def fit(s,p,y,g,X=None):
        sc=p.max(1); s.th=q(sc,s.t); s.gt={int(k):q(sc[g==k],s.t) for k in np.unique(g)}; return s
    def predict_accept(s,p,g,X=None):
        th=np.array([s.gt.get(int(k),s.th) for k in g]); return s.acceptance_score(p,g,X)>=th
class Learned(Conf):
    def fit(s,p,y,g,X=None):
        f=cs._confidence_features(p,g,X); c=(p.argmax(1)==y).astype(int)
        s.m=Pipeline([('s',StandardScaler()),('c',LogisticRegression(max_iter=1000,class_weight='balanced',random_state=0))]).fit(f,c)
        s.th=q(s.m.predict_proba(f)[:,1],s.t); return s
    def acceptance_score(s,p,g,X=None): return s.m.predict_proba(cs._confidence_features(p,g,X))[:,1]
BASE={'conf':Conf,'group':Group,'learned':Learned}
def evaluate(cache,P,seeds=range(8),**kw):
    res={}
    for d in ['adult','compas','law_school']:
        rows=[]
        for s in seeds:
            c=cache[(d,s)]; pol=P(target_coverage=.8,random_state=s,**kw).fit(c['cp'],c['cy'],c['cg'],X=c['cX'])
            a=pol.predict_accept(c['tp'],c['tg'],X=c['tX']); sc=pol.acceptance_score(c['tp'],c['tg'],X=c['tX'])
            m=cs._selective_metrics(c['ty'],c['tp'].argmax(1),a,sc,c['tg']); rows.append([m[k] for k in ['selective_risk_at80','worst_group_selective_risk','deferral_rate_gap','auroc','coverage_at80']])
        res[d]=np.array(rows)
    return res
def show(name,res):
    print(f"{name:14s}",end='')
    for d,r in res.items(): print(f" | {d[:6]} risk {r[:,0].mean():.4f} wg {r[:,1].mean():.4f} gap {r[:,2].mean():.3f} auc {r[:,3].mean():.4f} cov {r[:,4].mean():.3f}",end='')
    print()
