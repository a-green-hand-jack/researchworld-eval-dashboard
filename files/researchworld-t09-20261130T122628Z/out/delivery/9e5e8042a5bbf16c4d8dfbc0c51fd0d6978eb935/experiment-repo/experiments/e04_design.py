"""E4 (H4, C4): Bernoulli vs graph cluster randomisation vs randomised saturation on SBM graphs."""
from common import main

DESIGNS = [dict(type="bern", p=0.5), dict(type="gcr", clustering="louvain"), dict(type="gcr", clustering="lpa"),
           dict(type="gcr", clustering="random", k=20), dict(type="gcr", clustering="planted"),
           dict(type="sat", clustering="louvain")]
MECHS = [dict(kind="lin_frac"), dict(kind="sat_frac", kappa=3.0), dict(kind="threshold", theta=0.5),
         dict(kind="sat_count", count_scale=4.0), dict(kind="two_hop")]

def make_cells():
    cells = []
    for n in (2000, 4000):
        for d in (6, 12, 24):
            for mu in (0.02, 0.05, 0.1, 0.2, 0.4, 0.75):
                g = dict(kind="sbm", n=n, d=d, k=10, mu=mu, seed=1)
                for des in DESIGNS:
                    for m in MECHS:
                        cells.append(dict(graph=g, design=des, mech=dict(m, gamma=1.0, sa=1.0), sigma=1.0, rho=0.0, R=300))
    return cells

if __name__ == "__main__":
    main("e04", make_cells, ["DM", "Hajek1", "Hajek75", "OLS_lin_f", "OLS_eng", "Oracle", "Ridge_eng"])
