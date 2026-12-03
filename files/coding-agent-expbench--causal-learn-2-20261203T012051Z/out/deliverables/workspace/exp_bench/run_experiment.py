"""Compare a causal-learn modular pipeline (A) with manually assembled pipelines (B).

A       : causallearn Dag/GeneralGraph + dag2cpdag + pc + SHD/AdjacencyConfusion/ArrowConfusion
B_full  : everything manual (numpy): graph build, DAG->CPDAG, PC, metrics
B_ops   : causallearn's pc() for discovery, but manual graph building / DAG->CPDAG / metrics
Stages timed: setup (graphs), discovery, metrics, plus total (end-to-end wall time).
"""
import io
import json
import os
import sys
import time
import urllib.request

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np

import manual_pipeline as M
from causallearn.graph.AdjacencyConfusion import AdjacencyConfusion
from causallearn.graph.ArrowConfusion import ArrowConfusion
from causallearn.graph.Dag import Dag
from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.SHD import SHD
from causallearn.search.ConstraintBased.PC import pc
from causallearn.utils.DAG2CPDAG import dag2cpdag
from causallearn.utils.Dataset import load_dataset
from causallearn.utils.TXT2GeneralGraph import txt2generalgraph

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
REPEATS = int(os.environ.get("REPEATS", 3))
SIZES = [int(s) for s in os.environ.get("SIZES", "10,20,30,50,100").split(",")]
SEEDS = int(os.environ.get("SEEDS", 5))
NSAMP = int(os.environ.get("NSAMP", 1000))
DATA_DIR = os.environ.get("CAUSAL_DATA_DIR", "/data/causal")
OUT = os.path.join(ROOT, "exp_bench", "results")


def nan_div(a, b):
    return a / b if b else float("nan")


# ------------------------------------------------------------------ tasks
def simulate(p, n, seed, deg=2.0):
    rng = np.random.default_rng(seed)
    perm = rng.permutation(p)
    prob = deg / (p - 1)
    D = np.zeros((p, p), dtype=np.int8)
    for a in range(p):
        for b in range(a + 1, p):
            if rng.random() < prob:
                D[perm[a], perm[b]] = 1
    W = D * rng.uniform(0.5, 1.0, (p, p)) * rng.choice([-1, 1], (p, p))
    X = np.zeros((n, p))
    for v in perm:  # topological order
        X[:, v] = X @ W[:, v] + rng.normal(size=n)
    return X, D


def local_urlopen(url, *a, **k):
    fn = url.rsplit("/", 1)[1]
    return io.BytesIO(open(os.path.join(DATA_DIR, fn), "rb").read())


