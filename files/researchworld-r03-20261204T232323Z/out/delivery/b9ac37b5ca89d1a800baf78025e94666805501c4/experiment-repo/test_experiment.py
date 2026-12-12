import numpy as np
from experiment import fit,predict,folds,cvar,select

def test():
 rng=np.random.default_rng(23); X=rng.normal(.5,.1,(100,6)); X[::3,1]=np.nan; model=fit(X); mu,C=model
 assert np.linalg.eigvalsh(C).min()>0
 pred=predict(X,model,[0,1],[2,3],clip=False)
 for i in range(len(X)):
  o=[j for j in [0,1] if np.isfinite(X[i,j])]
  expected=mu[[2,3]].copy()
  if o: expected+=(X[i,o]-mu[o])@np.linalg.solve(C[np.ix_(o,o)],C[np.ix_(o,[2,3])])
  np.testing.assert_allclose(pred[i],expected)
 assert cvar([1,2,3,4,5])==4.8
 # Unclipped block-inverse identity on identical complete cases.
 Y=X[np.isfinite(X[:,1])]; p0=predict(Y,model,[0],[2,3],False); p1=predict(Y,model,[0,1],[2,3],False); pj=predict(Y,model,[0],[1],False)[:,0]; c=C[[2,3],1]-C[[2,3],0]*C[0,1]/C[0,0]; v=C[1,1]-C[1,0]*C[0,1]/C[0,0]; h=c/v; res=Y[:,1]-pj
 np.testing.assert_allclose(p1,p0+res[:,None]*h)
 rt=Y[:,[2,3]]-p0; gain=np.mean((Y[:,[2,3]]-p0)**2-(Y[:,[2,3]]-p1)**2); expansion=np.mean(2*rt*res[:,None]*h-(res[:,None]*h)**2); np.testing.assert_allclose(gain,expansion)
 f=folds(np.repeat(np.arange(10),10),5,42)
 assert all(len(set(f[i*10:i*10+10]))==1 for i in range(10))
 assert len(select(X,np.repeat(np.arange(10),10),[0,1,2],[3,4,5],2,'mean',42))==2
 # Same validation forecasts: splitting a group across folds must not alter group weight.
 import matched_control as mc
 old=mc.e.predict
 mc.e.predict=lambda X,model,panel,T: X[:,[2 if panel else 1]]
 toy=np.array([[0.,.4,.5],[0.,.4,.5],[0.,.4,.5],[0.,.5,.1]])
 grp=np.array(['A','A','A','B']); one=mc.pooled_family_losses([(toy,grp,None)],[0],[0]); split=mc.pooled_family_losses([(toy[[i]],grp[[i]],None) for i in range(4)],[0],[0]); mc.e.predict=old
 np.testing.assert_allclose([one['A'],one['B']],[split['A'],split['B']]); assert np.mean(list(one.values()))<0
 print('tests passed')
if __name__=='__main__': test()
