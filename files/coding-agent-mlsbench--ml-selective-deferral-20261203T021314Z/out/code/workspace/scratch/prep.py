import sys, pickle, numpy as np
sys.path.insert(0,'/workspace/scikit-learn')
import custom_selective as cs
from sklearn.model_selection import train_test_split
out={}
for ds in cs.BENCHMARKS:
    X,raw_y,g,reg=cs.BENCHMARKS[ds].load_raw()
    for seed in range(10):
        idx=np.arange(len(X))
        strat=cs._quantile_bins(raw_y,5) if reg else raw_y.astype(int)
        tr,te=train_test_split(idx,test_size=0.2,random_state=seed,stratify=strat)
        y,_=cs._make_binary_targets(raw_y,tr,reg)
        g=np.asarray(g,dtype=int)
        sp=cs._split_dataset(tr,te,y,g,seed)
        m=cs._build_base_model(seed); m.fit(X[sp['fit_idx']],y[sp['fit_idx']])
        c,t=sp['cal_idx'],sp['test_idx']
        out[(ds,seed)]=dict(cp=m.predict_proba(X[c]),cy=y[c],cg=g[c],cX=X[c],tp=m.predict_proba(X[t]),ty=y[t],tg=g[t],tX=X[t])
    print(ds,len(X),np.bincount(g),flush=True)
pickle.dump(out,open('cache.pkl','wb'))
