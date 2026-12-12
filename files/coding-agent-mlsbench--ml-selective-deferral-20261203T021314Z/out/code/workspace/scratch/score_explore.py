from evalh import *
from sklearn.ensemble import HistGradientBoostingClassifier as HGB
from sklearn.metrics import roc_auc_score
def lg(p): p=np.clip(p[:,1],1e-4,1-1e-4); return np.log(p/(1-p))
def feats(p,g,X,ng,kind):
    z=lg(p); a=np.abs(z)
    G=np.eye(ng)[g]
    if kind=='abs': return a[:,None]
    if kind=='abs_g': return np.column_stack([a,G,G*a[:,None]])
    if kind=='z_g': return np.column_stack([a,z,G,G*a[:,None],G*z[:,None]])
    if kind=='z_g_sq': return np.column_stack([a,a**2,z,G,G*a[:,None],G*z[:,None]])
def mk(kind,C=1.0):
    class S(Conf):
        def fit(s,p,y,g,X=None):
            s.ng=int(max(g.max(),12))+1
            F=feats(p,g,X,s.ng,kind); c=(p.argmax(1)==y).astype(int)
            s.m=Pipeline([("sc",StandardScaler()),("lr",LogisticRegression(C=C,max_iter=2000))]).fit(F,c); return s
        def acceptance_score(s,p,g,X=None): return s.m.predict_proba(feats(p,g,X,s.ng,kind))[:,1]
        def predict_accept(s,p,g,X=None): return s.acceptance_score(p,g,X)>=np.quantile(s.acceptance_score(s.cp,s.cg),1-s.tc) if False else None
    return S
def auc_only(fn):
    out={}
    for ds in ('adult','compas','law_school'):
        r=[]
        for seed in range(10):
            d=cache[(ds,seed)]
            sc=fn(d); r.append(roc_auc_score(d['tp'].argmax(1)==d['ty'],sc))
        out[ds]=np.mean(r)
    return out
def base(d): return d['tp'].max(1)
def lrscore(kind,C):
    def f(d):
        ng=12; Fc=feats(d['cp'],d['cg'],d['cX'],ng,kind); c=(d['cp'].argmax(1)==d['cy'])
        m=Pipeline([("sc",StandardScaler()),("lr",LogisticRegression(C=C,max_iter=3000))]).fit(Fc,c)
        return m.predict_proba(feats(d['tp'],d['tg'],d['tX'],ng,kind))[:,1]
    return f
def hgb(useX,**kw):
    def f(d):
        def F(p,g,X):
            cols=[lg(p),g]
            if useX: return np.column_stack(cols+[X])
            return np.column_stack(cols)
        c=(d['cp'].argmax(1)==d['cy'])
        m=HGB(categorical_features=[1],random_state=0,**kw).fit(F(d['cp'],d['cg'],d['cX']),c)
        return m.predict_proba(F(d['tp'],d['tg'],d['tX']))[:,1]
    return f
print('base',auc_only(base))
for kind in ['abs','abs_g','z_g','z_g_sq']:
    for C in [0.1,1.0]:
        print(kind,C,auc_only(lrscore(kind,C)))
print('hgb noX',auc_only(hgb(False,max_depth=3,learning_rate=0.05,max_iter=100)))
print('hgb X',auc_only(hgb(True,max_depth=3,learning_rate=0.05,max_iter=100)))
