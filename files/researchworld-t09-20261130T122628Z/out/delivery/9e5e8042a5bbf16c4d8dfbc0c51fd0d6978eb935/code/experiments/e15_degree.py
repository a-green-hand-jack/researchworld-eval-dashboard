"""E15 (E9 at two more mean degrees; request story-repo#7 item 4): the E9 grid (ER and SBM(mu = 0.1), mechanisms lin_frac, sat_frac kappa = 4, two_hop,
threshold theta = 0.5, sat_count c = 3, gamma in {1, -0.6}, n in {500, 2000, 8000, 32000}, R = 400) at d = 5 and d = 20."""
from common import main

ALL = ["DM", "OLS_lin_f", "OLS_eng", "Ridge_eng", "OLS_poly3", "Oracle"]
NS = (500, 2000, 8000, 32000)

def make_cells():
    mechs = [dict(kind="lin_frac"), dict(kind="sat_frac", kappa=4.0), dict(kind="two_hop"), dict(kind="threshold", theta=0.5),
             dict(kind="sat_count", count_scale=3.0)]
    cells = []
    for d in (5, 20):
        for gk in ("er", "sbm"):
            for m in mechs:
                for gam in (1.0, -0.6):
                    for n in NS:
                        g = dict(kind="er", n=n, d=d, seed=1) if gk == "er" else dict(kind="sbm", n=n, d=d, k=10, mu=0.1, seed=1)
                        cells.append(dict(graph=g, design=dict(type="bern", p=0.5), mech=dict(m, gamma=gam, sa=1.0), sigma=1.0, rho=0.0, R=400))
    return cells

if __name__ == "__main__":
    main("e15", make_cells, ALL)
