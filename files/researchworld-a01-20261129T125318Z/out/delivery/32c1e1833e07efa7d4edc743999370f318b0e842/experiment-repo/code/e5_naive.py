"""E5 and the targeting multiplier: exact optimum against developers that do not solve the problem exactly.
   python code/e5_naive.py <dataset> <N> <K targets> <clean 0|1> <out.csv>
For every target (rows 1..K of the board sorted by mean score), rule and cap in {('rel',0.1), ('top',1)}:
  k_opt, d_opt        exact breadth (tasks raised to their cap) and exact depth (least total points)  [invest.py]
  k_random            mean over 30 random task orders of the number of tasks raised (each to its cap) until the target is first
                      (inf if it never is; k_random_ok = share of orders that succeed)
  k_weakest           tasks raised in order of the target's largest deficit to the rule's own leader (hardest first)
  k_greedy            rule-aware greedy: add the task whose raise to its cap most improves the target's margin
                      over the best rival under the rule (margin is the rule's own aggregate difference)
  d_uniform_abs       least total points of an *untargeted* plan: the same increment u on every task (clipped at 1)
  d_opt_abs           exact least total points under the cap ('abs',) (any task up to the ceiling)
  multiplier          d_uniform_abs / d_opt_abs  (the targeting multiplier of the Brief)
Seed 5."""
import sys, time
import numpy as np, pandas as pd
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import invest as I, datasets
from run_grid import rules_for

RULES = ["min", "geo", "mean", "q25", "median", "q75", "borda", "plurality", "copeland"]
CAPS = [("rel", 0.1), ("top", 1)]
NPERM = 30

class Judge:
    """margin of target t with row y over the best rival under `rule` (> 0 iff strictly first); fast path for Copeland."""
    def __init__(self, X, t, rule):
        self.X, self.t, self.rule = X, t, rule
        self.O = np.delete(X, t, 0)
        if rule == "copeland":
            n1 = len(self.O); W = np.zeros((n1, n1))
            for j in range(X.shape[1]):
                W += I._tie_cmp(self.O[:, j][:, None], self.O[:, j][None, :])
            M = W - W.T; Wm = (M > 0) + 0.5 * (M == 0); np.fill_diagonal(Wm, 0); self.base = Wm.sum(1)
    def margin(self, y):
        if self.rule == "copeland":
            O = self.O; m = len(y)
            a = (I._tie_cmp(y[None, :], O)).sum(1); b = (I._tie_cmp(O, y[None, :])).sum(1)
            M = a - b; wt = (M > 0) + 0.5 * (M == 0); wo = (M < 0) + 0.5 * (M == 0)
            return wt.sum() - (self.base + wo).max()
        Y = self.X.copy(); Y[self.t] = y; a = I.aggregate(Y, self.rule)
        return a[self.t] - np.delete(a, self.t).max()

def run_order(J, x, c, order):
    y = x.copy()
    if J.margin(y) > I.TOL: return 0
    for i, j in enumerate(order, 1):
        y[j] = c[j]
        if J.margin(y) > I.TOL: return i
    return np.inf

def greedy(J, x, c):
    y = x.copy(); left = [j for j in range(len(x)) if c[j] > x[j]]; k = 0
    if J.margin(y) > I.TOL: return 0
    while left:
        best = None
        for j in left:
            z = y.copy(); z[j] = c[j]; mg = J.margin(z)
            if best is None or mg > best[0]: best = (mg, j)
        y[best[1]] = c[best[1]]; left.remove(best[1]); k += 1
        if best[0] > I.TOL: return k
    return np.inf

def uniform_depth(J, x):
    """least total points of the plan y = min(1, x + u) (same increment u on every task), by bisection on u."""
    if J.margin(x) > I.TOL: return 0.0
    y1 = np.minimum(1.0, x + 1.0)
    if J.margin(y1) <= I.TOL: return np.inf
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if J.margin(np.minimum(1.0, x + mid)) > I.TOL: hi = mid
        else: lo = mid
    return float((np.minimum(1.0, x + hi) - x).sum())

def main(ds, N, K, clean, out):
    N = None if N == "all" else int(N); K = int(K)
    df = datasets.load(ds, N, clean=clean == "1"); X = df.values; n, m = X.shape
    rules = {r: v for r, v in rules_for(m).items() if r in RULES}
    rng = np.random.default_rng(5); rows = []; t0 = time.time()
    for t in range(1, K + 1):
        x = X[t]
        for rname, rule in rules.items():
            J = Judge(X, t, rule); ag = I.aggregate(X, rule); o = np.delete(np.arange(n), t); lead = o[np.argmax(ag[o])]
            du = uniform_depth(J, x)
            try: dabs = I.depth(X, t, rule, ("abs",))
            except I.SolverLimit: dabs = np.nan
            dabs = np.inf if (dabs is None) else dabs
            for cap in CAPS:
                c = I.caps(X, t, cap)
                try: kopt = I.breadth(X, t, rule, cap); dopt = I.depth(X, t, rule, cap)
                except I.SolverLimit: kopt, dopt = np.nan, np.nan
                dopt = np.inf if dopt is None else dopt
                perm = [run_order(J, x, c, rng.permutation(m)) for _ in range(NPERM)]
                ok = [p for p in perm if np.isfinite(p)]
                weak = run_order(J, x, c, np.argsort(-(X[lead] - x), kind="stable"))
                rows.append(dict(dataset=ds, m=m, target=df.index[t], rank_mean=t + 1, rule=rname, cap=str(cap), k_opt=kopt, d_opt=dopt,
                                 k_random=np.mean(ok) if ok else np.inf, k_random_ok=len(ok) / NPERM, k_weakest=weak, k_greedy=greedy(J, x, c),
                                 d_uniform_abs=du, d_opt_abs=dabs, multiplier=(du / dabs if np.isfinite(du) and np.isfinite(dabs) and dabs > 1e-9 else np.nan)))
        print("target", t, round(time.time() - t0), "s", flush=True)
        pd.DataFrame(rows).to_csv(out, index=False)

if __name__ == "__main__":
    main(*sys.argv[1:6])
