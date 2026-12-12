"""Smoke tests against closed forms (run: PYTHONPATH=. python3 tests/test_closed_form.py)."""
import numpy as np

from netsim import estimators as E
from netsim import designs as D
from netsim.graphs import er
from netsim.outcomes import Mech, Outcome


def test_leverage_and_sd():
    rng = np.random.default_rng(0)
    n, d, p, sigma = 3000, 20, 0.5, 1.0
    G = er(n, d, rng)
    m = Mech(b=1.0, gamma=1.0, kappa=0.0, sigma=sigma)
    est, Ls = [], []
    O = Outcome(G, m, rng)
    for _ in range(300):
        z = D.bernoulli(G, p, rng)
        r = E.reg_ols("O", G, z, O.y(z), m)
        est.append(r["tau"] - O.tau)
        Ls.append(r["L"])
    L_th = (1 + d) / (p * (1 - p))
    print("mean L", np.mean(Ls), "theory", L_th)
    assert abs(np.mean(Ls) / L_th - 1) < 0.15
    print("sd", np.std(est), "sigma*sqrt(L/n)", sigma * np.sqrt(np.mean(Ls) / n))
    assert abs(np.std(est) / (sigma * np.sqrt(np.mean(Ls) / n)) - 1) < 0.2
    print("bias", np.mean(est))
    assert abs(np.mean(est)) < 4 * np.std(est) / np.sqrt(300)


if __name__ == "__main__":
    test_leverage_and_sd()
    print("ok")
