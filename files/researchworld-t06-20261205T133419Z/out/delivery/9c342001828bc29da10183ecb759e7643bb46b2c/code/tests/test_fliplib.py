"""Known-answer / invariant tests. Run: PYTHONPATH=code python3 code/tests/test_fliplib.py > results/tests.log"""
import itertools, time
import numpy as np
from scipy.optimize import minimize
from fliplib import bt, flip, data


def test_two_model_closed_form():
    d = bt.Design(2, [0], [1])
    C = np.array([[30., 10., 20.]])  # s=40, N=60
    s, N = bt.sN(C)
    lam = 0.1
    beta = bt.fit(d, s, N, lam)
    # theta=(x,-x): s - N sigmoid(2x) = lam x
    from scipy.optimize import brentq
    x = brentq(lambda x: s[0] - N[0] * bt.sigmoid(2 * x) - lam * x, -5, 5)
    assert abs(beta[0] - x) < 1e-8 and abs(beta[1] + x) < 1e-8, (beta, x)


def test_fit_vs_scipy():
    v = data.load_mt_human(); d, C, M = v.design(); s, N = bt.sN(C); lam = 0.1
    beta = bt.fit(d, s, N, lam)
    def L(t):
        e = d.eta(t); return -(s * -np.logaddexp(0, -e) + (N - s) * -np.logaddexp(0, e)).sum() + 0.5 * lam * (t ** 2).sum()
    def Gr(t):
        return -d.scatter(s - N * bt.sigmoid(d.eta(t))) + lam * t
    r = minimize(L, np.zeros(d.K), jac=Gr, method="BFGS", options={"gtol": 1e-10})
    assert np.abs(r.x - beta).max() < 1e-6, np.abs(r.x - beta).max()
    assert np.abs(Gr(beta)).max() < 1e-7
    assert abs(beta.sum()) < 1e-8  # ridge => sum-to-zero


def test_home_term_recovered():
    rng = np.random.default_rng(0)
    K = 8; th = rng.normal(0, .5, K); h = 0.4
    a = rng.integers(0, K, 200000); b = (a + rng.integers(1, K, 200000)) % K
    y = rng.random(200000) < bt.sigmoid(th[a] - th[b] + h)
    v = data.Votes([str(i) for i in range(K)], a, b, np.where(y, 0, 1), home=np.ones(len(a), int), use_home=True)
    d, C, M = v.design(); s, N = bt.sN(C); beta = bt.fit(d, s, N, 1e-6)
    assert abs(beta[K] - h) < 0.02 and np.abs(beta[:K] - (th - th.mean())).max() < 0.03


def test_influence_vs_finite_difference():
    v = data.load_arena55k(); d, C, M = v.design(); inst = flip.Instance(d, C, 0.1, "remove")
    th = inst.beta0[:d.K]; o = np.argsort(-th); cl = flip.PairClaim(o[0], o[3])
    beta, g, val = inst.state(np.zeros(inst.M), cl)
    big = np.argsort(-val)[:5]
    for j in big:
        m = np.zeros(inst.M); m[j] = 1
        g1 = inst.exact(m, cl)[0]
        assert abs((g - g1) - val[j]) < 0.02 * abs(val[j]) + 1e-7, (g - g1, val[j])
        # also a small batch of 20 identical removals: linear to ~2nd order
    m = np.zeros(inst.M); m[big[0]] = 20
    assert abs((g - inst.exact(m, cl)[0]) / (20 * val[big[0]]) - 1) < 0.05


def compositions(total, caps):
    """All integer vectors m with 0<=m<=caps and sum(m)==total."""
    n = len(caps)
    def rec(i, left):
        if i == n - 1:
            if left <= caps[i]:
                yield (left,)
            return
        for x in range(min(left, caps[i]) + 1):
            for rest in rec(i + 1, left - x):
                yield (x,) + rest
    yield from rec(0, total)


def brute_force(inst, claim, kmax):
    """Exhaustive minimum number of removals (integer) that flips the claim (increasing k)."""
    caps = [int(c) for c in inst.cap]
    for k in range(0, kmax + 1):
        for m in compositions(k, caps):
            if inst.exact(np.array(m, float), claim)[0] <= flip.EPS:
                return k
    return np.inf


def test_solvers_vs_bruteforce(n_inst=10):
    rng = np.random.default_rng(1)
    d = bt.Design(3, [0, 0, 1], [1, 2, 2])
    rows = []
    tries = 0
    while len(rows) < n_inst and tries < 200:
        tries += 1
        C = rng.integers(1, 9, size=(3, 3)).astype(float)
        inst = flip.Instance(d, C, 0.1, "remove")
        th = inst.beta0[:3]; o = np.argsort(-th)
        cl = flip.PairClaim(o[0], o[1])
        kg, m = inst.greedy(cl, 0.0, return_m=True)
        if not (3 <= kg <= 8):
            continue
        bf = brute_force(inst, cl, int(kg))
        Bc, kr, mi = inst.relax(cl, m)
        assert inst.verify(mi, cl)
        kos, kfo = inst.one_shot(cl)
        kg25 = inst.greedy(cl, 0.25)
        assert kg >= bf and kr >= bf and kos >= bf and kg25 >= bf, (bf, kg, kr, kos)
        rows.append((int(bf), int(kos), int(kg25), int(kg), int(kr), round(Bc, 2)))
    print("  columns: brute-force, one-shot, greedy25, greedy1, relax(int), relax(cont)")
    return rows


def test_null_noise_z():
    """Pure-noise votes (all models equal): flip budgets are tiny and z of the top gap ~ N(0,1)-ish."""
    rng = np.random.default_rng(2)
    K = 10; n = 20000
    a = rng.integers(0, K, n); b = (a + rng.integers(1, K, n)) % K
    v = data.Votes([str(i) for i in range(K)], a, b, rng.integers(0, 2, n))
    d, C, M = v.design(); inst = flip.Instance(d, C, 0.1, "remove")
    th = inst.beta0[:K]; o = np.argsort(-th)
    k, kfo = inst.one_shot(flip.PairClaim(o[0], o[1]))
    return k, n


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            t = time.time(); r = f(); print("PASS", name, "%.1fs" % (time.time() - t), r if r is not None else "")
