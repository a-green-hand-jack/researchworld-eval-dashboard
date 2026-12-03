"""Pipeline A (causal-learn modular utilities) vs Pipeline B (manual numpy) -- time & result comparison."""
import sys, time, json, io, os, urllib.request
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from causallearn.search.ConstraintBased.PC import pc
from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.Dag import Dag
from causallearn.graph.SHD import SHD
from causallearn.graph.AdjacencyConfusion import AdjacencyConfusion
from causallearn.graph.ArrowConfusion import ArrowConfusion
from causallearn.utils.DAG2CPDAG import dag2cpdag
import causallearn.utils.Dataset as DS

DATA_DIR = "/data/causal"
FILES = {"sachs": "sachs.2005.continuous.txt", "boston_housing": "boston-housing.continuous.txt",
         "airfoil": "airfoil-self-noise.continuous.txt"}

# ---- offline stand-in for the URL fetch inside causallearn.utils.Dataset.load_dataset ----
class _Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False
def _fake_urlopen(url):
    for f in FILES.values():
        if url.endswith(f):
            return _Resp(open(os.path.join(DATA_DIR, f), "rb").read())
    raise ValueError(url)
urllib.request.urlopen = _fake_urlopen

# ======================= Pipeline B: manual implementations =======================
def manual_dag2cpdag(A):
    """A[i,j]=1 for i->j. Returns causal-learn-encoded matrix (G[j,i]=1,G[i,j]=-1 for i->j; -1/-1 undirected)."""
    d = A.shape[0]
    adj = (A + A.T) > 0
    dirm = np.zeros((d, d), bool)  # dirm[i,j]: i->j directed in pattern
    und = adj.copy()
    # v-structures
    for k in range(d):
        pa = np.flatnonzero(A[:, k])
        for a in range(len(pa)):
            for b in range(a + 1, len(pa)):
                i, j = pa[a], pa[b]
                if not adj[i, j]:
                    for p in (i, j):
                        dirm[p, k] = True; und[p, k] = und[k, p] = False
    changed = True
    while changed:  # Meek rules 1-3
        changed = False
        for a in range(d):
            for b in range(d):
                if not und[a, b]: continue
                orient = False
                # R1: c->a, c,b nonadjacent
                if np.any(dirm[:, a] & ~adj[:, b] & (np.arange(d) != b)): orient = True
                # R2: a->c->b
                elif np.any(dirm[a, :] & dirm[:, b]): orient = True
                # R3: a-c->b, a-e->b, c,e nonadjacent
                else:
                    cs = np.flatnonzero(und[a, :] & dirm[:, b])
                    for x in range(len(cs)):
                        for y in range(x + 1, len(cs)):
                            if not adj[cs[x], cs[y]]: orient = True
                if orient:
                    dirm[a, b] = True; und[a, b] = und[b, a] = False; changed = True
    G = np.zeros((d, d), int)
    G[und] = -1
    G[dirm] = -1; G[dirm.T] = 1
    return G

def manual_metrics(T, E):
    """T, E: causal-learn-encoded matrices. Returns shd, adj prec/rec, arrow prec/rec."""
    iu = np.triu_indices(T.shape[0])
    shd = int(np.sum((T[iu] != E[iu]) | (T.T[iu] != E.T[iu])))
    tadj, eadj = (T != 0) | (T.T != 0), (E != 0) | (E.T != 0)
    u = np.triu_indices(T.shape[0], 1)
    tp = np.sum(tadj[u] & eadj[u]); fp = np.sum(eadj[u] & ~tadj[u]); fn = np.sum(tadj[u] & ~eadj[u])
    ta, ea = (T == 1), (E == 1)
    atp = np.sum(ta & ea); afp = np.sum(ea & ~ta); afn = np.sum(ta & ~ea)
    div = lambda a, b: a / b if b else float("nan")
    return dict(shd=shd, adj_prec=div(tp, tp + fp), adj_rec=div(tp, tp + fn),
                arr_prec=div(atp, atp + afp), arr_rec=div(atp, atp + afn))

# ======================= Pipeline A: causal-learn utilities =======================
def A_metrics(Tg, Eg):
    ac, ar = AdjacencyConfusion(Tg, Eg), ArrowConfusion(Tg, Eg)
    div = lambda a, b: a / b if b else float("nan")
    return dict(shd=SHD(Tg, Eg).get_shd(),
                adj_prec=div(ac.get_adj_tp(), ac.get_adj_tp() + ac.get_adj_fp()),
                adj_rec=div(ac.get_adj_tp(), ac.get_adj_tp() + ac.get_adj_fn()),
                arr_prec=div(ar.get_arrows_tp(), ar.get_arrows_tp() + ar.get_arrows_fp()),
                arr_rec=div(ar.get_arrows_tp(), ar.get_arrows_tp() + ar.get_arrows_fn()))

def run_pc(X):
    return pc(X, 0.05, "fisherz", show_progress=False, node_names=[f"X{i}" for i in range(X.shape[1])])

def simulate(d, n, deg, rng):
    perm = rng.permutation(d)
    A = np.zeros((d, d), int)
    p = min(1.0, deg / (d - 1))
    for i in range(d):
        for j in range(i + 1, d):
            if rng.random() < p: A[perm[i], perm[j]] = 1
    W = A * rng.uniform(0.5, 1.5, (d, d)) * rng.choice([-1, 1], (d, d))
    X = np.zeros((n, d))
    for j in perm:
        X[:, j] = X @ W[:, j] + rng.normal(size=n)
    return A, X

def timed(f, *a):
    t = time.perf_counter(); r = f(*a); return r, time.perf_counter() - t

