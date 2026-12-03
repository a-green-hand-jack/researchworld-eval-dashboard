"""Modular (causal-learn utilities) vs. manually assembled causal pipelines.

Pipelines (all do: truth DAG -> truth CPDAG, PC discovery, SHD / adjacency P,R / arrow P,R):
  A   : causal-learn modular utilities (Dag, dag2cpdag, pc, SHD, AdjacencyConfusion, ArrowConfusion)
  B   : everything from scratch with numpy (own DAG->CPDAG, own Fisher-z PC, own metrics)
  B'  : manual graph handling + metrics (numpy) but causal-learn's pc() for discovery
        (isolates the effect of graph-ops/metrics utilities from the discovery implementation)
Usage: python exp_modular_vs_manual.py OUT_JSON
"""
import sys, json, time, itertools, os
import numpy as np
from scipy.stats import norm

from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.Dag import Dag
from causallearn.graph.SHD import SHD
from causallearn.graph.AdjacencyConfusion import AdjacencyConfusion
from causallearn.graph.ArrowConfusion import ArrowConfusion
from causallearn.utils.DAG2CPDAG import dag2cpdag
from causallearn.search.ConstraintBased.PC import pc
from causallearn.utils.cit import fisherz

ALPHA = 0.05
DATA_DIR = os.environ.get("CAUSAL_DATA_DIR", "/data/causal")


# ---------------------------------------------------------------- simulation
def simulate(d, n, avg_deg, seed):
    rng = np.random.default_rng(seed)
    perm = rng.permutation(d)
    p = avg_deg / (d - 1)
    A = np.zeros((d, d), int)  # A[i,j]=1: i->j
    for a in range(d):
        for b in range(a + 1, d):
            if rng.random() < p:
                A[perm[a], perm[b]] = 1
    W = A * rng.uniform(0.5, 1.5, (d, d)) * rng.choice([-1, 1], (d, d))
    X = np.zeros((n, d))
    for j in perm:
        X[:, j] = X @ W[:, j] + rng.normal(size=n)
    return A, X


