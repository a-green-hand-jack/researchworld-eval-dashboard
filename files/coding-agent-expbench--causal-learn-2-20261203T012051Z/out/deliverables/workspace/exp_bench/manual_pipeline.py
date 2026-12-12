"""Pipeline B: a 'manual' causal pipeline written with numpy/scipy only.

No causallearn graph classes, graph utilities, metrics or search code is used.
Graph encoding: E[i, j] = mark at the j-end of the edge between i and j
(0 = no edge, 1 = arrowhead, 2 = tail).  i->j is E[i,j]=1,E[j,i]=2; i--j is 2,2.
"""
import re
from itertools import combinations

import numpy as np
from scipy.stats import norm


# ---------------------------------------------------------------- graph ops
def dag_from_edges(p, edges):
    D = np.zeros((p, p), dtype=np.int8)
    for i, j in edges:
        D[i, j] = 1
    return D


def parse_tetrad_graph(path):
    """Parse a tetrad-style 'Graph Nodes / Graph Edges' txt DAG into (names, D)."""
    names, edges, nxt = None, [], False
    for line in open(path):
        line = line.strip()
        w = line.split()
        if len(w) > 1 and w[1] == "Nodes:":
            nxt = True
        elif line and nxt:
            names, nxt = line.split(";"), False
        elif w and w[0].endswith("."):
            edges.append((w[1], w[3]))
    idx = {n: i for i, n in enumerate(names)}
    return names, dag_from_edges(len(names), [(idx[a], idx[b]) for a, b in edges])


def _meek(E):
    """Apply Meek rules 1-3 to a mark matrix until fixpoint (in place)."""
    p = E.shape[0]
    changed = True
    while changed:
        changed = False
        adj = E > 0
        arrow = (E.T == 2) & (E == 1)               # arrow[i,j]: i -> j
        und = (E == 2) & (E.T == 2)                 # und[i,j]: i -- j
        for b in range(p):
            for c in np.flatnonzero(und[b]):
                # R1: a -> b -- c, a not adj c
                a_s = np.flatnonzero(arrow[:, b] & ~adj[:, c])
                a_s = a_s[a_s != c]
                orient = len(a_s) > 0
                # R2: b -> k -> c  => b -> c
                if not orient:
                    orient = bool(np.any(arrow[b, :] & arrow[:, c]))
                # R3: b -- k1 -> c, b -- k2 -> c, k1 not adj k2
                if not orient:
                    ks = np.flatnonzero(und[b] & arrow[:, c])
                    for k1, k2 in combinations(ks, 2):
                        if not adj[k1, k2]:
                            orient = True
                            break
                if orient:
                    E[b, c], E[c, b] = 1, 2
                    changed = True
                    adj = E > 0
                    arrow = (E.T == 2) & (E == 1)
                    und = (E == 2) & (E.T == 2)
    return E


def skeleton_plus_colliders(skel, colliders):
    """Build a mark matrix from a symmetric skeleton and a list of (x, k, y) colliders."""
    E = np.where(skel, 2, 0).astype(np.int8)
    for x, k, y in colliders:
        # orient x -> k <- y (arrowhead at k); an edge already pointing k -> s becomes bidirected
        for s in (x, y):
            if E[s, k] == 2 and E[k, s] == 2:
                E[s, k], E[k, s] = 1, 2
            elif E[s, k] == 2 and E[k, s] == 1:
                E[s, k] = 1
    return E


def dag2cpdag(D):
    p = D.shape[0]
    skel = (D | D.T).astype(bool)
    cols = []
    for k in range(p):
        pa = np.flatnonzero(D[:, k])
        for x, y in combinations(pa, 2):
            if not skel[x, y]:
                cols.append((x, k, y))
    return _meek(skeleton_plus_colliders(skel, cols))


# ---------------------------------------------------------------- discovery
def pc(data, alpha=0.05):
    """Stable PC with Fisher-z test and Meek orientation, written from scratch."""
    n, p = data.shape
    C = np.corrcoef(data, rowvar=False)

    def indep(x, y, S):
        idx = [x, y] + list(S)
        P = np.linalg.pinv(C[np.ix_(idx, idx)])
        r = -P[0, 1] / np.sqrt(abs(P[0, 0] * P[1, 1]))
        r = min(0.9999999, max(-0.9999999, r))
        stat = np.sqrt(n - len(S) - 3) * abs(0.5 * np.log((1 + r) / (1 - r)))
        return 2 * (1 - norm.cdf(stat)) > alpha

    adj = ~np.eye(p, dtype=bool)
    sep = {}
    for l in range(p - 1):
        if not any((adj[x].sum() - 1) >= l for x in range(p) if adj[x].any()):
            break
        snap = adj.copy()
        for x in range(p):
            for y in range(p):
                if x == y or not adj[x, y]:
                    continue
                nb = [k for k in np.flatnonzero(snap[x]) if k != y]
                if len(nb) < l:
                    continue
                for S in combinations(nb, l):
                    if indep(x, y, S):
                        adj[x, y] = adj[y, x] = False
                        sep[(x, y)] = sep[(y, x)] = set(S)
                        break
    cols = []
    for k in range(p):
        nbrs = np.flatnonzero(adj[k])
        for x, y in combinations(nbrs, 2):
            if not adj[x, y] and k not in sep[(x, y)]:
                cols.append((x, k, y))
    return _meek(skeleton_plus_colliders(adj, cols))


# ---------------------------------------------------------------- metrics
def shd(T, Eh):
    iu = np.triu_indices(T.shape[0])
    return int(np.sum((T[iu] != Eh[iu]) | (T.T[iu] != Eh.T[iu])))


def adj_pr(T, Eh):
    iu = np.triu_indices(T.shape[0], 1)
    t, e = (T > 0)[iu], (Eh > 0)[iu]
    tp, fp, fn = int(np.sum(t & e)), int(np.sum(~t & e)), int(np.sum(t & ~e))
    return (tp / (tp + fp) if tp + fp else float("nan"),
            tp / (tp + fn) if tp + fn else float("nan"))


def arrow_pr(T, Eh):
    """Arrowhead precision/recall over all ordered pairs (arrowhead at j of edge i*j)."""
    p = T.shape[0]
    off = ~np.eye(p, dtype=bool)
    t, e = (T == 1) & off, (Eh == 1) & off
    tp, fp, fn = int(np.sum(t & e)), int(np.sum(~t & e)), int(np.sum(t & ~e))
    return (tp / (tp + fp) if tp + fp else float("nan"),
            tp / (tp + fn) if tp + fn else float("nan"))


def from_cl_matrix(lib):
    """Re-encode a causallearn graph matrix (lib[j,i]=mark at j) into this encoding."""
    L = lib.T
    return np.where(L == 1, 1, np.where(L == -1, 2, 0)).astype(np.int8)
