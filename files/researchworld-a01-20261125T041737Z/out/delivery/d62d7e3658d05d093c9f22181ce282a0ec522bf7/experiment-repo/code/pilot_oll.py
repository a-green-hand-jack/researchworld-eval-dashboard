import sys, time; sys.path.insert(0,'code')
from load_data import *; from cfp import *
df=load_oll(); T=['IFEval','BBH','MATH Lvl 5','GPQA','MUSR','MMLU-PRO']
S=df[T].values; M,n=S.shape
order=np.argsort(-S.mean(1)); B=borda_scores(S)
for rk in [1,4,9,49,199]:
    t=order[rk]; t0=time.time()
    cm,_=linear_cfp(S,t,np.ones(n)/n,np.ones(n),100-S[t])
    cb,d,info=borda_cfp(S,t,np.ones(n),100-S[t],time_limit=300)
    print(rk+1,df.fullname[t],'mean',round(cm,2),'borda',round(cb,2),'L',info['L'],'touched',int((d>0).sum()),'borda rank',1+(B>B[t]).sum(),'nvars',info['nvars'],'t=%.1fs'%(time.time()-t0),flush=True)
