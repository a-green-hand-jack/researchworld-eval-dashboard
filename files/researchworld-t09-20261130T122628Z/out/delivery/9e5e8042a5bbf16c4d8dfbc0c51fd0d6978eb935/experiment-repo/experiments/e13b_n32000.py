"""E13b (request story-repo#15 via experiment-repo#15): does the Oracle's |bias| at n = 32000 on the E9 graphs recur on new graph draws?
The E13 cell (sat_count c = 3, Bernoulli(0.5), ER and SBM(k = 10, mu = 0.1), d = 10, R = 400, the E9 estimators) at n = 32000, the size of the E9 grid,
with graph seeds other than the seed 1 of E9 and E13. Seed 2: the four E13 cells (gamma in {1, -0.6}); seeds 3 and 4: gamma = 1 only
(the Oracle's rows do not depend on gamma and the two gamma cells of a graph share all draws, so gamma = -0.6 adds nothing for the Oracle).
Reading fixed before the run (story-repo#15): |bias| about 0.02 = a draw effect; about 0.00-0.007 = the setups differ; between = undecided."""
from common import main

ALL = ["DM", "OLS_lin_f", "OLS_eng", "Ridge_eng", "OLS_poly3", "Oracle"]

def make_cells():
    cells = []
    for seed, gams in ((2, (-0.6, 1.0)), (3, (1.0,)), (4, (1.0,))):
        for gk in ("sbm", "er"):
            for gam in gams:
                n = 32000
                g = dict(kind="er", n=n, d=10, seed=seed) if gk == "er" else dict(kind="sbm", n=n, d=10, k=10, mu=0.1, seed=seed)
                cells.append(dict(graph=g, design=dict(type="bern", p=0.5), mech=dict(kind="sat_count", count_scale=3.0, gamma=gam, sa=1.0), sigma=1.0, rho=0.0, R=400))
    return cells

if __name__ == "__main__":
    main("e13b", make_cells, ALL)
