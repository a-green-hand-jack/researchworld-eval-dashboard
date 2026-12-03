from harness import *
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
def feats(p,g,G,mode):
    mp=np.clip(p.max(1),1e-6,1-1e-6); z=np.log(mp/(1-mp)); p1=np.clip(p[:,1],1e-6,1-1e-6); z1=np.log(p1/(1-p1))
    oh=(g[:,None]==np.arange(G)[None,:]).astype(float)
    F=[z[:,None]]
    if 'p1' in mode: F.append(np.abs(z1)[:,None]*0+ z1[:,None]); 
    if 'g' in mode: F.append(oh)
    if 'gz' in mode: F.append(oh*z[:,None])
    return np.hstack(F)
for ds in ['adult','compas','law_school']:
    for mode in ['z','z+g','z+p1','z+p1+g','z+g+gz','z+p1+g+gz']:
      for C in [0.1,1,10]:
        a=[]
        for s in [0,1,2,3,4,42]:
            d=get(ds,s); G=max(d['cg'].max(),d['tg'].max())+1
            f=lambda p,g: feats(p,g,G,mode)
            c=(d['cp'].argmax(1)==d['cy']).astype(int)
            m=LogisticRegression(C=C,max_iter=2000).fit(f(d['cp'],d['cg']),c)
            sc=m.decision_function(f(d['tp'],d['tg']))
            a.append(roc_auc_score((d['tp'].argmax(1)==d['ty']).astype(int),sc))
        print(ds,mode,C,np.mean(a).round(4))
