"""E14 (does the learner penalty fall with n like the linear one? request story-repo#7 item 3): GBM_raw, RF_eng and GBM_eng against OLS_lin_f, OLS_poly3
and the Oracle on the E9 graphs (ER, SBM(mu = 0.1), d = 10, seed 1), mechanisms lin_frac, sat_frac kappa = 4, threshold theta = 0.5, gamma = 1,
Bernoulli(0.5), n in {2000, 8000, 32000}, R = 30 (E7 used R = 40 at n = 2000)."""
from common import main

EST = ["DM", "OLS_lin_f", "OLS_poly3", "Oracle", "GBM_eng", "RF_eng", "GBM_raw"]

def make_cells():
    cells = []
    mechs = [dict(kind="lin_frac"), dict(kind="sat_frac", kappa=4.0), dict(kind="threshold", theta=0.5)]
    for gk in ("er", "sbm"):
        for m in mechs:
            for n in (2000, 8000, 32000):
                g = dict(kind="er", n=n, d=10, seed=1) if gk == "er" else dict(kind="sbm", n=n, d=10, k=10, mu=0.1, seed=1)
                cells.append(dict(graph=g, design=dict(type="bern", p=0.5), mech=dict(m, gamma=1.0, sa=1.0), sigma=1.0, rho=0.0, R=30))
    return cells

if __name__ == "__main__":
    main("e14", make_cells, EST, want_se=False)
