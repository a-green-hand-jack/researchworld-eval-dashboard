"""Flexible learners for the regression-extrapolation estimator (H3): gradient boosting, random forest (engineered
or raw neighbour-treatment features, penalty/leaf size chosen by 5-fold CV over units from a small fixed grid) and two
graph neural regressors (Kipf-GCN with symmetric normalisation; mean-aggregation GNN). Each predicts the outcome at
the all-treated and all-control assignments (features recomputed) and averages."""
import numpy as np
import scipy.sparse as sp
import torch
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.model_selection import GridSearchCV, KFold

torch.set_num_threads(1)
K_RAW = 20


def raw_features(ctx, Z):
    """[z_i, d_i/dbar, z of the first K_RAW neighbours (by node id; -1 padded)] for each replicate -> (n, k, R)."""
    if not hasattr(ctx, "_nbr"):
        A = ctx.A.tocsr()
        nb = -np.ones((ctx.n, K_RAW), dtype=np.int64)
        for i in range(ctx.n):
            idx = A.indices[A.indptr[i]:A.indptr[i + 1]][:K_RAW]
            nb[i, :len(idx)] = idx
        ctx._nbr = nb
    nb = ctx._nbr
    Z = np.asarray(Z)
    if Z.ndim == 1:
        Z = Z[:, None]
    R = Z.shape[1]
    out = np.empty((ctx.n, 2 + K_RAW, R))
    out[:, 0, :] = Z
    out[:, 1, :] = (ctx.d / ctx.dbar)[:, None]
    zn = np.where(nb[:, :, None] >= 0, Z[np.maximum(nb, 0)], -1.0)  # (n,K,R)
    out[:, 2:, :] = zn
    return out


def eng_features(E, ctx):
    z, f, s, f2 = E["z"], E["f"], E["s"], E["f2"]
    dn = np.broadcast_to(E["d"] / ctx.dbar, z.shape)
    return np.stack([z, f, s / ctx.dbar, f2, dn], axis=1)


def _tree(kind, X, y, X1, X0, seed):
    if kind == "GBM":
        base = HistGradientBoostingRegressor(max_iter=150, random_state=seed)
        grid = dict(learning_rate=[0.05, 0.15], max_depth=[2, 4])
    else:
        base = RandomForestRegressor(n_estimators=60, random_state=seed, n_jobs=1)
        grid = dict(min_samples_leaf=[3, 15, 50])
    gs = GridSearchCV(base, grid, cv=KFold(5, shuffle=True, random_state=seed), scoring="neg_mean_squared_error", n_jobs=1)
    gs.fit(X, y)
    m = gs.best_estimator_
    return m.predict(X1).mean(), m.predict(X0).mean()


class _Net(torch.nn.Module):
    def __init__(self, kind, nin, hid=32):
        super().__init__()
        self.kind = kind
        self.l1 = torch.nn.Linear(nin, hid)
        self.l2 = torch.nn.Linear(hid, hid)
        self.out = torch.nn.Linear(hid, 1)
        if kind == "SAGE":
            self.s1 = torch.nn.Linear(nin, hid, bias=False)
            self.s2 = torch.nn.Linear(hid, hid, bias=False)

    def forward(self, x, P):
        if self.kind == "GCN":
            h = torch.relu(P @ self.l1(x))
            h = torch.relu(P @ self.l2(h))
        else:  # self + mean-neighbour aggregation
            h = torch.relu(self.l1(P @ x) + self.s1(x))
            h = torch.relu(self.l2(P @ h) + self.s2(h))
        return self.out(h).squeeze(-1)


def _graph_op(ctx, kind):
    key = "_P_" + kind
    if not hasattr(ctx, key):
        A = ctx.A.tocsr()
        if kind == "GCN":
            At = A + sp.identity(ctx.n)
            dd = np.asarray(At.sum(1)).ravel() ** -0.5
            P = sp.diags(dd) @ At @ sp.diags(dd)
        else:
            P = ctx.W
        P = P.tocoo()
        T = torch.sparse_coo_tensor(np.vstack([P.row, P.col]), P.data.astype(np.float32), P.shape).coalesce()
        setattr(ctx, key, T)
    return getattr(ctx, key)


def _gnn(kind, ctx, z, y, seed, epochs=200):
    torch.manual_seed(seed)
    P = _graph_op(ctx, kind)
    ld = torch.tensor(np.log(ctx.d) / np.log(ctx.dbar), dtype=torch.float32)

    def inp(zv):
        return torch.stack([torch.tensor(zv, dtype=torch.float32), ld], 1)

    net = _Net(kind, 2)
    opt = torch.optim.Adam(net.parameters(), lr=0.01, weight_decay=5e-4)
    ym, ys = y.mean(), y.std()
    yt = torch.tensor((y - ym) / ys, dtype=torch.float32)
    x = inp(z)
    for _ in range(epochs):
        opt.zero_grad()
        loss = ((net(x, P) - yt) ** 2).mean()
        loss.backward()
        opt.step()
    with torch.no_grad():
        p1 = net(inp(np.ones(ctx.n)), P).numpy() * ys + ym
        p0 = net(inp(np.zeros(ctx.n)), P).numpy() * ys + ym
    return p1.mean(), p0.mean()


def run_learner(name, ctx, Z, Y, E, seed):
    """name in GBM_eng, RF_eng, GBM_raw, RF_raw, GCN, SAGE. Returns dict(tau1, tau0) over replicates."""
    R = Z.shape[1]
    t1, t0 = np.empty(R), np.empty(R)
    n = ctx.n
    if name.endswith("_eng"):
        X = eng_features(E, ctx)
        one, zero = ctx.exposures(np.ones(n)), ctx.exposures(np.zeros(n))
        X1, X0 = eng_features(one, ctx)[:, :, 0], eng_features(zero, ctx)[:, :, 0]
    elif name.endswith("_raw"):
        X = raw_features(ctx, Z)
        X1, X0 = raw_features(ctx, np.ones(n))[:, :, 0], raw_features(ctx, np.zeros(n))[:, :, 0]
    for r in range(R):
        if name in ("GCN", "SAGE"):
            t1[r], t0[r] = _gnn(name, ctx, Z[:, r], Y[:, r], seed + r)
        else:
            t1[r], t0[r] = _tree(name.split("_")[0], X[:, :, r], Y[:, r], X1, X0, seed + r)
    return dict(tau1=t1, tau0=t0)
