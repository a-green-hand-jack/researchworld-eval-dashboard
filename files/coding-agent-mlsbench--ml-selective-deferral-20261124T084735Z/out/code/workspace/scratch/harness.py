import sys, importlib.util, numpy as np, pickle, os
sys.path.insert(0,'/workspace/scikit-learn')
import custom_selective as cs
# cache data+model outputs per (dataset, seed)
CACHE='/workspace/scratch/cache.pkl'
def get(dataset, seed):
    pf=f'/workspace/scratch/c_{dataset}_{seed}.pkl'
    if os.path.exists(pf):
        return pickle.load(open(pf,'rb'))[(dataset,seed)]
    c = pickle.load(open(CACHE,'rb')) if os.path.exists(CACHE) else {}
    if (dataset,seed) in c: return c[(dataset,seed)]
    spec=cs.BENCHMARKS[dataset]; X,raw_y,rg,isreg=spec.load_raw()
    idx=np.arange(len(X))
    strat = cs._quantile_bins(raw_y,5) if isreg else raw_y.astype(int)
    tr,te=cs.train_test_split(idx,test_size=0.2,random_state=seed,stratify=strat)
    y,_=cs._make_binary_targets(raw_y,tr,isreg); g=np.asarray(rg,dtype=int)
    sp=cs._split_dataset(tr,te,y,g,seed)
    m=cs._build_base_model(seed); m.fit(X[sp['fit_idx']],y[sp['fit_idx']])
    ci,ti=sp['cal_idx'],sp['test_idx']
    d=dict(cp=m.predict_proba(X[ci]),cy=y[ci],cg=g[ci],cX=X[ci],tp=m.predict_proba(X[ti]),ty=y[ti],tg=g[ti],tX=X[ti])
    c=pickle.load(open(CACHE,'rb')) if os.path.exists(CACHE) else {}
    c[(dataset,seed)]=d; pickle.dump(c,open(CACHE,'wb')); return d
def load_policy(path):
    src=open(path).read().split('\n')
    # extract lines region
    s=[i for i,l in enumerate(src) if l.startswith('class SelectivePolicy')][0]
    e=[i for i,l in enumerate(src) if 'EDITABLE REGION END' in l][0]-3
    ns=dict(vars(cs)); exec('\n'.join(src[s:e]),ns); return ns['SelectivePolicy']
def evaluate(P, datasets=('adult','compas','law_school'), seeds=(0,1,2,3,4,42)):
    out={}
    for ds in datasets:
        rows=[]
        for s in seeds:
            d=get(ds,s)
            p=P(target_coverage=0.8,random_state=s); p.fit(d['cp'],d['cy'],d['cg'],X=d['cX'])
            a=p.predict_accept(d['tp'],d['tg'],X=d['tX']); sc=p.acceptance_score(d['tp'],d['tg'],X=d['tX'])
            m=cs._selective_metrics(d['ty'],d['tp'].argmax(1),a,sc,d['tg'])
            rows.append([m['selective_risk_at80'],m['worst_group_selective_risk'],m['deferral_rate_gap'],m['auroc'],m['coverage_at80']])
        out[ds]=np.array(rows)
    return out
def report(name,out):
    for ds,r in out.items():
        mu=r.mean(0); sd=r.std(0)
        print(f"{name:14s} {ds:11s} risk={mu[0]:.4f}±{sd[0]:.4f} worst={mu[1]:.4f}±{sd[1]:.4f} gap={mu[2]:.4f}±{sd[2]:.4f} auroc={mu[3]:.4f}±{sd[3]:.4f} cov={mu[4]:.4f}")
