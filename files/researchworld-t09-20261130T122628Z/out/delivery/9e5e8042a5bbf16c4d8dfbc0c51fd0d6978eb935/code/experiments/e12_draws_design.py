"""E12 (request story-repo#7 item 2): independent second and third graph draws for the E4 design grid at n = 2000
(SBM, d in {6, 12, 24}, mu grid, six designs, five mechanisms, R = 300). Seed 1 is the E4 draw; this grid adds seeds 2 and 3."""
from common import main
from e04_design import DESIGNS, MECHS

def make_cells():
    cells = []
    for seed in (2, 3):
        for d in (6, 12, 24):
            for mu in (0.02, 0.05, 0.1, 0.2, 0.4, 0.75):
                g = dict(kind="sbm", n=2000, d=d, k=10, mu=mu, seed=seed)
                for des in DESIGNS:
                    for m in MECHS:
                        cells.append(dict(graph=g, design=des, mech=dict(m, gamma=1.0, sa=1.0), sigma=1.0, rho=0.0, R=300))
    return cells

if __name__ == "__main__":
    main("e12", make_cells, ["DM", "Hajek1", "Hajek75", "OLS_lin_f", "OLS_eng", "Oracle", "Ridge_eng"])
