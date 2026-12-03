import pickle; from pol import *
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
cache=pickle.load(open('cache.pkl','rb'))
for d in ['adult','compas','law_school']:
    r=[]
    for s in range(4):
        c=cache[(d,s)]
        f=lambda p,X,g: np.column_stack([p[:,1],X,g])
        corr=(c['cp'].argmax(1)==c['cy']).astype(int)
        m=HistGradientBoostingClassifier(max_depth=3,learning_rate=0.05,max_iter=100,l2_regularization=10,min_samples_leaf=40,random_state=0).fit(f(c['cp'],c['cX'],c['cg']),corr)
        tc=(c['tp'].argmax(1)==c['ty']).astype(int)
        r.append((roc_auc_score(tc,c['tp'].max(1)),roc_auc_score(tc,m.predict_proba(f(c['tp'],c['tX'],c['tg']))[:,1])))
    print(d,np.mean(r,0))