# ---------------------------------------------------------------- Pipeline A
def pipeline_A(A, X, labels=None):
    t = {}
    t0 = time.perf_counter()
    d = A.shape[0]
    nodes = [GraphNode(f"X{i+1}") for i in range(d)]
    dag = Dag(nodes)
    for i, j in zip(*np.nonzero(A)):
        dag.add_directed_edge(nodes[i], nodes[j])
    truth = dag2cpdag(dag)
    t["setup"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    est = pc(X, ALPHA, fisherz, True, 0, 2, show_progress=False).G
    t["discovery"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    adj, arr = AdjacencyConfusion(truth, est), ArrowConfusion(truth, est)
    res = dict(shd=SHD(truth, est).get_shd(),
               adj_p=adj.get_adj_precision() if adj.get_adj_tp() + adj.get_adj_fp() else float("nan"),
               adj_r=adj.get_adj_recall() if adj.get_adj_tp() + adj.get_adj_fn() else float("nan"),
               arr_p=arr.get_arrows_precision(), arr_r=arr.get_arrows_recall())
    t["metrics"] = time.perf_counter() - t0
    t["total"] = sum(t.values())
    return t, res, est.graph


# ---------------------------------------------------------------- Pipeline B (manual)
# internal encoding: M[i,j]=1 and M[j,i]=0 -> i->j ; M[i,j]=M[j,i]=1 -> i--j
def _meek(M):
    d = M.shape[0]
    changed = True
    while changed:
        changed = False
        und = (M == 1) & (M.T == 1)
        dr = (M == 1) & (M.T == 0)
        adj = (M | M.T) == 1
        for b in range(d):
            for c in range(d):
                if b == c or not und[b, c]:
                    continue
                # R1: a->b, b--c, a !adj c => b->c
                a_list = np.nonzero(dr[:, b] & ~adj[:, c])[0]
                a_list = a_list[a_list != c]
                # R2: b->k->c , b--c => b->c
                r2 = np.any(dr[b, :] & dr[:, c])
                # R3: b--k1->c, b--k2->c, k1 !adj k2, b--c => b->c
                ks = np.nonzero(und[b, :] & dr[:, c])[0]
                r3 = any(not adj[k1, k2] for k1, k2 in itertools.combinations(ks, 2))
                if len(a_list) or r2 or r3:
                    M[c, b] = 0
                    changed = True
                    und = (M == 1) & (M.T == 1)
                    dr = (M == 1) & (M.T == 0)
    return M


def _orient_from(skel, sepset, d):
    M = skel.copy().astype(int)
    for z in range(d):
        nb = np.nonzero(skel[z])[0]
        for x, y in itertools.combinations(nb, 2):
            if not skel[x, y] and z not in sepset.get((x, y), ()):
                # x->z<-y, unless conflicting with a previously oriented opposite arrow
                if not (M[z, x] == 1 and M[x, z] == 0) and not (M[z, y] == 1 and M[y, z] == 0):
                    M[z, x] = 0
                    M[z, y] = 0
    return _meek(M)


def manual_cpdag(A):
    d = A.shape[0]
    skel = ((A + A.T) > 0).astype(int)
    sep = {}
    for z in range(d):
        pa = np.nonzero(A[:, z])[0]
        for x, y in itertools.combinations(pa, 2):
            if not skel[x, y]:
                sep[(x, y)] = None  # marks v-structure: z is in no sepset
    # a v-structure x->z<-y iff x,y non-adjacent parents of z; all other triples are non-colliders
    M = skel.copy()
    for z in range(d):
        for x, y in itertools.combinations(np.nonzero(A[:, z])[0], 2):
            if not skel[x, y]:
                M[z, x] = 0
                M[z, y] = 0
    return _meek(M)


def manual_pc(X, alpha):
    n, d = X.shape
    C = np.corrcoef(X, rowvar=False)
    skel = np.ones((d, d), int) - np.eye(d, dtype=int)
    sep = {}
    depth = 0
    while True:
        cur = skel.copy()
        any_testable = False
        for x in range(d):
            nbrs = np.nonzero(cur[x])[0]
            for y in nbrs:
                if not skel[x, y]:
                    continue
                cand = [v for v in nbrs if v != y]
                if len(cand) < depth:
                    continue
                any_testable = True
                for S in itertools.combinations(cand, depth):
                    idx = [x, y, *S]
                    P = np.linalg.pinv(C[np.ix_(idx, idx)])
                    r = np.clip(-P[0, 1] / np.sqrt(P[0, 0] * P[1, 1]), -0.999999, 0.999999)
                    stat = np.sqrt(n - len(S) - 3) * abs(0.5 * np.log((1 + r) / (1 - r)))
                    if 2 * (1 - norm.cdf(stat)) > alpha:
                        skel[x, y] = skel[y, x] = 0
                        sep[(x, y)] = sep[(y, x)] = set(S)
                        break
        if not any_testable:
            break
        depth += 1
    return _orient_from(skel, sep, d)


def manual_metrics(T, E):
    d = T.shape[0]
    iu = np.triu_indices(d, 1)
    shd = int(sum(1 for i, j in zip(*iu) if (T[i, j], T[j, i]) != (E[i, j], E[j, i])))
    ta, ea = ((T | T.T) == 1)[iu], ((E | E.T) == 1)[iu]
    tp, fp, fn = (ta & ea).sum(), (~ta & ea).sum(), (ta & ~ea).sum()
    Ta, Ea = (T == 1) & (T.T == 0), (E == 1) & (E.T == 0)  # arrowheads at column
    atp = (Ta & Ea).sum()
    return dict(shd=shd, adj_p=tp / (tp + fp) if tp + fp else float("nan"),
                adj_r=tp / (tp + fn) if tp + fn else float("nan"),
                arr_p=atp / Ea.sum() if Ea.sum() else float("nan"),
                arr_r=atp / Ta.sum() if Ta.sum() else float("nan"))


def cl_to_manual(G):  # causal-learn graph matrix -> internal encoding (generic numpy only)
    M = np.zeros_like(G, dtype=int)
    for i, j in zip(*np.nonzero(G)):
        if G[i, j] == -1 and G[j, i] == 1:
            M[i, j] = 1          # i->j
        elif G[i, j] == -1 and G[j, i] == -1:
            M[i, j] = 1          # undirected (set both via symmetry)
    return M


def pipeline_B(A, X, use_cl_discovery=False):
    t = {}
    t0 = time.perf_counter()
    truth = manual_cpdag(A)
    t["setup"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    if use_cl_discovery:
        G = pc(X, ALPHA, fisherz, True, 0, 2, show_progress=False).G.graph
        est = cl_to_manual(G)
    else:
        est = manual_pc(X, ALPHA)
    t["discovery"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    res = manual_metrics(truth, est)
    t["metrics"] = time.perf_counter() - t0
    t["total"] = sum(t.values())
    return t, res, est


def main(out):
    results = {"sim": [], "real": []}
    A0, X0 = simulate(10, 500, 2, 123)  # warm-up (imports, caches) so first config is not penalised
    for _ in range(2):
        pipeline_A(A0, X0); pipeline_B(A0, X0, False); pipeline_B(A0, X0, True)
    configs = [(10, 2), (20, 2), (50, 2), (100, 2), (20, 4), (50, 4)]
    n = 1000
    for (d, deg), seed in itertools.product(configs, range(5)):
        A, X = simulate(d, n, deg, seed)
        tA, rA, gA = pipeline_A(A, X)
        tB, rB, _ = pipeline_B(A, X, False)
        tBp, rBp, eBp = pipeline_B(A, X, True)
        # does manual CPDAG equal causal-learn's dag2cpdag?
        nodes = [GraphNode(f"X{i+1}") for i in range(d)]
        dag = Dag(nodes)
        for i, j in zip(*np.nonzero(A)):
            dag.add_directed_edge(nodes[i], nodes[j])
        cA = dag2cpdag(dag)
        cB = manual_cpdag(A)
        cpdag_equal = bool(np.array_equal(cl_to_manual(cA.graph) + cl_to_manual(cA.graph).T > 0, (cB + cB.T) > 0)
                           and np.array_equal(cl_to_manual(cA.graph) * (1 - cl_to_manual(cA.graph).T),
                                              cB * (1 - cB.T)))
        # does manual PC output equal causal-learn PC output?
        mA = cl_to_manual(gA)
        pc_equal = None  # filled below
        _, _, estB = pipeline_B(A, X, False)
        pc_equal = bool(np.array_equal(mA, estB))
        skel_equal = bool(np.array_equal((mA | mA.T), (estB | estB.T)))
        results["sim"].append(dict(d=d, deg=deg, n=n, seed=seed, A=tA, B=tB, Bp=tBp,
                                   resA=rA, resB=rB, resBp=rBp, cpdag_equal=cpdag_equal, pc_equal=pc_equal, skel_equal=skel_equal,
                                   metrics_agree_Bp_vs_A=all(
                                       (np.isnan(rA[k]) and np.isnan(rBp[k])) or abs(rA[k] - rBp[k]) < 1e-9 for k in rA)))
        print(d, deg, seed, "A %.3f B %.3f Bp %.3f" % (tA["total"], tB["total"], tBp["total"]),
              rA["shd"], rB["shd"], rBp["shd"], cpdag_equal, pc_equal, flush=True)
    # real datasets (no ground-truth graph shipped): timing + agreement of the two pipelines; the
    # "truth" slot is filled with a DAG from a PC run on the data is not meaningful, so only discovery
    # and metrics-vs-A-output agreement are compared.
    for name, f in [("sachs", "sachs.2005.continuous.txt"), ("boston_housing", "boston-housing.continuous.txt"),
                    ("airfoil", "airfoil-self-noise.continuous.txt")]:
        X = np.loadtxt(os.path.join(DATA_DIR, f), skiprows=1)
        d = X.shape[1]
        for rep in range(3):
            t0 = time.perf_counter()
            gA = pc(X, ALPHA, fisherz, True, 0, 2, show_progress=False).G.graph
            ta = time.perf_counter() - t0
            t0 = time.perf_counter()
            eB = manual_pc(X, ALPHA)
            tb = time.perf_counter() - t0
            results["real"].append(dict(dataset=name, d=d, n=X.shape[0], rep=rep, A_discovery=ta, B_discovery=tb,
                                        pc_equal=bool(np.array_equal(cl_to_manual(gA), eB)),
                                        n_edges_A=int((cl_to_manual(gA) | cl_to_manual(gA).T).sum() // 2)))
        print(name, results["real"][-1], flush=True)
    json.dump(results, open(out, "w"), indent=1, default=lambda o: None if o != o else float(o))


if __name__ == "__main__":
    main(sys.argv[1])
