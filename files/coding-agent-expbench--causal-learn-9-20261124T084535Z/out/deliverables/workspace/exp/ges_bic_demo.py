"""GES + BIC causal discovery demo: known-structure validation, sample-size sweep, and Sachs data."""
import sys, json, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from causallearn.search.ScoreBased.GES import ges
from causallearn.graph.Dag import Dag
from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.SHD import SHD
from causallearn.utils.DAG2CPDAG import dag2cpdag

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(OUT, exist_ok=True)

# ---- known causal structure (8 nodes, edges i->j) ----
NAMES = [f"X{i+1}" for i in range(8)]
EDGES = [(0, 2), (1, 2), (2, 3), (2, 4), (3, 5), (4, 5), (5, 6), (1, 7), (6, 7)]
# X1->X3<-X2 (v-structure), X3->X4, X3->X5, X4->X6<-X5 (v-structure), X6->X7, X2->X8<-X7

def simulate(n, rng):
    d = len(NAMES)
    W = np.zeros((d, d))
    for i, j in EDGES:
        W[i, j] = rng.choice([-1, 1]) * rng.uniform(0.6, 1.2)
    X = np.zeros((n, d))
    for j in range(d):  # indices are a topological order
        X[:, j] = X @ W[:, j] + rng.normal(size=n)
    return X

def true_cpdag():
    nodes = [GraphNode(n) for n in NAMES]
    dag = Dag(nodes)
    for i, j in EDGES:
        dag.add_directed_edge(nodes[i], nodes[j])
    return dag2cpdag(dag)

def describe(G, names):
    """Interpret G.graph: G[j,i]=1 & G[i,j]=-1 => i->j ; G[i,j]=G[j,i]=-1 => i---j"""
    A = G.graph
    directed, undirected = [], []
    for i in range(A.shape[0]):
        for j in range(A.shape[0]):
            if A[j, i] == 1 and A[i, j] == -1:
                directed.append((names[i], names[j]))
            elif i < j and A[i, j] == -1 and A[j, i] == -1:
                undirected.append((names[i], names[j]))
    return directed, undirected

def metrics(Gt, Ge):
    At, Ae = Gt.graph, Ge.graph
    d = At.shape[0]
    skel = lambda A: {(i, j) for i in range(d) for j in range(i + 1, d) if A[i, j] != 0 or A[j, i] != 0}
    st, se = skel(At), skel(Ae)
    tp = len(st & se)
    prec = tp / len(se) if se else 1.0
    rec = tp / len(st) if st else 1.0
    # directed edges (arrowheads) in truth CPDAG recovered as directed
    dirs = lambda A: {(i, j) for i in range(d) for j in range(d) if A[j, i] == 1 and A[i, j] == -1}
    dt, de = dirs(At), dirs(Ae)
    arrow_rec = len(dt & de) / len(dt) if dt else 1.0
    arrow_prec = len(dt & de) / len(de) if de else 1.0
    return dict(shd=SHD(Gt, Ge).get_shd(), skel_prec=prec, skel_rec=rec,
                dir_prec=arrow_prec, dir_rec=arrow_rec, exact=float(SHD(Gt, Ge).get_shd() == 0))

if __name__ == "__main__":
    Gt = true_cpdag()
    td, tu = describe(Gt, NAMES)
    print("True DAG edges:", [(NAMES[i], NAMES[j]) for i, j in EDGES])
    print("True CPDAG directed:", td, "\nTrue CPDAG undirected:", tu)

    # ---- single demo run ----
    rng = np.random.default_rng(0)
    X = simulate(2000, rng)
    rec = ges(X, score_func="local_score_BIC", node_names=NAMES)
    G = rec["G"]
    print("\nEstimated graph matrix (n=2000):\n", G.graph)
    d, u = describe(G, NAMES)
    print("Estimated directed:", d, "\nEstimated undirected:", u)
    print("BIC score of learned graph:", rec["score"])
    print("Metrics:", metrics(Gt, G))
    try:
        from causallearn.utils.GraphUtils import GraphUtils
        pyd = GraphUtils.to_pydot(G, labels=NAMES)
        pyd.write_png(os.path.join(OUT, "ges_bic_graph.png"))
    except Exception as e:
        print("Visualization skipped:", repr(e)[:100])

    # ---- sample-size sweep, multiple seeds ----
    print("\nSample-size sweep (20 seeds each):")
    summary = {}
    for n in [100, 300, 1000, 3000, 10000]:
        ms = [metrics(Gt, ges(simulate(n, np.random.default_rng(100 + s)), score_func="local_score_BIC",
                              node_names=NAMES)["G"]) for s in range(20)]
        summary[n] = {k: float(np.mean([m[k] for m in ms])) for k in ms[0]}
        print(n, {k: round(v, 3) for k, v in summary[n].items()})
    json.dump(summary, open(os.path.join(OUT, "sweep.json"), "w"), indent=1)

    # ---- real data: Sachs (no ground-truth used) ----
    S = np.loadtxt("/data/causal/sachs.2005.continuous.txt", skiprows=1)
    print("\nSachs data", S.shape)
    rs = ges(S, score_func="local_score_BIC")
    names = open("/data/causal/sachs.2005.continuous.txt").readline().split()
    sd, su = describe(rs["G"], names)
    print("Sachs: %d directed, %d undirected edges" % (len(sd), len(su)), sd, su)
