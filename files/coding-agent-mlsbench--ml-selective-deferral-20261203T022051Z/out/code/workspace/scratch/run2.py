import pickle; from pol import *
from sklearn.model_selection import StratifiedKFold
cache=pickle.load(open('cache.pkl','rb'))
def feats(p,g,gs,mode):
    conf=np.clip(p.max(1),1e-6,1-1e-6); l=np.log(conf/(1-conf)); pc=(p.argmax(1)==1).astype(float)
    cols=[l,pc,l*pc]
    if mode>=1:
        G=np.stack([(g==k).astype(float) for k in gs],1)
        cols+= [G, G*l[:,None]]
        if mode>=2: cols+=[G*pc[:,None]]
    return np.column_stack([c if c.ndim==2 else c[:,None] for c in cols])
class Cal(Conf):
    def __init__(s,target_coverage=.8,random_state=0,mode=1,C=1.0,groupwise=False,shrink=None):
        s.t=target_coverage; s.mode=mode; s.C=C; s.gw=groupwise
    def fit(s,p,y,g,X=None):
        s.gs=np.unique(g); f=feats(p,g,s.gs,s.mode); c=(p.argmax(1)==y).astype(int)
        s.m=Pipeline([('s',StandardScaler()),('c',LogisticRegression(C=s.C,max_iter=2000))]).fit(f,c)
        sc=s.acceptance_score(p,g,X); s.th=q(sc,s.t); s.gt={int(k):q(sc[g==k],s.t) for k in s.gs}; return s
    def acceptance_score(s,p,g,X=None): return s.m.predict_proba(feats(p,g,s.gs,s.mode))[:,1]
    def predict_accept(s,p,g,X=None):
        sc=s.acceptance_score(p,g,X)
        if not s.gw: return sc>=s.th
        th=np.array([s.gt.get(int(k),s.th) for k in g]); return sc>=th
if __name__=='__main__':
    for mode in [0,1,2]:
      for C in [0.01,0.1,1]:
        for gw in [False,True]:
            show(f"cal m{mode} C{C} g{int(gw)}",evaluate(cache,Cal,mode=mode,C=C,groupwise=gw))
