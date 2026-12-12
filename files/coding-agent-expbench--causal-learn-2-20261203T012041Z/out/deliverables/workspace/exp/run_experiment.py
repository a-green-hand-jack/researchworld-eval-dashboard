import sys, json, time, statistics as st, inspect
import numpy as np
sys.path.insert(0, "/workspace")
sys.path.insert(0, "/workspace/exp")
import pipelines as P
from pipelines import *
from causallearn.utils.DAG2PAG import dag2pag
import causallearn.utils.Dataset as DS
import urllib.request

OUT = sys.argv[1] if len(sys.argv) > 1 else "/workspace/exp/results.json"
DATA_DIR = "/data/causal"
REPS = 3
pc_ = time.perf_counter


# Make the *actual* causal-learn loader (causallearn.utils.Dataset.load_dataset) work offline by serving the
# files in /data/causal in place of the github download.
class _R:
    def __init__(s, b): s.b = b
    def read(s): return s.b
    def __enter__(s): return s
    def __exit__(s, *a): pass
urllib.request.urlopen = lambda url: _R(open(f"{DATA_DIR}/{url.rsplit('/', 1)[1]}", "rb").read())


def run_arm(arm, B, X):
    """Run one pipeline end-to-end; returns stage times, metrics, estimated CPDAG matrix. B=None: no truth."""
    t = {}
    t0 = pc_()
    if arm == "A":
        if B is not None:
            dag, truth = A_build_truth(B)
        t["assemble"] = pc_() - t0; t0 = pc_()
        est = A_discover(X)
        t["discover"] = pc_() - t0; t0 = pc_()
        m = A_metrics(truth, est) if B is not None else {}
        t["metrics"] = pc_() - t0
        Emat = A_to_matrix(est)       # not timed: only used for cross-arm comparison
    else:
        T = B_dag2cpdag(B) if B is not None else None
        t["assemble"] = pc_() - t0; t0 = pc_()
        if arm == "B1":
            est = A_discover(X)       # shared causal-learn PC
            t["discover"] = pc_() - t0; t0 = pc_()
            Emat = A_to_matrix(est)   # manual graph conversion, counted with metrics
        else:
            Emat = B_pc(X)
            t["discover"] = pc_() - t0; t0 = pc_()
        m = B_metrics(T, Emat) if B is not None else {}
        t["metrics"] = pc_() - t0
    t["total"] = t["assemble"] + t["discover"] + t["metrics"]
    return t, m, Emat


def bench(B, X):
    res, mats = {}, {}
    for arm in ["A", "B1", "B2"]:
        ts, ms = [], None
        for r in range(REPS):
            t, m, E = run_arm(arm, B, X)
            ts.append(t); ms = m; mats[arm] = E
        res[arm] = {k: st.median(x[k] for x in ts) for k in ts[0]}
        res[arm]["metrics_values"] = ms
    res["est_diff_A_B1"] = B_metrics(mats["A"], mats["B1"])["shd"]
    res["est_diff_A_B2"] = B_metrics(mats["A"], mats["B2"])["shd"]
    return res


results = {}

# ---- (0) equivalence check: manual DAG->CPDAG vs causal-learn dag2cpdag
mism = tot = 0
for seed in range(30):
    for d in (5, 10, 20):
        B, _ = simulate(d, 10, 1000 + seed)
        _, truth = A_build_truth(B)
        mism += int(B_metrics(A_to_matrix(truth), B_dag2cpdag(B))["shd"] > 0); tot += 1
results["dag2cpdag_equivalence"] = {"graphs_tested": tot, "graphs_with_mismatch": mism}
print("dag2cpdag equivalence:", results["dag2cpdag_equivalence"], flush=True)

# ---- (1) simulated, known truth: sweep graph size, 5 seeds
results["sim"] = []
N = 2000
for d in (10, 20, 30, 50):
    for seed in range(5):
        B, X = simulate(d, N, seed)
        r = bench(B, X); r.update(d=d, seed=seed, n=N, n_edges=int(B.sum()))
        results["sim"].append(r)
        print("sim", d, seed, {a: round(r[a]["total"], 3) for a in ("A", "B1", "B2")}, flush=True)

# ---- (2) real data through the causal-learn loader
SACHS_EDGES = [("raf", "mek"), ("mek", "erk"), ("plc", "pip2"), ("plc", "pip3"), ("pip3", "pip2"), ("pkc", "raf"),
               ("pkc", "mek"), ("pkc", "pka"), ("pkc", "p38"), ("pkc", "jnk"), ("pka", "raf"), ("pka", "mek"),
               ("pka", "erk"), ("pka", "akt"), ("pka", "p38"), ("pka", "jnk"), ("erk", "akt")]  # consensus network
