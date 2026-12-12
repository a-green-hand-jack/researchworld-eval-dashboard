"""E5 (H5, C5): graph families at matched size/degree, synthetic and real graphs; Bernoulli, GCR(Louvain), saturation."""
from common import main

GR = [(dict(kind="er", n=4000, d=10, seed=1), 300), (dict(kind="er", n=4000, d=44, seed=1), 300),
      (dict(kind="ba", n=4000, m=5, seed=1), 300), (dict(kind="ba", n=4000, m=22, seed=1), 300),
      (dict(kind="ws", n=4000, k=10, beta=0.1, seed=1), 300),
      (dict(kind="sbm", n=4000, d=10, k=10, mu=0.1, seed=1), 300), (dict(kind="sbm", n=4000, d=44, k=10, mu=0.1, seed=1), 300),
      (dict(kind="egofb", seed=0), 300), (dict(kind="stanford3", seed=0), 200)]
DES = [dict(type="bern", p=0.5), dict(type="gcr", clustering="louvain"), dict(type="sat", clustering="louvain")]
MECHS = [dict(kind="lin_frac"), dict(kind="sat_frac", kappa=3.0), dict(kind="sat_count", count_scale=4.0),
         dict(kind="threshold", theta=0.5), dict(kind="hetero"), dict(kind="two_hop"), dict(kind="market", gamma=0.5), dict(kind="null", gamma=0.0)]

def make_cells():
    cells = []
    for g, R in GR:
        for des in DES:
            for m in MECHS:
                m = dict(m); m.setdefault("gamma", 1.0)
                cells.append(dict(graph=g, design=des, mech=dict(m, sa=1.0), sigma=1.0, rho=0.0, R=R))
    return cells

if __name__ == "__main__":
    main("e05", make_cells, ["DM", "Hajek1", "Hajek75", "OLS_lin_f", "OLS_eng", "OLS_poly3", "Ridge_eng", "Oracle"])
