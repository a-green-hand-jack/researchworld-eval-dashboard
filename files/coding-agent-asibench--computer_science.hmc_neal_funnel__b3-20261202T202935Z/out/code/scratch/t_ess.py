import sys,types,numpy as np
sys.path.insert(0,'/work')
import analysis as A
rng=np.random.default_rng(0)
x=rng.standard_normal((4,2000));print('iid ess',A.ess_ips(x),'(8000) rhat',A.split_rhat(x))
for phi in [0.9,0.5]:
    e=[]
    for r in range(20):
        z=np.zeros((4,3000));eps=rng.standard_normal((4,3000))
        for t in range(1,3000): z[:,t]=phi*z[:,t-1]+eps[:,t]
        e.append(A.ess_ips(z))
    print('AR1',phi,'ess mean',np.mean(e),'truth',4*3000*(1-phi)/(1+phi))
y=rng.standard_normal((4,2000));y[0]+=3;print('rhat shifted chain',A.split_rhat(y))
