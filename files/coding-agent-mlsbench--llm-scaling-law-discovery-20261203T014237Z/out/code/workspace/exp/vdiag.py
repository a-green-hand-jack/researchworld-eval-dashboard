from vocab import *
pred,unp,base,k=mk('tao')
rng=np.random.default_rng(0)
u0s=[base[0]+rng.normal(size=k)*.5 for _ in range(8)]
p,u=fit(X,y,pred,u0s,unp)
print(p)
res=y-pred(X,p)
print('rmse',np.sqrt(np.mean(res**2)),r2(y,pred(X,p)))
for col,nm in [(0,'N'),(1,'V')]:
    for v in sorted(set(X[:,col])): m=X[:,col]==v; print(nm,int(v),round(res[m].mean(),4),round(res[m].std(),4))
q=np.quantile(X[:,2],np.linspace(0,1,9))
for i in range(8):
    m=(X[:,2]>=q[i])&(X[:,2]<=q[i+1]);print('D',i,round(res[m].mean(),4),round(res[m].std(),4))
