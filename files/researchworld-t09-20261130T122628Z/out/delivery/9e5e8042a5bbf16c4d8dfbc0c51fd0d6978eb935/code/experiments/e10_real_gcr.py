"""E10 (request story-repo#7 item 1): does the design lever (cluster randomisation) survive on real graphs?
Louvain/LPA clusters on ego-Facebook and Stanford3; Bernoulli vs GCR vs random-cluster GCR (control) vs randomised saturation;
the mechanisms and estimators of E4 (gamma = 1, sigma = 1)."""
from common import main

DESIGNS = [dict(type="bern", p=0.5), dict(type="gcr", clustering="louvain"), dict(type="gcr", clustering="lpa"),
           dict(type="gcr", clustering="random", k=20), dict(type="sat", clustering="louvain")]
MECHS = [dict(kind="lin_frac"), dict(kind="sat_frac", kappa=3.0), dict(kind="threshold", theta=0.5),
         dict(kind="sat_count", count_scale=4.0), dict(kind="two_hop")]

def make_cells():
    cells = []
    for g, R in ((dict(kind="egofb", seed=0), 300), (dict(kind="stanford3", seed=0), 200)):
        for m in MECHS:
            for des in DESIGNS:
                cells.append(dict(graph=g, design=des, mech=dict(m, gamma=1.0, sa=1.0), sigma=1.0, rho=0.0, R=R))
    return cells

if __name__ == "__main__":
    main("e10", make_cells, ["DM", "Hajek1", "Hajek75", "OLS_lin_f", "OLS_eng", "Oracle", "Ridge_eng"])
