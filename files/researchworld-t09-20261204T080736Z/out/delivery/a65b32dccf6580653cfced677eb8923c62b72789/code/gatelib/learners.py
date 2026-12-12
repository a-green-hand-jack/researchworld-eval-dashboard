"""E2: flexible learners for the corner contrast. Each learner fits y on (own treatment, exposure feature) -- or, for the graph nets, on the
treatment vector over the graph -- with an equal tuning budget (4 configurations, chosen on a random 25% validation split of units, then refit on
all units), and the estimate is mean_i [f_i(all treated) - f_i(all control)] evaluated at the two corners. Names: gbm_frac / gbm_count
(histogram gradient boosting on [z, fraction] / [z, count]), tree_frac / tree_count (one regression tree), gcn_mean / gcn_sum (two-layer GraphSAGE-type
network, mean vs sum neighbour aggregation; input = own treatment only, so the exposure is learnt from the graph)."""
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.tree import DecisionTreeRegressor

GBM_GRID = [dict(max_leaf_nodes=m, learning_rate=lr) for m in (4, 16) for lr in (0.05, 0.2)]
TREE_GRID = [dict(min_samples_leaf=m) for m in (10, 30, 100, 300)]
GCN_GRID = [dict(hidden=h, wd=wd) for h in (16, 32) for wd in (0.0, 1e-3)]
GCN_EPOCHS = 150

def _split(n, rng):
    perm = rng.permutation(n); k = n // 4
    return perm[k:], perm[:k]

def _tabular(make, grid, feat):
    def fit(inst, ex, y, corn, rng):
        X = feat(ex, inst); tr, va = _split(len(y), rng)
        best = min(grid, key=lambda cfg: np.mean((make(cfg).fit(X[tr], y[tr]).predict(X[va]) - y[va]) ** 2))
        m = make(best).fit(X, y)
        return float(np.mean(m.predict(feat(corn[1], inst)) - m.predict(feat(corn[0], inst))))
    return fit

def _frac(ex, inst): return np.column_stack([ex.z, ex.x])
def _count(ex, inst): return np.column_stack([ex.z, ex.c])

def _gcn(agg):
    import torch
    torch.set_num_threads(1)
    def fit(inst, ex, y, corn, rng):
        n = inst.n
        A = inst.A.tocoo()
        if agg == "mean": vals = A.data * inst.dinv[A.row]
        else: vals = A.data
        S = torch.sparse_coo_tensor(np.vstack([A.row, A.col]), vals.astype(np.float32), (n, n)).coalesce()
        yt = torch.tensor(y, dtype=torch.float32); ym = float(yt.mean()); ys = float(yt.std()) + 1e-8
        yt = (yt - ym) / ys
        tr, va = _split(n, rng)
        seed = int(rng.integers(2**31))
        def run(cfg, mask_idx):
            torch.manual_seed(seed)
            h = cfg["hidden"]
            W = [torch.nn.Linear(1, h), torch.nn.Linear(1, h, bias=False), torch.nn.Linear(h, h), torch.nn.Linear(h, h, bias=False), torch.nn.Linear(h, 1)]
            params = [p for w in W for p in w.parameters()]
            opt = torch.optim.Adam(params, lr=0.02, weight_decay=cfg["wd"])
            def fwd(z):
                z = z.view(-1, 1)
                h1 = torch.relu(W[0](z) + W[1](torch.sparse.mm(S, z)))
                h2 = torch.relu(W[2](h1) + W[3](torch.sparse.mm(S, h1)))
                return W[4](h2).view(-1)
            zt = torch.tensor(ex.z, dtype=torch.float32); idx = torch.tensor(mask_idx)
            for _ in range(GCN_EPOCHS):
                opt.zero_grad(); loss = torch.mean((fwd(zt)[idx] - yt[idx]) ** 2); loss.backward(); opt.step()
            return fwd
        best, bl = None, np.inf
        for cfg in GCN_GRID:
            f = run(cfg, tr)
            with torch.no_grad(): l = float(torch.mean((f(torch.tensor(ex.z, dtype=torch.float32))[torch.tensor(va)] - yt[torch.tensor(va)]) ** 2))
            if l < bl: best, bl = cfg, l
        f = run(best, np.arange(n))
        with torch.no_grad():
            return float((f(torch.ones(n)).mean() - f(torch.zeros(n)).mean()) * ys)
    return fit

LEARNERS = {
    "gbm_frac": _tabular(lambda c: HistGradientBoostingRegressor(max_iter=100, **c, random_state=0), GBM_GRID, _frac),
    "gbm_count": _tabular(lambda c: HistGradientBoostingRegressor(max_iter=100, **c, random_state=0), GBM_GRID, _count),
    "tree_frac": _tabular(lambda c: DecisionTreeRegressor(random_state=0, **c), TREE_GRID, _frac),
    "tree_count": _tabular(lambda c: DecisionTreeRegressor(random_state=0, **c), TREE_GRID, _count),
    "gcn_mean": None, "gcn_sum": None,
}
for _a in ("mean", "sum"): LEARNERS["gcn_" + _a] = _gcn(_a)

def factory(name, seed):
    """seed: int, fixed per (cell, rep, outcome) by the runner (stream 4); the validation split and network initialisation follow from it."""
    fit = LEARNERS[name]
    return lambda inst, ex, y, corn: fit(inst, ex, y, corn, np.random.default_rng(seed))
