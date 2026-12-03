from lr2 import *
nm='linex2'
pred,unp,u00=F[nm]
rng=np.random.default_rng(0)
u0s=[u00+rng.normal(size=len(u00))*.3 for _ in range(4)]
np.set_printoptions(precision=4,suppress=True)
p=fit(X,y,pred,u0s,unp)
print(p)
res=y-pred(X,p)
print('full rmse',np.sqrt(np.mean(res**2)))
for N in sorted(set(n)):
  for D in sorted(set(d[n==N])):
    m=(n==N)&(d==D); print(int(N/1e6),D/1e9,m.sum(),'bias',round(res[m].mean(),4),'std',round(res[m].std(),4),'ymin',round(y[m].min(),4))
