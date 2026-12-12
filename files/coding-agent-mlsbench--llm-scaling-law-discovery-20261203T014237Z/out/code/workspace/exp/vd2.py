from vocab import *
for N in [33222784.0,1129891136.0]:
  for V in [4096.,64512.]:
    m=(X[:,0]==N)&(X[:,1]==V)
    o=np.argsort(X[m,2])
    print(N,V,[(f'{d:.2e}',round(l,3)) for d,l in zip(X[m,2][o],y[m][o])])
