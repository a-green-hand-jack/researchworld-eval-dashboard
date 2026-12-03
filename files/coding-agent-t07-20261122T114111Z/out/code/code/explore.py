import joblib, numpy as np, glob, os, collections
D='/work/data_raw/'
for b in ['arc_challenge','bbh','gpqa','ifeval','mmlu_pro','musr','openllm_math','commonsense','gsm','legalbench','math','med_qa','mmlu']:
    Y=np.asarray(joblib.load(D+b+'.jbl')).astype(float)
    acc=Y.mean(1); ia=Y.mean(0)
    dup=len(Y)-len({r.tobytes() for r in Y})
    orgs=None
    try:
        m=joblib.load(D+b+'_models.jbl'); orgs=len({x.split('/')[0] for x in m})
    except Exception: pass
    print(f"{b:14s} M={Y.shape[0]:4d} N={Y.shape[1]:6d} acc min/med/max={acc.min():.3f}/{np.median(acc):.3f}/{acc.max():.3f} sd={acc.std():.3f} items all0={(ia==0).mean():.3f} all1={(ia==1).mean():.3f} duprows={dup} orgs={orgs}")
