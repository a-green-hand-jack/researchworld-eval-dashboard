"""Independent finite-game fixtures for masking adapters and resource counters."""
import numpy as np
from sklearn.tree import DecisionTreeRegressor

from .estimators import ATOL, CAPS, Runner


class Stump:
    name = 'stump-fixture'

    def __init__(self):
        self.model = DecisionTreeRegressor(max_depth=1, random_state=0)
        # Learned split strictly in (1, 1.000002), a range SHAP's tolerance can hide.
        self.model.fit([[1., 0.], [1.000002, 0.]], [0., 1.])

    def __call__(self, x):
        return self.model.predict(x)


def equality_fixture():
    prediction = Stump()
    x = np.array([1.000002, 1.])
    bg = np.array([[1.,0.], [1.,1.], [1.,2.]])
    fx = prediction(x[None,:])[0]
    assert fx == 1 and (prediction(bg) == 0).all()
    assert np.isclose(x[0], bg[:,0]).all() and (x[0] != bg[:,0]).all()
    exact = np.array([1.,0.])
    strict = Runner(prediction,bg)
    native = Runner(prediction,bg,strict=False)
    ans = {'x':x.tolist(), 'background':bg.tolist(), 'known_phi':exact.tolist(),
           'tree_threshold':float(prediction.model.tree_.threshold[0]),
           'enumerated':strict.exact(x,fx,'enum'), 'caps':{}, 'equality_control':{}}
    for q in CAPS:
        checks = {}
        for method in ('KERNEL','PERM','LEV'):
            a = strict.run(x,method,q,123,fx)
            assert np.max(abs(a['phi']-exact)) <= ATOL
            if method == 'KERNEL':
                assert a['varying'] == 2 and a['charged'] == 4 and a['model_rows'] == 7
            if method == 'PERM':
                assert a['varying'] == 2 and a['charged'] == (q//5)*5 and a['model_rows'] == (3+3+2+3+2)*(q//5)
            checks[method] = a
        ans['caps'][q] = checks
    np.random.seed(123)
    bad_k = native.kernel.shap_values(x,nsamples=62,l1_reg=0)
    np.random.seed(123)
    bad_p = native.perm(x[None,:], max_evals=64, silent=True).values[0]
    assert np.max(abs(bad_k - exact)) > .5 and np.max(abs(bad_p - exact)) > .5
    ans['native_closeness'] = {'KERNEL_phi': bad_k.tolist(), 'PERM_phi': bad_p.tolist(),
                               'kernel_varying':int(native.kernel.M),
                               'strict_varying_permutation':strict.masker.invariants(x).tolist(),
                               'native_varying_permutation':native.masker.invariants(x).tolist()}
    x2 = np.array([2., 1.])  # all non-identical entries are separated beyond tolerance
    assert np.array_equal(strict.masker.invariants(x2), native.masker.invariants(x2))
    for m in ('KERNEL','PERM'):
        a,b = strict.run(x2,m,64,123,fx),native.run(x2,m,64,123,fx)
        fields = ('phi','model_rows','model_calls','charged','unique','varying','base')
        assert all(a[k]==b[k] for k in fields)
        ans['equality_control'][m] = {k:a[k] for k in fields}
    # Completely invariant native paths: a single effective coalition, regardless of cap.
    constant = Runner(prediction,np.tile(x,(3,1)))
    ans['all_invariant'] = {m:constant.run(x,m,64,123,fx) for m in ('KERNEL','PERM')}
    assert all(a['phi']==[0.,0.] and a['charged']==1 for a in ans['all_invariant'].values())
    return ans
