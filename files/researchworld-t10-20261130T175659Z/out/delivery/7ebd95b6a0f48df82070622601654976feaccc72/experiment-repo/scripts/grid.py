"""E3 design, fixed BEFORE any E3 width/coverage result was computed (E1 label-side screen and E2a formula check only).

Pool = population (superpopulation simulation); each draw takes n+N rows without replacement from the pool,
the first n are 'labeled', the next N 'unlabeled'; truth = pool mean of Y.
Grid: n in N_GRID, N/n in RATIOS; a cell is dropped if n+N exceeds pool_cap(M) (0.1 M, or 0.2 M if M<2000).
Depth rule (set from the E1 screen, which never removes a dataset): every dataset gets the f-only methods at R_FONLY draws;
f+X columns (gradient boosting on (f, X)) only on the census sets (screen CI of D_rel excludes 0 there), at R_FX draws.
Coverage rule: a cell/method 'covers' (cov_ok) iff the 95% Wilson MC interval of the empirical coverage contains 0.95;
under-covering iff its upper end is < 0.95. Widths are ranked only among cov_ok cells (paper-repo / figtab-repo apply this flag).
Equivalence margin for the width ratio vs ppipp: +-2% (Outline §8).
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from pwci.data import DATASETS, load_raw, pool_cap

N_GRID = [30, 50, 100, 300, 1000]
RATIOS = [1, 3, 10, 100]
R_FONLY = 4000
R_FX = 1000
MARGIN = 0.02
SEED_BASE = 20261203
POOL_SIZE = {"forest": 1596, "galaxies": 16743, "alphafold": 10802, "gene_expression": 61150, "census_income": 380091,
             "census_healthcare": 318215, "census_education": 318215, "ballots": 1027, "plankton": 421238}
BINARY_Y = {"forest", "galaxies", "alphafold", "census_healthcare", "ballots", "plankton"}
FX_SETS = ["census_income", "census_healthcare", "census_education"]
ORDER = ["forest", "galaxies", "alphafold", "gene_expression", "census_income", "census_healthcare", "census_education", "ballots", "plankton"]


def cells(name):
    M = POOL_SIZE[name]
    cap = pool_cap(M)
    return [(n, n * r) for n in N_GRID for r in RATIOS if n + n * r <= cap]


if __name__ == "__main__":
    for d in ORDER:
        print(d, POOL_SIZE[d], pool_cap(POOL_SIZE[d]), cells(d))
