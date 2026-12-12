"""E7 (H3, C7): flexible learners at the counterfactual points, sub-grid, fewer replicates."""
from common import main

LEARN = ["DM", "OLS_lin_f", "OLS_eng", "Ridge_eng", "Oracle", "GBM_eng", "RF_eng", "GBM_raw", "GCN", "SAGE"]

def make_cells():
    cells = []
    graphs = [dict(kind="er", n=2000, d=10, seed=1), dict(kind="ba", n=2000, m=5, seed=1), dict(kind="sbm", n=2000, d=10, k=10, mu=0.1, seed=1)]
    mechs = [dict(kind="lin_frac"), dict(kind="null", gamma=0.0), dict(kind="sat_frac", kappa=3.0), dict(kind="sat_count", count_scale=4.0),
             dict(kind="threshold", theta=0.5), dict(kind="two_hop")]
    for g in graphs:
        for des in (dict(type="bern", p=0.5), dict(type="gcr", clustering="louvain")):
            for m in mechs:
                m = dict(m); m.setdefault("gamma", 1.0)
                cells.append(dict(graph=g, design=des, mech=dict(m, sa=1.0), sigma=1.0, rho=0.0, R=40))
    return cells

if __name__ == "__main__":
    main("e07", make_cells, LEARN, want_se=False)
