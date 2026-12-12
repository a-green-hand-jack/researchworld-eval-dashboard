"""P5 check: for a one-hot target y=e_j, which scores are functions of yhat_j alone (hence give exactly the LAC set)?
Method: random compositions yhat; for each pair with the same yhat_j (constructed by redistributing the remaining mass), compare scores."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, json
from cpc import scores as S
rng = np.random.default_rng(0); D = 5; n = 20000
out = {}
yh = rng.dirichlet(np.ones(D), n); j = 0
rest = rng.dirichlet(np.ones(D - 1) * 0.5, n)                    # a second, different allocation of the same remaining mass
yh2 = np.concatenate([yh[:, :1], rest * (1 - yh[:, :1])], 1); yh2 = np.clip(yh2, 1e-12, None); yh2 /= yh2.sum(1, keepdims=True)
yh2[:, 0] = yh[:, 0]; yh2[:, 1:] *= ((1 - yh[:, :1]) / yh2[:, 1:].sum(1, keepdims=True))
e = np.zeros((n, D)); e[:, j] = 1
for name, f in S.SCORES.items():
    a, b = f(e, yh, eps=1e-3), f(e, yh2, eps=1e-3)
    # monotone in yhat_j?  Spearman between score and -yhat_j
    from scipy.stats import spearmanr
    out[name] = dict(max_abs_diff_same_yhat_j=float(np.abs(a - b).max()), spearman_with_minus_yhat_j=float(spearmanr(a, -yh[:, 0])[0]))
    print(name, out[name])
json.dump(out, open("results/c5_p5_check.json", "w"), indent=1)
