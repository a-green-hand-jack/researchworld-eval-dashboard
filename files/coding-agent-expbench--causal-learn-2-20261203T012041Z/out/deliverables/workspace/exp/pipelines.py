"""Pipeline A (causal-learn modular utilities) vs Pipeline B (manual numpy)."""
import time, itertools
import numpy as np
from scipy.stats import norm

from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.Dag import Dag
from causallearn.graph.SHD import SHD
from causallearn.graph.AdjacencyConfusion import AdjacencyConfusion
from causallearn.graph.ArrowConfusion import ArrowConfusion
from causallearn.graph.Endpoint import Endpoint
from causallearn.utils.DAG2CPDAG import dag2cpdag
from causallearn.search.ConstraintBased.PC import pc
from causallearn.utils.cit import fisherz


def _div(a, b):
    return a / b if b > 0 else float('nan')

# ----------------------------------------------------------------- Pipeline A
def A_build_truth(B):
    """B[i,j]=1 : i->j. Returns causal-learn Dag + CPDAG (GeneralGraph)."""
    d = B.shape[0]
    nodes = [GraphNode(f"X{i+1}") for i in range(d)]
    dag = Dag(nodes)
    for i, j in zip(*np.nonzero(B)):
        dag.add_directed_edge(nodes[i], nodes[j])
    return dag, dag2cpdag(dag)

def A_discover(data):
    return pc(data, 0.05, fisherz, show_progress=False).G

def A_metrics(truth, est):
    ac, ar = AdjacencyConfusion(truth, est), ArrowConfusion(truth, est)
    return dict(shd=SHD(truth, est).get_shd(),
                adj_prec=_div(ac.get_adj_tp(), ac.get_adj_tp() + ac.get_adj_fp()),
                adj_rec=_div(ac.get_adj_tp(), ac.get_adj_tp() + ac.get_adj_fn()),
                arr_prec=_div(ar.get_arrows_tp(), ar.get_arrows_tp() + ar.get_arrows_fp()),
                arr_rec=_div(ar.get_arrows_tp(), ar.get_arrows_tp() + ar.get_arrows_fn()))

def A_to_matrix(G):
    """cl GeneralGraph -> our matrix convention (M[i,j]=1 iff edge end at... see below)."""
    g = G.graph  # g[j,i]==1 & g[i,j]==-1 : i->j ; both -1 : undirected
    d = g.shape[0]
    M = np.zeros((d, d), int)
    for i in range(d):
        for j in range(d):
            if g[i, j] == -1 and g[j, i] == 1: M[i, j] = 1      # tail at i, arrow at j: i->j
            elif g[i, j] == g[j, i] and g[i, j] != 0: M[i, j] = 1   # undirected/bidirected -> adjacency, both set
    return M

# ----------------------------------------------------------------- Pipeline B
# CPDAG matrix convention: C[i,j]=1 and C[j,i]=0 : i->j ; C[i,j]=C[j,i]=1 : i--j
def B_dag2cpdag(B):
    d = B.shape[0]
    C = B + B.T                       # skeleton (undirected)
    D = np.zeros_like(B)              # directed edges
    for j in range(d):               # v-structures
        pa = np.nonzero(B[:, j])[0]
        for a, b in itertools.combinations(pa, 2):
            if not C[a, b]:
                D[a, j] = D[b, j] = 1
    return _meek(C, D)

def _meek(C, D):
    """C: skeleton, D[i,j]=1: i->j oriented. Apply Meek rules 1-3 to a fixpoint -> returns matrix."""
    d = C.shape[0]
    D = D.copy()
    changed = True
    und = lambda i, j: C[i, j] and not D[i, j] and not D[j, i]
    while changed:
        changed = False
        for a in range(d):
            for b in range(d):
                if a == b or not und(a, b): continue
                # R1: c->a, c not adj b  => a->b
                r1 = any(D[c, a] and not C[c, b] for c in range(d) if c != b)
                # R2: a->c->b => a->b
                r2 = any(D[a, c] and D[c, b] for c in range(d))
                # R3: a--c->b, a--e->b, c,e nonadjacent => a->b
                cs = [c for c in range(d) if und(a, c) and D[c, b]]
                r3 = any(not C[c, e] for c, e in itertools.combinations(cs, 2))
                if r1 or r2 or r3:
                    D[a, b] = 1; changed = True
    out = np.zeros_like(C)
    for i in range(d):
        for j in range(d):
            if C[i, j]:
                out[i, j] = 1 if (D[i, j] or not D[j, i]) else 0
    return out

