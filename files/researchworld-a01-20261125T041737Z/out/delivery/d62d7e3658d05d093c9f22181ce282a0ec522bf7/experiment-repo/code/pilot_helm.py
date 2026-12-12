import sys, time; sys.path.insert(0,'code')
from load_data import *; from cfp import *
h=load_helm(); S=h['S']*100; M,n=S.shape
H=np.full(n,100.0)-0
B=borda_scores(S); order=np.argsort(-S.mean(1))
mean=S.mean(1)
print('top5 by mean',[h['models'][i] for i in order[:5]])
for rk in [1,2,5,10,20]:
    t=order[rk]
    t0=time.time()
    cm,_=linear_cfp(S,t,np.ones(n)/n,np.ones(n),100-S[t])
    cb,d,info=borda_cfp(S,t,np.ones(n),100-S[t])
    print(rk+1,h['models'][t],'mean',round(cm,2),'borda',round(cb,2),'L',info['L'],'touched',int((d>0).sum()),'rank by borda',1+(B>B[t]).sum(),'t=%.1fs'%(time.time()-t0))
