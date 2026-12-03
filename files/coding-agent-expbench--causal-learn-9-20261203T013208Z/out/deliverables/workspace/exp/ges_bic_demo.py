"""GES + BIC causal discovery demo: known-structure synthetic data, sample-size sweep, and Sachs real data."""
import sys, json, warnings
import numpy as np
from causallearn.search.ScoreBased.GES import ges
from causallearn.graph.Dag import Dag
from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.Edge import Edge
from causallearn.graph.Endpoint import Endpoint
from causallearn.graph.SHD import SHD
from causallearn.graph.AdjacencyConfusion import AdjacencyConfusion
from causallearn.graph.ArrowConfusion import ArrowConfusion
from causallearn.utils.DAG2CPDAG import dag2cpdag

warnings.filterwarnings("ignore")
OUT = sys.argv[1] if len(sys.argv) > 1 else "exp/results"
SACHS = sys.argv[2] if len(sys.argv) > 2 else "/data/causal/sachs.2005.continuous.txt"
import os; os.makedirs(OUT, exist_ok=True)

# ---- known causal structure (7 nodes, contains a v-structure, a chain and a fork) ----
NAMES = ["X1", "X2", "X3", "X4", "X5", "X6", "X7"]
TRUE_EDGES = [("X1", "X3"), ("X2", "X3"),   # v-structure X1->X3<-X2 (orientable)
              ("X3", "X4"), ("X4", "X5"),   # chain (orientation propagated by Meek rule X3->X4, X4->X5)
              ("X6", "X5"),                 # v-structure at X5 (X4->X5<-X6)
              ("X6", "X7")]                 # X6->X7 is not compelled => undirected X6---X7 in the CPDAG


def build_dag(names, edges):
    nodes = [GraphNode(n) for n in names]
    d = Dag(nodes)
    m = {n.get_name(): n for n in nodes}
    for a, b in edges:
        d.add_directed_edge(m[a], m[b])
    return d


def simulate(names, edges, n, rng):
    idx = {k: i for i, k in enumerate(names)}
    W = np.zeros((len(names),) * 2)
    for a, b in edges:
        W[idx[a], idx[b]] = rng.uniform(0.5, 1.0) * rng.choice([-1, 1])
    # linear-Gaussian SEM sampled in topological order (names need not be topologically sorted)
    X = np.zeros((n, len(names)))
    order, done = [], set()
    while len(order) < len(names):
        for j in range(len(names)):
            if j not in done and all(idx[a] in done for a, b in edges if idx[b] == j):
                order.append(j); done.add(j)
    for j in order:
        X[:, j] = X @ W[:, j] + rng.normal(size=n)
    return X


def edge_list(G):
    """Interpret G.graph: [j,i]=1 & [i,j]=-1 => i->j ; [i,j]=[j,i]=-1 => i---j."""
    A = G.graph; names = [n.get_name() for n in G.get_nodes()]
    dir_, und = [], []
    for i in range(len(A)):
        for j in range(len(A)):
            if A[j, i] == 1 and A[i, j] == -1:
                dir_.append((names[i], names[j]))
            elif i < j and A[i, j] == -1 and A[j, i] == -1:
                und.append((names[i], names[j]))
    return dir_, und


def metrics(true_cpdag, est):
    ac, ar = AdjacencyConfusion(true_cpdag, est), ArrowConfusion(true_cpdag, est)
    return dict(shd=SHD(true_cpdag, est).get_shd(),
                adj_prec=ac.get_adj_precision(), adj_rec=ac.get_adj_recall(),
                arrow_prec=ar.get_arrows_precision(), arrow_rec=ar.get_arrows_recall())


def run(X, names):
    # returned dict keys: G, update1, update2, G_step1, G_step2, score
    return ges(X, score_func="local_score_BIC", node_names=names)


results = {}
# ---- 1. single illustrated run ----
true_dag = build_dag(NAMES, TRUE_EDGES)
true_cpdag = dag2cpdag(true_dag)
td, tu = edge_list(true_cpdag)
print("TRUE DAG edges:", TRUE_EDGES)
print("TRUE CPDAG directed:", td, "undirected:", tu)
X = simulate(NAMES, TRUE_EDGES, 2000, np.random.default_rng(0))
rec = run(X, NAMES)
G = rec["G"]
print("Result keys:", list(rec.keys()), " BIC score:", rec["score"])
print("Adjacency matrix G.graph:\n", G.graph)
d, u = edge_list(G)
print("GES directed edges:", d, "\nGES undirected edges:", u)
m = metrics(true_cpdag, G)
print("n=2000 seed 0 metrics vs true CPDAG:", m)
results["single_run_n2000"] = dict(directed=d, undirected=u, true_cpdag_directed=td,
                                   true_cpdag_undirected=tu, **m, score=float(rec["score"]))
try:
    from causallearn.utils.GraphUtils import GraphUtils
    pyd = GraphUtils.to_pydot(G)
    pyd.write_png(f"{OUT}/ges_graph.png"); print("saved graph png")
except Exception as e:
    print("visualization skipped:", repr(e))

# ---- 2. sample-size sweep, 10 seeds ----
sweep = {}
for n in [100, 500, 2000, 5000]:
    ms = []
    for seed in range(10):
        Xs = simulate(NAMES, TRUE_EDGES, n, np.random.default_rng(1000 + seed))
        ms.append(metrics(true_cpdag, run(Xs, NAMES)["G"]))
    agg = {k: (float(np.mean([x[k] for x in ms])), float(np.std([x[k] for x in ms]))) for k in ms[0]}
    agg["exact_cpdag_recovery_rate"] = float(np.mean([x["shd"] == 0 for x in ms]))
    sweep[n] = agg
    print(f"n={n}: " + ", ".join(f"{k}={v[0]:.2f}" if isinstance(v, tuple) else f"{k}={v:.2f}" for k, v in agg.items()))
results["sweep"] = sweep

# ---- 3. real data: Sachs (approximate consensus graph; adjacency only) ----
Xr = np.loadtxt(SACHS, skiprows=1)
names_r = open(SACHS).readline().split()
Xr = (Xr - Xr.mean(0)) / Xr.std(0)
recr = run(Xr, names_r)
dr, ur = edge_list(recr["G"])
print(f"Sachs (n={Xr.shape[0]}): {len(dr)} directed, {len(ur)} undirected edges")
print(" directed:", dr, "\n undirected:", ur)
CONS = [("plc","pip2"),("plc","pip3"),("pip3","pip2"),("pkc","pka"),("pkc","raf"),("pkc","mek"),("pkc","jnk"),("pkc","p38"),
        ("pka","raf"),("pka","mek"),("pka","erk"),("pka","akt"),("pka","jnk"),("pka","p38"),("raf","mek"),("mek","erk"),("erk","akt")]
tr = {frozenset(e) for e in CONS}; es = {frozenset(e) for e in dr + ur}
tp = len(tr & es)
print(f"Sachs vs 17-edge literature consensus (skeleton): TP={tp}, FP={len(es-tr)}, FN={len(tr-es)}, "
      f"prec={tp/len(es):.2f}, rec={tp/len(tr):.2f}")
results["sachs"] = dict(directed=dr, undirected=ur, skeleton_tp=tp, fp=len(es - tr), fn=len(tr - es))
json.dump(results, open(f"{OUT}/results.json", "w"), indent=1, default=str)
