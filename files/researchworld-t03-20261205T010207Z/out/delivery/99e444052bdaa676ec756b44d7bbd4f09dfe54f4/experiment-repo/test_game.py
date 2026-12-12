"""Run python test_game.py; deterministic synthetic unit tests, not empirical results."""
import numpy as np
from sklearn.ensemble import RandomForestClassifier,GradientBoostingClassifier
from game import tree_arrays,tree_exact,exhaustive,score,permutation,signed_top
rng=np.random.default_rng(422)
X=rng.normal(size=(200,6)); y=(X[:,0]+X[:,1]*X[:,2]+.2*X[:,3]>0).astype(int)
for key,model in [('rf',RandomForestClassifier(n_estimators=8,max_depth=4,random_state=2)),('gb',GradientBoostingClassifier(n_estimators=8,max_depth=3,random_state=3))]:
    model.fit(X,y); bg=X[20:27]; x=X[0]
    phi=tree_exact(tree_arrays(model,key),x,bg); oracle,_=exhaustive(model,key,x,bg)
    np.testing.assert_allclose(phi,oracle,atol=1e-11,rtol=1e-10)
    np.testing.assert_allclose(phi.sum(),score(model,key,x[None])[0]-score(model,key,bg).mean(),atol=1e-11)
    pairs,_=permutation(model,key,x,bg,8,rng)
    np.testing.assert_allclose(pairs.sum(axis=1),phi.sum(),atol=1e-11)
    # Excluded features identical to foreground have zero attribution.
    fixed=np.tile(x,(len(bg),1));fixed[:,:3]=bg[:,:3]
    np.testing.assert_allclose(tree_exact(tree_arrays(model,key),x,fixed)[3:],0,atol=1e-11)
# sklearn tree input coercion: nextafter above threshold becomes 1.0 in float32.
model=RandomForestClassifier(n_estimators=1,max_depth=1,bootstrap=False,random_state=1).fit(np.array([[0.],[2.]]),np.array([0,1]))
x=np.array([np.nextafter(1.,2.)]); bg=np.array([[0.]])
np.testing.assert_allclose(tree_exact(tree_arrays(model,'rf'),x,bg),exhaustive(model,'rf',x,bg)[0],atol=1e-15)
assert signed_top(np.array([1,-2,2,0]))==((0,1),(1,-1),(2,1))
print('All coordinate, efficiency and dummy tests passed.')
