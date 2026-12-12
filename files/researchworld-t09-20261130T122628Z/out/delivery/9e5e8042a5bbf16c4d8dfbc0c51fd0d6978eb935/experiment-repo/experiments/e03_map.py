"""E3 (C3 headline, H7, C9): mechanism x estimator map; Bernoulli(0.5)."""
from common import main

ALL = ["DM", "Hajek1", "Hajek75", "OLS_lin_f", "OLS_lin_s", "OLS_eng", "OLS_poly3", "Ridge_eng", "Ridge_poly3", "Oracle", "Eich1",
       "Lasso_pool"]

def mech_list(gammas):
    ms = []
    for g in gammas:
        ms += [dict(kind="lin_frac", gamma=g), dict(kind="lin_count", gamma=g), dict(kind="two_hop", gamma=g), dict(kind="hetero", gamma=g)]
        ms += [dict(kind="sat_frac", kappa=k, gamma=g) for k in (2.0, 4.0)]
        ms += [dict(kind="sat_count", count_scale=c, gamma=g) for c in (3.0, 8.0)]
        ms += [dict(kind="threshold", theta=t, gamma=g) for t in (0.3, 0.5, 0.7)]
    ms += [dict(kind="market", gamma=g) for g in (0.25, 0.5, 0.75)]
    ms += [dict(kind="null", gamma=0.0)]
    return ms

def make_cells():
    cells = []
    synth = [dict(kind="er", n=2000, d=10, seed=1), dict(kind="ba", n=2000, m=5, seed=1),
             dict(kind="sbm", n=2000, d=10, k=10, mu=0.1, seed=1), dict(kind="ws", n=2000, k=10, beta=0.1, seed=1),
             dict(kind="er", n=2000, d=30, seed=1)]
    for gi, g in enumerate(synth):
        sigmas = (0.5, 1.0, 2.0) if gi < 4 else (1.0,)
        gam = (-0.9, -0.6, 0.5, 1.0, 2.0) if gi < 4 else (-0.6, 1.0)
        for m in mech_list(gam):
            for s in sigmas:
                cells.append(dict(graph=g, design=dict(type="bern", p=0.5), mech=dict(m, sa=1.0), sigma=s, rho=0.0, R=300))
    for g, R in ((dict(kind="egofb", seed=0), 300), (dict(kind="stanford3", seed=0), 200)):
        for m in mech_list((-0.6, 1.0)):
            cells.append(dict(graph=g, design=dict(type="bern", p=0.5), mech=dict(m, sa=1.0), sigma=1.0, rho=0.0, R=R))
    return cells

if __name__ == "__main__":
    main("e03", make_cells, ALL)
