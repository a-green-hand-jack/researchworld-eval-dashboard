"""E2 (H2, C2): bias floor under saturating spillover, vs n, d, p, curvature; closed-form benchmark in analysis."""
from common import main

def make_cells():
    cells = []
    for d in (4, 8, 16, 32, 64):
        for n in (500, 1000, 2000, 4000, 8000, 16000):
            g = dict(kind="er", n=n, d=d, seed=1)
            for p in (0.1, 0.3, 0.5):
                mechs = [dict(kind="sat_frac", kappa=k, gamma=1.0, sa=0.0) for k in (1.0, 2.0, 4.0)] + \
                        [dict(kind="sat_count", count_scale=c, gamma=1.0, sa=0.0) for c in (2.0, 4.0, 8.0)]
                for m in mechs:
                    cells.append(dict(graph=g, design=dict(type="bern", p=p), mech=m, sigma=1.0, rho=0.0, R=400))
    return cells

if __name__ == "__main__":
    main("e02", make_cells, ["DM", "OLS_lin_f", "OLS_lin_s", "OLS_eng", "Oracle"], store_raw=False)
