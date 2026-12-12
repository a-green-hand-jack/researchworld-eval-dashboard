"""E1 (H1, C1): sampling law of OLS(z,f) under correct specification, and effect of graph-correlated noise."""
from common import main

def graph_cfgs():
    out = []
    for kind in ("er", "ba", "ws", "sbm"):
        for n in (500, 1000, 2000, 4000, 8000):
            for d in (4, 8, 16, 32):
                for seed in (1, 2):
                    if kind == "er": g = dict(kind="er", n=n, d=d, seed=seed)
                    elif kind == "ba": g = dict(kind="ba", n=n, m=d // 2, seed=seed)
                    elif kind == "ws": g = dict(kind="ws", n=n, k=d, beta=0.1, seed=seed)
                    else: g = dict(kind="sbm", n=n, d=d, k=10, mu=0.2, seed=seed)
                    out.append(g)
    return out

NOISE = [(1.0, 0.0, 0.0), (0.5, 0.0, 0.0), (2.0, 0.0, 0.0), (1.0, 1.0, 0.0), (1.0, 0.0, 0.5), (1.0, 1.0, 0.5)]  # sigma, sa, rho

def make_cells():
    cells = []
    for g in graph_cfgs():
        for p in (0.2, 0.5):
            for sigma, sa, rho in NOISE:
                cells.append(dict(graph=g, design=dict(type="bern", p=p), mech=dict(kind="lin_frac", gamma=1.0, sa=sa),
                                  sigma=sigma, rho=rho, R=1000))
    return cells

if __name__ == "__main__":
    main("e01", make_cells, ["DM", "OLS_lin_f", "OLS_lin_s"])
