from e7 import *
def f1(x):
    a1,b1,a2,b2=x
    return [('K',a1),('D',b1),('K',a2),('D',b2),('K',a2),('D',b1),('K',a1)]
def f2(x):
    b1,a1,b2,a2=x
    return [('D',b1),('K',a1),('D',b2),('K',a2),('D',b2),('K',a1),('D',b1)]
rng=np.random.default_rng(0)
for nm_,fam,st in [('KDKDK',f1,[0.2,0.3,0.3,0.4]),('DKDKD',f2,[0.2,0.3,0.3,0.4])]:
    for k in range(4):
        x0=np.array(st)+(0 if k==0 else 0.1*rng.standard_normal(4))
        x,f=nm(lambda x:obj(fam(x)),x0,it=400,sc=0.05);print(nm_,x.round(5),f, 'sumK,sumD',)
