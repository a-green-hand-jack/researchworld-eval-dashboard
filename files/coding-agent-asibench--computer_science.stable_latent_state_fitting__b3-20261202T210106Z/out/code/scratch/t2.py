import sys,time; sys.path.insert(0,'/work')
import analysis as an, numpy as np
d,ids,seqs,X,M,V,labels=an.load()
rng=np.random.default_rng(0)
R=24;K=8
init=an.random_init(R,K,V,rng,X,M)
t=time.time()
ll,gam,xi,c=an.estep(X,M,*init,np.ones((R,6)))
print(time.time()-t)
# compare with hmm2 reference
sys.path.insert(0,'/work/scratch'); import hmm2
l2,g2,A2=hmm2.estep(X,M,init[0][0],init[1][0],init[2][0])
print(ll[0].sum(),l2, np.abs(gam[0][:, :, :][M]-g2[M]).max() if g2.ndim==3 else g2.shape)
