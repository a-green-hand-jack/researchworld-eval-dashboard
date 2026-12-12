from evalh import *
for ds in ('adult','compas','law_school'):
    d=cache[(ds,0)]; sc=d['tp'].max(1); t=np.quantile(d['cp'].max(1),.2)
    print(ds,'thr',round(t,3))
    for k in np.unique(d['tg']):
        m=d['tg']==k; acc=sc[m]>=t; corr=d['tp'].argmax(1)[m]==d['ty'][m]
        print(k,'n',m.sum(),'err',round(1-corr.mean(),3),'defer',round(1-acc.mean(),3),'accrisk',round(1-corr[acc].mean(),3) if acc.any() else None)
