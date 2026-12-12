import sys, pickle, numpy as np
sys.path.insert(0,'/workspace/scikit-learn')
import custom_selective as cs
from sklearn.model_selection import train_test_split
def build(dataset, seed):
    spec=cs.BENCHMARKS[dataset]; X,raw_y,g,isr=spec.load_raw()
    idx=np.arange(len(X)); strat=cs._quantile_bins(raw_y,5) if isr else raw_y.astype(int)
    tr,te=train_test_split(idx,test_size=0.2,random_state=seed,stratify=strat)
    y,_=cs._make_binary_targets(raw_y,tr,isr); g=np.asarray(g,dtype=int)
    sp=cs._split_dataset(tr,te,y,g,seed); m=cs._build_base_model(seed); m.fit(X[sp['fit_idx']],y[sp['fit_idx']])
    c,t=sp['cal_idx'],sp['test_idx']
    return dict(cp=m.predict_proba(X[c]),cy=y[c],cg=g[c],cX=X[c],tp=m.predict_proba(X[t]),ty=y[t],tg=g[t],tX=X[t])
if __name__=='__main__':
    out={}
    for d in cs.BENCHMARKS:
        for s in range(8,16):
            out[(d,s)]=build(d,s); print(d,s,flush=True)
    pickle.dump(out,open('cache2.pkl','wb'))
