"""E6 (H6, C6): estimator uses a wrong observed graph."""
from common import main

OBS = [None] + [dict(type="delete", q=q) for q in (0.1, 0.2, 0.4)] + [dict(type="add", r=r) for r in (0.1, 0.25, 0.5, 1.0)] + \
      [dict(type="rewire", psi=s) for s in (0.1, 0.3, 0.6, 1.0)] + [dict(type="comm_add", r=r) for r in (0.25, 0.5, 1.0)]
DES = [dict(type="bern", p=0.5), dict(type="gcr", clustering="louvain")]

def make_cells():
    cells = []
    for kind in ("er", "sbm"):
        for d in (8, 16):
            g = dict(kind="er", n=4000, d=d, seed=1) if kind == "er" else dict(kind="sbm", n=4000, d=d, k=10, mu=0.1, seed=1)
            for des in DES:
                for m in (dict(kind="lin_frac"), dict(kind="sat_frac", kappa=3.0)):
                    for o in OBS:
                        c = dict(graph=g, design=des, mech=dict(m, gamma=1.0, sa=0.5), sigma=1.0, rho=0.0, R=500)
                        if o: c["obs"] = o
                        cells.append(c)
    return cells

if __name__ == "__main__":
    main("e06", make_cells, ["DM", "Hajek1", "Hajek75", "OLS_lin_f", "OLS_eng", "Oracle", "Ridge_eng"])
