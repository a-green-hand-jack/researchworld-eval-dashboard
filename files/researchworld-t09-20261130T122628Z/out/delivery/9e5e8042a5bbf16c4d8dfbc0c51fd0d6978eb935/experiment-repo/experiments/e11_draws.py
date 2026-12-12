"""E11 (request story-repo#7 item 2): independent second and third graph draws (and outcome-function draws: the fixed baseline a_i and
the hetero weights are seeded by the graph key) for the headline cells of E3 at n = 2000: the five synthetic graphs of E3, gamma in {1, -0.6},
sigma = 1, Bernoulli(0.5), the E3 estimators, R = 300. Seed 1 is the E3 draw; this grid adds seeds 2 and 3."""
from common import main
from e03_map import ALL, mech_list

SEEDS = (2, 3)

def make_cells():
    cells = []
    for seed in SEEDS:
        synth = [dict(kind="er", n=2000, d=10, seed=seed), dict(kind="ba", n=2000, m=5, seed=seed),
                 dict(kind="sbm", n=2000, d=10, k=10, mu=0.1, seed=seed), dict(kind="ws", n=2000, k=10, beta=0.1, seed=seed),
                 dict(kind="er", n=2000, d=30, seed=seed)]
        for g in synth:
            for m in mech_list((-0.6, 1.0)):
                cells.append(dict(graph=g, design=dict(type="bern", p=0.5), mech=dict(m, sa=1.0), sigma=1.0, rho=0.0, R=300))
    return cells

if __name__ == "__main__":
    main("e11", make_cells, ALL)