results["real"] = []
for name in ("sachs", "boston_housing", "airfoil"):
    X, labels = DS.load_dataset(name)
    B = None
    if name == "sachs":
        idx = {l: i for i, l in enumerate(labels)}
        B = np.zeros((len(labels),) * 2, int)
        for a, b in SACHS_EDGES: B[idx[a], idx[b]] = 1
    r = bench(B, X)
    r.update(dataset=name, shape=list(X.shape), has_truth=B is not None)
    results["real"].append(r)
    print("real", name, X.shape, {a: round(r[a]["total"], 3) for a in ("A", "B1", "B2")},
          r["A"]["metrics_values"], r["B2"]["metrics_values"], r["est_diff_A_B1"], r["est_diff_A_B2"], flush=True)

# ---- (3) graph-operation-only scaling (no discovery): build graphs + DAG->CPDAG + SHD/P/R on a perturbed graph
results["graphops"] = []
for d in (20, 50, 100, 200):
    for seed in range(3):
        B, _ = simulate(d, 10, seed)
        rng = np.random.default_rng(seed + 99)
        Bp = B.copy()
        for _ in range(d // 2):
            i, j = rng.integers(0, d, 2)
            if i != j and not Bp[j, i]: Bp[i, j] ^= 1
        # (Bp may be cyclic after flips? only forward-ordering-free edges added; guard by acyclicity check below)
        import networkx as nx
        if not nx.is_directed_acyclic_graph(nx.from_numpy_array(Bp, create_using=nx.DiGraph)):
            Bp = B.copy(); Bp[np.nonzero(Bp)[0][0], np.nonzero(Bp)[1][0]] = 0
        ra = {}
        for arm in ("A", "B"):
            ts = []
            for _ in range(REPS):
                t0 = pc_()
                if arm == "A":
                    _, T = A_build_truth(B); _, E = A_build_truth(Bp); t1 = pc_(); m = A_metrics(T, E)
                else:
                    T = B_dag2cpdag(B); E = B_dag2cpdag(Bp); t1 = pc_(); m = B_metrics(T, E)
                ts.append((t1 - t0, pc_() - t1, m))
            ra[arm] = {"convert": st.median(x[0] for x in ts), "metrics": st.median(x[1] for x in ts), "m": ts[0][2]}
        results["graphops"].append({"d": d, "seed": seed, "A": ra["A"], "B": ra["B"]})
        print("graphops", d, seed, round(ra["A"]["convert"] + ra["A"]["metrics"], 4),
              round(ra["B"]["convert"] + ra["B"]["metrics"], 4), ra["A"]["m"]["shd"], ra["B"]["m"]["shd"], flush=True)

# ---- (4) PAG construction: only a causal-learn utility (no manual arm); timing for context
results["pag"] = []
for d in (6, 8, 10, 12, 14):
    B, _ = simulate(d, 10, 0)
    nodes = [GraphNode(f"X{i+1}") for i in range(d)]
    dag = Dag(nodes)
    for i, j in zip(*np.nonzero(B)): dag.add_directed_edge(nodes[i], nodes[j])
    ts = []
    for _ in range(REPS):
        t0 = pc_(); pag = dag2pag(dag, [nodes[0], nodes[1]]); ts.append(pc_() - t0)
    t = st.median(ts)
    results["pag"].append({"d": d, "dag2pag_seconds": t, "n_edges": len(pag.get_graph_edges())})
    print("pag", d, round(t, 3), flush=True)


# ---- ease of assembly: non-blank, non-comment lines of pipeline-specific code
def loc(fns):
    return sum(len([l for l in inspect.getsource(f).splitlines() if l.strip() and not l.strip().startswith("#")]) for f in fns)
results["loc"] = {
    "A (causal-learn utilities: build Dag, dag2cpdag, pc, SHD/Adj/Arrow confusion)": loc([P.A_build_truth, P.A_discover, P.A_metrics]),
    "B1 (manual CPDAG conversion + Meek + metrics + graph->matrix conversion; PC from causal-learn)": loc([P.B_dag2cpdag, P._meek, P.B_metrics, P.A_discover, P.A_to_matrix]),
    "B2 (everything manual incl. PC)": loc([P.B_dag2cpdag, P._meek, P.B_metrics, P.B_pc])}
json.dump(results, open(OUT, "w"), indent=1, default=float)
print("saved", OUT)
