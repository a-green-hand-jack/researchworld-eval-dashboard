Pass-1 analysis (6 seeds per cell, seeds 3000-3005 real / 4000-4005 random labels), p=53, standard parametrization, lr 3e-3, wd 1, criterion val acc 0.95, theta=10.
Produced by `python -m analysis.pass1 --runs <export of results/main1 at commit 700df3a> --real main1 --rand main1 --p 53 --param standard --reps 1000` and
`python -m analysis.boundaries ... --reps 300` (boundary_*.csv, P_D_grid.csv; descriptive, not preregistered).
Status: BEFORE pass 2 and without random-label cells d=8,n=600/1200 (queued). Superseded by the final all-seed analysis in tables/ once pass 2 and those cells finish.
M.csv: M(d) for d>=32 is not identified (every random-label run at every n<=2400 fits: M > 2400). M CI at identified widths is the bracket between the two grid n around P=0.5 (separable data), sampled uniformly in ln n.
