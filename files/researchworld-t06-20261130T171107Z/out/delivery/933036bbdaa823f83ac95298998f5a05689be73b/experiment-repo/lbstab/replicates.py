"""Replicate leaderboards for each design.  Every generator is deterministic given its seed."""
import numpy as np
import pandas as pd
from . import data

MT_CATEGORIES = {"writing": range(81, 91), "roleplay": range(91, 101), "reasoning": range(101, 111), "math": range(111, 121),
                 "coding": range(121, 131), "extraction": range(131, 141), "stem": range(141, 151), "humanities": range(151, 161)}


# ---------------- Arena-55k ----------------
class ArenaPool:
    """Arena-55k battles restricted to the `npool` most-battled models (label-independent choice)."""

    def __init__(self, npool=30):
        ds = data.arena55k()
        a, b = ds._pairs()
        self.items = ds.items
        self.a, self.b, self.y, self.cl = a, b, ds.y, ds.cluster
        tot = np.bincount(np.concatenate([a, b]), minlength=len(ds.items))
        self.pool = np.argsort(-tot)[:npool]
        self.ds = ds

    def board(self, models, idx, name):
        return data.build(name, self.a[idx], self.b[idx], self.y[idx], self.cl[idx], items_all=self.items)

    def grid_replicate(self, m, n, seed, tries=500):
        rng = np.random.default_rng(seed)
        for _ in range(tries):
            models = self.pool if m >= len(self.pool) else rng.choice(self.pool, m, replace=False)
            inm = np.zeros(len(self.items), bool); inm[models] = True
            idx = np.where(inm[self.a] & inm[self.b])[0]
            if len(idx) < n:
                continue
            idx = rng.choice(idx, n, replace=False)
            ds = self.board(models, idx, f"arena-grid-m{m}-n{n}")
            if ds.design.m == m and ds.n_components == 1:
                return ds
        return None

    def folds(self, K, seed):
        """K disjoint random folds assigned by prompt cluster."""
        rng = np.random.default_rng(seed)
        G = self.cl.max() + 1
        f = rng.integers(0, K, G)[self.cl]
        return [self.board(None, np.where(f == k)[0], f"arena-fold{k}") for k in range(K)]


# ---------------- NBA ----------------
def nba_seasons(min_teams=20, playoffs=False):
    n = pd.read_csv(f"{data.DATA}/nba/nbaallelo.csv", usecols=["game_id", "_iscopy", "year_id", "lg_id", "is_playoffs", "team_id", "opp_id", "game_location", "game_result"])
    # NBA games only: in 1968-1975 the file also holds ABA games, a separate league with no cross-league games
    g = n[(n._iscopy == 0) & (n.lg_id == "NBA") & (n.is_playoffs == (1 if playoffs else 0))]
    out = {}
    for yr, s in g.groupby("year_id"):
        items = sorted(set(s.team_id) | set(s.opp_id))
        if len(items) < min_teams:
            continue
        ix = {t: i for i, t in enumerate(items)}
        y = np.where(s.game_result == "W", 2, 0)
        home = s.game_location.map({"H": 1, "A": -1, "N": 0}).values
        out[int(yr)] = data.build(f"nba-{yr}", s.team_id.map(ix).values, s.opp_id.map(ix).values, y, np.arange(len(s)),
                                  home=home, items_all=items)
    return out


# ---------------- MT-Bench ----------------
def mt_boards(seed, n_keep=None):
    """One random human vote per (question, turn, pair) key, and the GPT-4 verdict on the same keys.
    Returns (human_ds, gpt4_ds).  n_keep: random subsample of keys (matched n)."""
    H, G, items = data.mtbench_keyed()
    rng = np.random.default_rng(seed)
    Hs = H.sample(frac=1.0, random_state=int(rng.integers(1 << 30))).drop_duplicates("key")
    keys = sorted(set(Hs.key) & set(G.key))
    if n_keep is not None and n_keep < len(keys):
        keys = list(rng.choice(keys, n_keep, replace=False))
    Hs = Hs[Hs.key.isin(keys)].sort_values("key"); Gs = G[G.key.isin(keys)].drop_duplicates("key").sort_values("key")
    cl = {q: i for i, q in enumerate(sorted(set(Hs.q)))}
    def mk(df, nm):
        return data.build(nm, df.lo.values, df.hi.values, df.y.values, df.q.map(cl).values, items_all=items)
    return mk(Hs, "mt-human"), mk(Gs, "mt-gpt4")


def mt_full_human(category=None):
    H, G, items = data.mtbench_keyed()
    if category is not None:
        H = H[H.q.isin(list(MT_CATEGORIES[category]))]
    cl = {q: i for i, q in enumerate(sorted(set(H.q)))}
    return data.build("mt-human-all" + (f"-{category}" if category else ""), H.lo.values, H.hi.values, H.y.values, H.q.map(cl).values, items_all=items)


def question_bootstrap_votes(ds, rng):
    """Index of votes of clusters resampled with replacement, with new cluster ids."""
    G = int(ds.cluster.max()) + 1
    draw = rng.integers(0, G, G)
    order = np.argsort(ds.cluster, kind="stable")
    starts = np.searchsorted(ds.cluster[order], np.arange(G + 1))
    idx = np.concatenate([order[starts[g]:starts[g + 1]] for g in draw])
    new = np.concatenate([np.full(starts[g + 1] - starts[g], j) for j, g in enumerate(draw)])
    return idx, new


def resampled(ds, rng, name=None):
    idx, new = question_bootstrap_votes(ds, rng)
    a, b = ds._pairs()
    return data.build(name or ds.name, a[idx], b[idx], ds.y[idx], new, home=ds._home()[idx] if ds.design.p > ds.design.m else None,
                      items_all=ds.items), idx, new


def twin(ds, rng):
    """Parametric reference ('BT twin'): same design, same cells, same votes per cell and same cluster ids, outcomes
    re-drawn from the fitted model: tie with the observed per-cell tie fraction, otherwise first side wins with
    probability sigma(x.beta_hat).  Contains no overdispersion, no vote dependence, no model misspecification."""
    from scipy.special import expit
    from . import bt
    cnt = ds.counts()
    beta, _ = bt.fit(ds.design, cnt)
    p = expit(ds.design.X @ beta)
    N = cnt.sum(1)
    tf = np.where(N > 0, cnt[:, 1] / np.maximum(N, 1), 0.0)
    c = ds.cell
    tie = rng.random(ds.n) < tf[c]
    win = rng.random(ds.n) < p[c]
    y = np.where(tie, 1, np.where(win, 2, 0))
    t = data.Dataset(ds.name + "-twin", ds.items, ds.design, ds.cell, y, ds.cluster, ds.meta)
    return t
