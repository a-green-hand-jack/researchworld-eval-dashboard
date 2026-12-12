# Development of the beta-hat estimator (dev cells only: (ln,K=3,TV=.10), (dir,K=3,TV=.10))
30 fresh datasets per cell (train 2000 / diag 2000), predictor as in `compconf.predictor`; error = mean of |mean beta-hat - beta_theory|
(theory: ln -> 1, dir -> 1/2) over the two dev cells. Grid: eps in {1e-3,1e-4}, nbins in {10,20}, pmax in {1,.5,.3,.2} (pmax = largest predicted
share used in the fit, added as a fourth estimator choice before any held-out run; the Brief lists eps, bins, clip).
Result: pmax=1 (all shares) is biased low for K=3 (ln .54, dir .33; the (1-p) factor bends the log-log slope);
pmax=0.2 gives ln .84-.86, dir .50-.54. Frozen: eps=1e-3, nbins=20, pmax=0.2, clip=[0.1,1]. Sorted table: `python3 experiments/dev_beta.py`.