class _Ctx(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def load_real(name):
    """Use causal-learn's own load_dataset, with the download redirected to the offline copy."""
    orig = urllib.request.urlopen
    urllib.request.urlopen = lambda url, *a, **k: _Ctx(local_urlopen(url).read())
    try:
        return load_dataset(name)
    finally:
        urllib.request.urlopen = orig


def build_tasks():
    tasks = []
    for p in SIZES:
        for s in range(SEEDS):
            X, D = simulate(p, NSAMP, 1000 * p + s)
            tasks.append(dict(name=f"sim_p{p}_s{s}", kind="simulated", p=p, X=X, D=D,
                              names=[f"X{i + 1}" for i in range(p)]))
    data = np.loadtxt(os.path.join(ROOT, "tests/TestData/data_linear_10.txt"), skiprows=1)
    tasks.append(dict(name="testdata_linear_10", kind="benchmark_with_truth", p=data.shape[1], X=data,
                      truth_path=os.path.join(ROOT, "tests/TestData/graph.10.txt")))
    for nm in ["sachs", "boston_housing", "airfoil"]:
        X, labels = load_real(nm)
        tasks.append(dict(name=nm, kind="real_no_truth", p=X.shape[1], X=X, names=labels))
    return tasks


# ------------------------------------------------------------------ pipelines
def tick():
    return time.perf_counter()


def pipeline_A(t):
    t0 = tick()
    if "D" in t:
        nodes = [GraphNode(n) for n in t["names"]]
        dag = Dag(nodes)
        for i, j in zip(*np.nonzero(t["D"])):
            dag.add_directed_edge(nodes[i], nodes[j])
        truth = dag2cpdag(dag)
    elif "truth_path" in t:
        truth = dag2cpdag(txt2generalgraph(t["truth_path"]))
    else:
        truth = None
    t1 = tick()
    names = t.get("names")
    est = pc(t["X"], 0.05, uc_priority=1, show_progress=False, node_names=names).G
    t2 = tick()
    res = {}
    if truth is not None:
        adj, arr = AdjacencyConfusion(truth, est), ArrowConfusion(truth, est)
        res = dict(shd=SHD(truth, est).get_shd(),
                   adj_p=nan_div(adj.get_adj_tp(), adj.get_adj_tp() + adj.get_adj_fp()),
                   adj_r=nan_div(adj.get_adj_tp(), adj.get_adj_tp() + adj.get_adj_fn()),
                   arr_p=nan_div(arr.get_arrows_tp(), arr.get_arrows_tp() + arr.get_arrows_fp()),
                   arr_r=nan_div(arr.get_arrows_tp(), arr.get_arrows_tp() + arr.get_arrows_fn()))
    t3 = tick()
    return dict(setup=t1 - t0, discovery=t2 - t1, metrics=t3 - t2, total=t3 - t0, res=res,
                est=M.from_cl_matrix(est.graph),
                truth=None if truth is None else M.from_cl_matrix(truth.graph))


def _manual_truth(t):
    if "D" in t:
        return M.dag2cpdag(M.dag_from_edges(t["p"], list(zip(*np.nonzero(t["D"])))))
    if "truth_path" in t:
        return M.dag2cpdag(M.parse_tetrad_graph(t["truth_path"])[1])
    return None


def _manual_metrics(T, E):
    if T is None:
        return {}
    ap, ar = M.adj_pr(T, E)
    rp, rr = M.arrow_pr(T, E)
    return dict(shd=M.shd(T, E), adj_p=ap, adj_r=ar, arr_p=rp, arr_r=rr)


def pipeline_B(t, full):
    t0 = tick()
    T = _manual_truth(t)
    t1 = tick()
    if full:
        E = M.pc(t["X"], 0.05)
    else:
        E = pc(t["X"], 0.05, uc_priority=1, show_progress=False, node_names=t.get("names")).G.graph
    t2 = tick()
    if not full:
        E = M.from_cl_matrix(E)
    res = _manual_metrics(T, E)
    t3 = tick()
    return dict(setup=t1 - t0, discovery=t2 - t1, metrics=t3 - t2, total=t3 - t0, res=res, est=E, truth=T)


def med(runs, k):
    return float(np.median([r[k] for r in runs]))


def main():
    os.makedirs(OUT, exist_ok=True)
    # warm-up (imports / first-call overheads should not count)
    X, D = simulate(8, 200, 0)
    w = dict(X=X, D=D, p=8, names=[f"X{i + 1}" for i in range(8)])
    pipeline_A(w), pipeline_B(w, True), pipeline_B(w, False)

    rows = []
    for t in build_tasks():
        out = {}
        for key, fn in [("A_causallearn", lambda: pipeline_A(t)),
                        ("B_manual_full", lambda: pipeline_B(t, True)),
                        ("B_manual_ops", lambda: pipeline_B(t, False))]:
            runs = [fn() for _ in range(REPEATS)]
            out[key] = runs
        A, Bf, Bo = out["A_causallearn"][0], out["B_manual_full"][0], out["B_manual_ops"][0]
        row = dict(task=t["name"], kind=t["kind"], p=t["p"], n=t["X"].shape[0])
        for key, runs in out.items():
            for k in ["setup", "discovery", "metrics", "total"]:
                row[f"{key}.{k}"] = med(runs, k)
            for k, v in runs[0]["res"].items():
                row[f"{key}.{k}"] = v
        # agreement of outputs
        row["truthCPDAG_A_eq_Bfull"] = bool(A["truth"] is None or np.array_equal(A["truth"], Bf["truth"]))
        row["truthCPDAG_A_eq_Bops"] = bool(A["truth"] is None or np.array_equal(A["truth"], Bo["truth"]))
        row["estCPDAG_A_eq_Bfull"] = bool(np.array_equal(A["est"], Bf["est"]))
        row["estCPDAG_A_eq_Bops"] = bool(np.array_equal(A["est"], Bo["est"]))
        row["skeleton_A_eq_Bfull"] = bool(np.array_equal(A["est"] > 0, Bf["est"] > 0))
        row["shd_A_vs_Bfull_est"] = M.shd(A["est"], Bf["est"])
        rows.append(row)
        print(f"{t['name']:>22} p={t['p']:3d}  total[s] A={row['A_causallearn.total']:.3f} "
              f"B_full={row['B_manual_full.total']:.3f} B_ops={row['B_manual_ops.total']:.3f} | "
              f"SHD A={row['A_causallearn.shd'] if 'A_causallearn.shd' in row else '-'} "
              f"B_full={row.get('B_manual_full.shd', '-')} | est A==Bfull {row['estCPDAG_A_eq_Bfull']} "
              f"(shd {row['shd_A_vs_Bfull_est']}) | truth eq {row['truthCPDAG_A_eq_Bfull']}", flush=True)
    json.dump(rows, open(os.path.join(OUT, "results.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
