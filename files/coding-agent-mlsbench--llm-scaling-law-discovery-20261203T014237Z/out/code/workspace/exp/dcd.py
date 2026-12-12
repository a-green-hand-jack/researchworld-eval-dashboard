from dc import *
pred,unp,u00=F['mu']
rng=np.random.default_rng(0)
u0s=[u00+rng.normal(size=len(u00))*.5 for _ in range(6)]
np.set_printoptions(precision=4,suppress=True)
tr=splits()['bigN']
p=fit(X[tr],y[tr],pred,u0s,unp);print(p)
ps=pred(X[~tr],p)
for xx,yy,pp in zip(X[~tr],y[~tr],ps):print(xx/1e9,round(yy,3),round(pp,3))
p=fit(X,y,pred,u0s,unp);print(p)
res=y-pred(X,p)
o=np.argsort(-abs(res))[:15]
for i in o:print(X[i]/1e9,y[i],round(res[i],3))
