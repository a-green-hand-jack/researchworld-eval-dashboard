"""Modular (causal-learn utilities) vs manual (numpy-from-scratch) causal pipelines.

Both pipelines: (1) build the ground-truth DAG, (2) convert to CPDAG, (3) run the same PC discovery
(timed separately; identical call), (4) compute SHD / adjacency & arrow precision/recall.
Steps 1,2,4 are the 'graph operations / utilities' under comparison.
"""
import sys, io, json, time, urllib.request
import numpy as np
sys.path.insert(0, ".")
from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.Dag import Dag
from causallearn.graph.SHD import SHD
from causallearn.graph.AdjacencyConfusion import AdjacencyConfusion
from causallearn.graph.ArrowConfusion import ArrowConfusion
from causallearn.utils.DAG2CPDAG import dag2cpdag
from causallearn.utils.Dataset import load_dataset
from causallearn.search.ConstraintBased.PC import pc
from causallearn.search.ScoreBased.GES import ges
from causallearn.utils.cit import fisherz

REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 5
OUT = sys.argv[2] if len(sys.argv) > 2 else "exp_bench/results.json"
T = time.perf_counter

# ---------------------------------------------------------------- simulation
def sim_dag(p, avg_deg, rng):
    order = rng.permutation(p)
    A = np.zeros((p, p), int)  # A[i,j]=1: i->j
    prob = avg_deg / (p - 1)
    for a in range(p):
        for b in range(a + 1, p):
            if rng.random() < prob:
                A[order[a], order[b]] = 1
    return A

def sim_data(A, n, rng):
    p = A.shape[0]
    W = A * rng.uniform(0.5, 1.0, A.shape) * rng.choice([-1, 1], A.shape)
    X = np.zeros((n, p))
    # topological order via repeated sources
    remaining = list(range(p)); done = []
    indeg = A.sum(0)
    order = []
    Ac = A.copy()
    while len(order) < p:
        for v in range(p):
            if v not in order and all(u in order for u in np.where(A[:, v])[0]):
                order.append(v)
    for v in order:
        X[:, v] = X @ W[:, v] + rng.normal(size=n)
    return X

# ---------------------------------------------------------------- Pipeline A (causal-learn utilities)
def graph_ops_A(A, est_G):
    t = {}
    t0 = T()
    nodes = [GraphNode(f"X{i+1}") for i in range(A.shape[0])]
    dag = Dag(nodes)
    for i, j in zip(*np.nonzero(A)):
        dag.add_directed_edge(nodes[i], nodes[j])
    t["build_truth"] = T() - t0
    t0 = T()
    cpdag = dag2cpdag(dag)
    t["dag2cpdag"] = T() - t0
    return cpdag, t

def metrics_A(truth, est):
    t0 = T()
    shd = SHD(truth, est).get_shd()
    adj = AdjacencyConfusion(truth, est)
    arr = ArrowConfusion(truth, est)
    m = dict(shd=int(shd), adj_prec=adj.get_adj_precision() if adj.get_adj_tp() + adj.get_adj_fp() else float("nan"),
             adj_rec=adj.get_adj_recall() if adj.get_adj_tp() + adj.get_adj_fn() else float("nan"),
             arr_prec=arr.get_arrows_precision(), arr_rec=arr.get_arrows_recall())
    return m, T() - t0

# ---------------------------------------------------------------- Pipeline B (manual numpy)
# Matrix convention identical to causal-learn output so the discovery output can be consumed directly:
# G[j,i]=1 & G[i,j]=-1  <=>  i->j ; G[i,j]=G[j,i]=-1 <=> i-j.
def dag_to_cpdag_manual(A):
    """Skeleton + v-structures + Meek rules R1-R3 (Meek 1995)."""
    p = A.shape[0]
    adj = (A | A.T).astype(bool)
    D = np.zeros((p, p), bool)  # D[i,j]: i->j oriented
    for k in range(p):
        pa = np.where(A[:, k])[0]
        for x in range(len(pa)):
            for y in range(x + 1, len(pa)):
                a, b = pa[x], pa[y]
                if not adj[a, b]:
                    D[a, k] = D[b, k] = True
    changed = True
    while changed:
        changed = False
        U = adj & ~D & ~D.T
        # R1: a->b, b-c, a,c nonadjacent => b->c
        R1 = (D.astype(int).T @ U.astype(int)) # [b,c] counts of a with a->b
        for b, c in zip(*np.nonzero(U)):
            if any(D[a, b] and not adj[a, c] and a != c for a in range(p)):
                D[b, c] = True; changed = True; break
        if changed: continue
        # R2: a->k->b, a-b => a->b
        for a, b in zip(*np.nonzero(U)):
            if np.any(D[a, :] & D[:, b]):
                D[a, b] = True; changed = True; break
        if changed: continue
        # R3: a-b, a-c, a-d, c->b, d->b, c,d nonadjacent => a->b
        for a, b in zip(*np.nonzero(U)):
            cs = np.where(U[a, :] & D[:, b])[0]
            for x in range(len(cs)):
                for y in range(x + 1, len(cs)):
                    if not adj[cs[x], cs[y]]:
                        D[a, b] = True; changed = True; break
                if changed: break
            if changed: break
    G = np.zeros((p, p), int)
    for i, j in zip(*np.nonzero(adj)):
        if D[i, j]:
            G[j, i] = 1; G[i, j] = -1
        elif not D[j, i]:
            G[i, j] = -1
    return G

def graph_ops_B(A, est_G):
    t = {}
    t0 = T()
    A = np.asarray(A, int)  # truth is already a matrix; nothing to assemble
    t["build_truth"] = T() - t0
    t0 = T()
    cp = dag_to_cpdag_manual(A)
    t["dag2cpdag"] = T() - t0
    return cp, t

