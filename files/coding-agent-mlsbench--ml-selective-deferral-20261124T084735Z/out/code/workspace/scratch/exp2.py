from harness import *
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score
def zf(p):
    mp=np.clip(p.max(1),1e-6,1-1e-6); return np.log(mp/(1-mp))
for ds in ['adult','compas','law_school']:
  res={}
  for s in [0,1,2]:
    d=get(ds,s); c=(d['cp'].argmax(1)==d['cy']).astype(int); ct=(d['tp'].argmax(1)==d['ty']).astype(int)
    def F(p,X): return np.column_stack([zf(p),p[:,1],X])
    sc=StandardScaler().fit(F(d['cp'],d['cX']))
    A=sc.transform(F(d['cp'],d['cX'])); B=sc.transform(F(d['tp'],d['tX']))
    res.setdefault('base',[]).append(roc_auc_score(ct,zf(d['tp'])))
    for C in [0.003,0.03]:
        m=LogisticRegression(C=C,max_iter=3000).fit(A,c); res.setdefault(f'lr{C}',[]).append(roc_auc_score(ct,m.decision_function(B)))
    for ne,md in [(50,2),(100,3)]:
        m=GradientBoostingClassifier(n_estimators=ne,max_depth=md,learning_rate=0.05,subsample=0.8,random_state=0).fit(A,c)
        res.setdefault(f'gb{ne}_{md}',[]).append(roc_auc_score(ct,m.decision_function(B)))
  print(ds,{k:round(np.mean(v),4) for k,v in res.items()})
