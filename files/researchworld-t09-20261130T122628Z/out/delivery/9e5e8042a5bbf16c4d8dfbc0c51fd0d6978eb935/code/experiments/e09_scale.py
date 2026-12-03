"""E9 (C3 scope, request story-repo#6): does the variance penalty of richer features shrink with n? Bernoulli(0.5), ER and SBM,
mechanisms on which the fraction regression is biased (plus lin_frac as a well-specified control), n in {500, 2000, 8000, 32000}."""
from common import main

ALL = ["DM", "OLS_lin_f", "OLS_eng", "Ridge_eng", "OLS_poly3", "Oracle"]
NS = (500, 2000, 8000, 32000)

def make_cells():
    mechs = [dict(kind="lin_frac"), dict(kind="sat_frac", kappa=4.0), dict(kind="two_hop"), dict(kind="threshold", theta=0.5),
             dict(kind="sat_count", count_scale=3.0)]
    cells = []
    for gk in ("er", "sbm"):
        for m in mechs:
            for gam in (1.0, -0.6):
                for n in NS:  # n innermost: contiguous parts each hold the whole n range (balanced load)
                    g = dict(kind="er", n=n, d=10, seed=1) if gk == "er" else dict(kind="sbm", n=n, d=10, k=10, mu=0.1, seed=1)
                    cells.append(dict(graph=g, design=dict(type="bern", p=0.5), mech=dict(m, gamma=gam, sa=1.0), sigma=1.0, rho=0.0, R=400))
    return cells

if __name__ == "__main__":
    main("e09", make_cells, ALL)
