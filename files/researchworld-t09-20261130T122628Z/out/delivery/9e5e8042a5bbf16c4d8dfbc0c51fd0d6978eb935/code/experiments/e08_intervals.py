"""E8 (intervals): coverage/width of HC, cluster-robust, unit bootstrap, cluster bootstrap vs bias-to-SE ratio."""
from common import main

def make_cells():
    cells = []
    graphs = [dict(kind="er", n=2000, d=10, seed=1), dict(kind="sbm", n=2000, d=10, k=10, mu=0.1, seed=1), dict(kind="ba", n=2000, m=5, seed=1)]
    mechs = [dict(kind="lin_frac"), dict(kind="sat_frac", kappa=1.0), dict(kind="sat_frac", kappa=2.0), dict(kind="sat_frac", kappa=4.0),
             dict(kind="threshold", theta=0.5), dict(kind="two_hop")]
    for g in graphs:
        for des in (dict(type="bern", p=0.5), dict(type="gcr", clustering="louvain")):
            for m in mechs:
                for s in (0.5, 1.0, 2.0):
                    for rho in (0.0, 0.5):
                        cells.append(dict(graph=g, design=des, mech=dict(m, gamma=1.0, sa=1.0), sigma=s, rho=rho, R=200))
    return cells

if __name__ == "__main__":
    main("e08", make_cells, ["OLS_lin_f", "OLS_eng", "Oracle"], boot=dict(B=200, est=["OLS_lin_f", "OLS_eng", "Oracle"]))
