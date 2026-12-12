"""E13 (out-of-sample test of the E9 two-term model; request story-repo#7): sat_count c = 3, Bernoulli(0.5), ER and SBM(k = 10, mu = 0.1), d = 10,
gamma in {1, -0.6}, n in {64000, 128000} (beyond the E9 grid of 500..32000), R = 400, the E9 estimators. Predictions: analysis/a17_predict_oos.py,
written before this grid was run."""
from common import main

ALL = ["DM", "OLS_lin_f", "OLS_eng", "Ridge_eng", "OLS_poly3", "Oracle"]

def make_cells():
    cells = []
    for gk in ("sbm", "er"):
        for gam in (-0.6, 1.0):
            for n in (64000, 128000):
                g = dict(kind="er", n=n, d=10, seed=1) if gk == "er" else dict(kind="sbm", n=n, d=10, k=10, mu=0.1, seed=1)
                cells.append(dict(graph=g, design=dict(type="bern", p=0.5), mech=dict(kind="sat_count", count_scale=3.0, gamma=gam, sa=1.0), sigma=1.0, rho=0.0, R=400))
    return cells

if __name__ == "__main__":
    main("e13", make_cells, ALL)