def metrics_B(Gt, Ge):
    t0 = T()
    p = Gt.shape[0]
    iu = np.triu_indices(p)
    shd = int(np.sum((Gt[iu] != Ge[iu]) | (Gt.T[iu] != Ge.T[iu])))
    at, ae = (Gt != 0), (Ge != 0)
    iu1 = np.triu_indices(p, 1)
    tp = np.sum(at[iu1] & ae[iu1]); fp = np.sum(~at[iu1] & ae[iu1]); fn = np.sum(at[iu1] & ~ae[iu1])
    # arrowheads: arrow at j on edge i-j  <=>  G[j,i]==1
    Pt, Pe = (Gt == 1), (Ge == 1)
    atp = np.sum(Pt & Pe); afp = np.sum(~Pt & Pe); afn = np.sum(Pt & ~Pe)
    m = dict(shd=shd, adj_prec=tp / (tp + fp) if tp + fp else float("nan"),
             adj_rec=tp / (tp + fn) if tp + fn else float("nan"),
             arr_prec=atp / (atp + afp) if atp + afp else float("nan"),
             arr_rec=atp / (atp + afn) if atp + afn else float("nan"))
    return m, T() - t0

# ---------------------------------------------------------------- runs
def close(m1, m2):
    return all((np.isnan(m1[k]) and np.isnan(m2[k])) or abs(m1[k] - m2[k]) < 1e-9 for k in m1)

def run_sim(p, n, rep, seed):
    rng = np.random.default_rng(seed)
    A = sim_dag(p, 2.0, rng)
    X = sim_data(A, n, rng)
    # shared discovery step
    t0 = T(); cg = pc(X, 0.05, fisherz, show_progress=False, node_names=[f"X{i+1}" for i in range(p)]); t_pc = T() - t0
    est_G = cg.G
    rec = dict(kind="sim", p=p, n=n, rep=rep, edges=int(A.sum()), t_pc=t_pc)
    # Pipeline A
    tA0 = T()
    truthA, tA = graph_ops_A(A, est_G)
    mA, tmA = metrics_A(truthA, est_G)
    rec["A_total_graphops"] = T() - tA0
    rec["A_build"], rec["A_cpdag"], rec["A_metrics"] = tA["build_truth"], tA["dag2cpdag"], tmA
    # Pipeline B
    tB0 = T()
    truthB, tB = graph_ops_B(A, est_G)
    mB, tmB = metrics_B(truthB, est_G.graph)
    rec["B_total_graphops"] = T() - tB0
    rec["B_build"], rec["B_cpdag"], rec["B_metrics"] = tB["build_truth"], tB["dag2cpdag"], tmB
    rec["cpdag_identical"] = bool(np.array_equal(truthA.graph, truthB))
    rec["metrics_identical"] = close(mA, mB)
    rec["mA"], rec["mB"] = mA, mB
    return rec

# real datasets: local files in place of the download
LOCAL = {"sachs": "sachs.2005.continuous.txt", "boston_housing": "boston-housing.continuous.txt",
         "airfoil": "airfoil-self-noise.continuous.txt"}
class _Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass
_orig = urllib.request.urlopen
def _local_urlopen(url):
    return _Resp(open("/data/causal/" + url.split("/")[-1], "rb").read())

def run_real(name, rep):
    urllib.request.urlopen = _local_urlopen
    try:
        t0 = T(); Xa, labels = load_dataset(name); tA_load = T() - t0
    finally:
        urllib.request.urlopen = _orig
    t0 = T()
    raw = open("/data/causal/" + LOCAL[name]).read().splitlines()
    Xb = np.array([[float(v) for v in l.split("\t")] for l in raw[1:]]); tB_load = T() - t0
    assert np.array_equal(Xa, Xb)
    # No ground truth for real data: the reference graph is the GES (BIC) CPDAG, the estimate is PC.
    t0 = T(); ref = ges(Xa, node_names=labels)["G"]; t_ges = T() - t0
    t0 = T(); est = pc(Xa, 0.05, fisherz, show_progress=False, node_names=labels).G; t_pc = T() - t0
    mA, tmA = metrics_A(ref, est)
    mB, tmB = metrics_B(ref.graph, est.graph)
    return dict(kind="real", dataset=name, rep=rep, p=Xa.shape[1], n=Xa.shape[0], t_ges=t_ges, t_pc=t_pc,
                A_metrics=tmA, B_metrics=tmB, A_load=tA_load, B_load=tB_load,
                metrics_identical=close(mA, mB), mA=mA, mB=mB)

if __name__ == "__main__":
    # warm-up
    run_sim(10, 500, -1, 999)
    res = []
    for p in [10, 20, 50, 100]:
        for rep in range(REPS):
            r = run_sim(p, 1000, rep, 1000 * p + rep); res.append(r)
            print(f"p={p} rep={rep} PC={r['t_pc']:.2f}s A graphops={r['A_total_graphops']:.4f}s B={r['B_total_graphops']:.4f}s "
                  f"cpdag_same={r['cpdag_identical']} metrics_same={r['metrics_identical']} SHD={r['mA']['shd']}", flush=True)
    for name in LOCAL:
        for rep in range(REPS):
            r = run_real(name, rep); res.append(r)
            print(f"{name} rep={rep} A_metrics={r['A_metrics']:.5f}s B={r['B_metrics']:.5f}s same={r['metrics_identical']} {r['mA']}", flush=True)
    json.dump(res, open(OUT, "w"), indent=1)
