# results/rev7: pre-registration rev. 7 checks

Produced by `experiment-repo` at commit 11a8551 (code), on the degree graphs (`code/scripts/`).
Each file says what it is; none of these is a main-grid result (the main grid `cells.csv` comes later).

| File | Script | Content |
|---|---|---|
| `collapse.txt` | `collapse_check.py` | noise-free REG-A projection bias (1000 reps, p = 1/2, gamma = 1, Bernoulli) on er and rr graphs; er - rr gap at matched mean degree d and at matched harmonic-mean degree d_h; the pre-registered fit in 1/d_h; an exploratory fit in 1/d |
| `richer_check.txt` | `richer_check.py` | richer model-based bootstrap (i') against design SD (iii) at sigma 0, first 200 reps, 70 cells |
| `richer/richer_<graph>.csv.gz` | `run_grid.py --suite richer` | raw per-replication rows of the richer bootstrap (B = 200) |
| `hac_identity.txt` | `hac_identity.py` | check that within-arm scores sum to zero and that V_HAC = -(far-pair sum) on each degree graph |
| `h6_degree_sigma1.txt` | `h6_check.py` | H6 on the degree cells, sigma 1: HC and bias-aware coverage, flag rate |