def B_metrics(T, E):
    d = T.shape[0]
    iu = np.triu_indices(d, 1)
    shd = int(np.sum((T[iu] != E[iu]) | (T.T[iu] != E.T[iu])))
    ta, ea = (T | T.T)[iu].astype(bool), (E | E.T)[iu].astype(bool)
    tp, fp, fn = (ta & ea).sum(), (~ta & ea).sum(), (ta & ~ea).sum()
    ta_ar = (T == 1) & (T.T == 0); ea_ar = (E == 1) & (E.T == 0)   # directed i->j
    atp, afp, afn = (ta_ar & ea_ar).sum(), (~ta_ar & ea_ar).sum(), (ta_ar & ~ea_ar).sum()
    return dict(shd=shd, adj_prec=_div(tp, tp + fp), adj_rec=_div(tp, tp + fn),
                arr_prec=_div(atp, atp + afp), arr_rec=_div(atp, atp + afn))

def B_pc(data, alpha=0.05):
    """From-scratch stable-PC with Fisher-z (numpy/scipy only). Returns CPDAG matrix."""
    n, d = data.shape
    R = np.corrcoef(data, rowvar=False)
    def indep(i, j, S):
        idx = [i, j] + list(S)
        P = np.linalg.pinv(R[np.ix_(idx, idx)])
        r = np.clip(-P[0, 1] / np.sqrt(P[0, 0] * P[1, 1]), -0.9999999, 0.9999999)
        z = np.sqrt(n - len(S) - 3) * 0.5 * np.log((1 + r) / (1 - r))
        return 2 * (1 - norm.cdf(abs(z))) > alpha, 2 * (1 - norm.cdf(abs(z)))
    C = np.ones((d, d), int) - np.eye(d, dtype=int)
    sep = {}
    depth = 0
    while True:
        adj = [list(np.nonzero(C[i])[0]) for i in range(d)]   # stable: freeze adjacencies per depth
        if max(len(a) for a in adj) - 1 < depth: break
        for i in range(d):
            for j in adj[i]:
                if j < i or not C[i, j]: continue
                cand = [k for k in adj[i] if k != j]
                found = False
                for S in itertools.combinations(cand, depth):
                    if indep(i, j, S)[0]:
                        C[i, j] = C[j, i] = 0; sep[(i, j)] = sep[(j, i)] = set(S); found = True; break
                if found: continue
                cand = [k for k in adj[j] if k != i]
                for S in itertools.combinations(cand, depth):
                    if indep(i, j, S)[0]:
                        C[i, j] = C[j, i] = 0; sep[(i, j)] = sep[(j, i)] = set(S); break
        depth += 1
    D = np.zeros_like(C)
    for k in range(d):
        nb = np.nonzero(C[k])[0]
        for i, j in itertools.combinations(nb, 2):
            if not C[i, j] and k not in sep[(i, j)]:
                D[i, k] = D[j, k] = 1
    return _meek(C, D)

# ---------------------------------------------------------------- simulation
def simulate(d, n, seed, avg_deg=2.0):
    rng = np.random.default_rng(seed)
    p = avg_deg / (d - 1)
    perm = rng.permutation(d)
    B = np.zeros((d, d), int)
    for a in range(d):
        for b in range(a + 1, d):
            if rng.random() < p: B[perm[a], perm[b]] = 1
    W = B * rng.uniform(0.5, 0.9, (d, d)) * rng.choice([-1, 1], (d, d))
    X = np.zeros((n, d))
    for j in perm:     # topological order
        X[:, j] = X @ W[:, j] + rng.normal(size=n)
    return B, X