# ---------- experiment 1: simulated data with known DAG (truth -> CPDAG, compare with PC output) ----------
def sim_trial(d, n, deg, seed):
    rng = np.random.default_rng(seed)
    A, X = simulate(d, n, deg, rng)
    names = [f"X{i}" for i in range(d)]
    out = {}
    cps = [None, None]
    def runA():
        t0 = time.perf_counter()
        nodes = [GraphNode(s) for s in names]
        dag = Dag(nodes)
        for i, j in zip(*np.nonzero(A)): dag.add_directed_edge(nodes[i], nodes[j])
        cps[0] = dag2cpdag(dag)
        t1 = time.perf_counter()
        cgA = run_pc(X)
        t2 = time.perf_counter()
        mA = A_metrics(cps[0], cgA.G)
        t3 = time.perf_counter()
        out["A"] = dict(graph=t1 - t0, pc=t2 - t1, metrics=t3 - t2, total=t3 - t0, m=mA)
    def runB():
        t0 = time.perf_counter()
        cps[1] = Gt = manual_dag2cpdag(A)
        t1 = time.perf_counter()
        cgB = run_pc(X)
        t2 = time.perf_counter()
        mB = manual_metrics(Gt, cgB.G.graph)
        t3 = time.perf_counter()
        out["B"] = dict(graph=t1 - t0, pc=t2 - t1, metrics=t3 - t2, total=t3 - t0, m=mB)
    for fn in ((runA, runB) if seed % 2 == 0 else (runB, runA)): fn()  # alternate order to avoid warm-up/order bias
    # consistency of the intermediate CPDAG
    out["cpdag_equal"] = bool(np.array_equal(cps[1], cps[0].graph))
    return out

# ---------- experiment 2: real datasets (no ground truth in repo): reference = PC on full data, estimate = PC on 50% subsample ----------
def real_trial(name, seed):
    out = {}
    t0 = time.perf_counter()
    XA, labels = DS.load_dataset(name)
    tA_load = time.perf_counter() - t0
    t0 = time.perf_counter()
    XB = np.loadtxt(os.path.join(DATA_DIR, FILES[name]), skiprows=1)
    tB_load = time.perf_counter() - t0
    assert np.allclose(XA, XB)
    rng = np.random.default_rng(seed)
    sub = rng.choice(XB.shape[0], XB.shape[0] // 2, replace=False)
    ref = run_pc(XB); est = run_pc(XB[sub])
    t0 = time.perf_counter(); mA = A_metrics(ref.G, est.G); tA = time.perf_counter() - t0
    t0 = time.perf_counter(); mB = manual_metrics(ref.G.graph, est.G.graph); tB = time.perf_counter() - t0
    return dict(A=dict(load=tA_load, metrics=tA, m=mA), B=dict(load=tB_load, metrics=tB, m=mB), shape=XB.shape)

def main():
    quick = "--quick" in sys.argv
    reps = 3
    results = {"sim": [], "real": []}
    configs = [(10, 1000, 2), (20, 1000, 3), (50, 1000, 3)] if quick else \
              [(10, 1000, 2), (20, 1000, 3), (50, 1000, 3), (100, 1000, 3)]
    # warm-up
    sim_trial(8, 200, 2, 999)
    print("== Simulated linear-Gaussian DAGs (PC, fisherz, alpha=.05) ==")
    for d, n, deg in configs:
        trials = [sim_trial(d, n, deg, s) for s in range(reps)]
        results["sim"].append(dict(d=d, n=n, deg=deg, trials=trials))
        f = lambda k, f_: np.mean([t[k][f_] for t in trials])
        same = all(t["A"]["m"] == t["B"]["m"] or
                   all((np.isnan(t["A"]["m"][k]) and np.isnan(t["B"]["m"][k])) or t["A"]["m"][k] == t["B"]["m"][k] for k in t["A"]["m"])
                   for t in trials)
        print(f"d={d:4d} | A: graph+cpdag {f('A','graph')*1e3:8.2f}ms metrics {f('A','metrics')*1e3:8.2f}ms pc {f('A','pc'):7.3f}s total {f('A','total'):7.3f}s"
              f" | B: graph+cpdag {f('B','graph')*1e3:8.2f}ms metrics {f('B','metrics')*1e3:8.3f}ms pc {f('B','pc'):7.3f}s total {f('B','total'):7.3f}s"
              f" | cpdag_equal={all(t['cpdag_equal'] for t in trials)} metrics_identical={same}"
              f" | SHD(A)={np.mean([t['A']['m']['shd'] for t in trials]):.1f} SHD(B)={np.mean([t['B']['m']['shd'] for t in trials]):.1f}")
    print("== Real datasets (reference = PC on full data, estimate = PC on random half) ==")
    for name in FILES:
        rs = [real_trial(name, s) for s in range(reps)]
        results["real"].append(dict(name=name, trials=rs))
        g = lambda k, f_: np.mean([r[k][f_] for r in rs])
        same = all(all((np.isnan(r["A"]["m"][k]) and np.isnan(r["B"]["m"][k])) or r["A"]["m"][k] == r["B"]["m"][k] for k in r["A"]["m"]) for r in rs)
        print(f"{name:15s} shape={rs[0]['shape']} | A metrics {g('A','metrics')*1e3:.3f}ms load {g('A','load')*1e3:.2f}ms | B metrics {g('B','metrics')*1e3:.4f}ms load {g('B','load')*1e3:.2f}ms"
              f" | metrics_identical={same} SHD={np.mean([r['A']['m']['shd'] for r in rs]):.1f}")
    json.dump(results, open("exp_results.json", "w"), default=float, indent=1)

if __name__ == "__main__":
    main()
