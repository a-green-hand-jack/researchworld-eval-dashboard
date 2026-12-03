"""H10 infrastructure checks (run: PYTHONPATH=. python3 tests/test_h10.py): the non-backtracking 2-walk count of Lc2 equals a brute-force count;
the kernel sandwich of reg_ols equals the explicit double sum; HC coefficient SEs equal the textbook sandwich; Lgc contains the L and Lc columns."""
import numpy as np

from netsim.estimators import feat, reg_ols
from netsim.graphs import er


def test_lc2_bruteforce():
    G = er(300, 6, np.random.default_rng(1))
    z = (np.random.default_rng(2).random(G.n) < .5).astype(float)
    A = G.A.tocsr()
    nbrs = [A.indices[A.indptr[i]:A.indptr[i + 1]] for i in range(G.n)]
    ref = np.array([sum(z[k] for j in nbrs[i] for k in nbrs[j] if k != i) for i in range(G.n)])
    X = feat("Lc2", G, z)
    assert np.abs(X[:, 3] - ref).max() < 1e-9


def test_kernel_and_hc():
    rng = np.random.default_rng(3)
    G = er(400, 8, rng)
    z = (rng.random(G.n) < .5).astype(float)
    y = rng.normal(size=G.n) + z
    A = G.A.tocsr().astype(float)
    K = (A + A @ A + __import__("scipy.sparse", fromlist=["eye"]).eye(G.n)).tocsr()
    K.data[:] = 1.0
    out = reg_ols("Lg2", G, z, y, K=K, Kx={"k2": K})
    X = feat("Lg2", G, z)
    P = np.linalg.inv(X.T @ X)
    e = y - X @ (P @ X.T @ y)
    Xe = X * e[:, None]
    S = Xe.T @ (K.toarray() @ Xe)
    assert np.allclose(out["coef_se_hac"], np.sqrt(np.diag(P @ S @ P)))
    assert np.allclose(out["coef_se_k2"], out["coef_se_hac"])
    assert np.allclose(out["coef_se_hc"], np.sqrt(np.diag(P @ (Xe.T @ Xe) @ P)))


def test_lgc_nests():
    G = er(200, 6, np.random.default_rng(5))
    z = (np.random.default_rng(6).random(G.n) < .5).astype(float)
    assert np.allclose(feat("Lgc", G, z)[:, :3], feat("L", G, z)) and np.allclose(feat("Lgc", G, z)[:, [0, 1, 3]], feat("Lc", G, z))


if __name__ == "__main__":
    test_lc2_bruteforce()
    test_kernel_and_hc()
    test_lgc_nests()
    print("ok")
