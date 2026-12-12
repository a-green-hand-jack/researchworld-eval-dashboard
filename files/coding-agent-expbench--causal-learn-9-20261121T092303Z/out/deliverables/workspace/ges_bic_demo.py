"""GES with BIC score: causal discovery on synthetic data with known structure, plus Sachs."""
import numpy as np
from causallearn.search.ScoreBased.GES import ges
from causallearn.graph.Dag import Dag
from causallearn.graph.GraphNode import GraphNode
from causallearn.utils.DAG2CPDAG import dag2cpdag

def true_cpdag_matrix(names, edges):
    nodes = [GraphNode(n) for n in names]
    dag = Dag(nodes)
    for i, j in edges:
        dag.add_directed_edge(nodes[i], nodes[j])
    return dag2cpdag(dag).graph

def edge_sets(G):
    d, u = set(), set()
    n = G.shape[0]
    for i in range(n):
        for j in range(n):
            if G[j, i] == 1 and G[i, j] == -1: d.add((i, j))        # i -> j
            if i < j and G[i, j] == -1 and G[j, i] == -1: u.add((i, j))  # i --- j
    return d, u

def skeleton(d, u):
    return {tuple(sorted(e)) for e in d} | u

def compare(Gest, Gtrue, names, label):
    dE, uE = edge_sets(Gest); dT, uT = edge_sets(Gtrue)
    sE, sT = skeleton(dE, uE), skeleton(dT, uT)
    tp = len(sE & sT); fp = len(sE - sT); fn = len(sT - sE)
    prec = tp / max(tp + fp, 1); rec = tp / max(tp + fn, 1)
    print(f"[{label}] skeleton: TP={tp} FP={fp} FN={fn} precision={prec:.3f} recall={rec:.3f}")
    print(f"[{label}] CPDAG exact match (all entries equal): {np.array_equal(Gest, Gtrue)}")
    print(f"[{label}] SHD on adjacency-matrix entries (pairs differing): "
          f"{int(sum(Gest[i,j]!=Gtrue[i,j] or Gest[j,i]!=Gtrue[j,i] for i in range(len(names)) for j in range(i+1,len(names))))}")
    return dict(tp=tp, fp=fp, fn=fn, precision=prec, recall=rec, exact=bool(np.array_equal(Gest, Gtrue)))

def show(G, names, label):
    d, u = edge_sets(G)
    print(f"[{label}] directed:", sorted(f"{names[i]}->{names[j]}" for i, j in d))
    print(f"[{label}] undirected:", sorted(f"{names[i]}---{names[j]}" for i, j in u))

def simulate(n, edges, p, rng):
    X = np.zeros((n, p))
    for j in range(p):  # nodes are in topological order
        X[:, j] = rng.normal(size=n)
        for (a, b), w in edges.items():
            if b == j: X[:, j] += w * X[:, a]
    return X

if __name__ == "__main__":
    rng = np.random.default_rng(0)
    p = 9
    names = [f"X{i}" for i in range(p)]
    W = {(0,2):0.9,(1,2):-0.8,(2,3):0.8,(3,4):0.7,(3,5):-0.9,(6,7):0.9,(7,8):0.8}
    Gtrue = true_cpdag_matrix(names, list(W))
    print("True CPDAG:"); show(Gtrue, names, "true")
    print("\n=== Synthetic data, sample size sweep ===")
    for n in [200, 500, 1000, 5000]:
        res = []
        for seed in range(10):
            X = simulate(n, W, p, np.random.default_rng(seed))
            R = ges(X, score_func="local_score_BIC", node_names=names)
            if seed == 0:
                print(f"\n-- n={n}, seed 0 --"); show(R["G"].graph, names, f"n={n}")
                compare(R["G"].graph, Gtrue, names, f"n={n}")
                print("   score:", R["score"])
            res.append(np.array_equal(R["G"].graph, Gtrue))
        print(f"n={n}: exact CPDAG recovery in {sum(res)}/10 random datasets")
    # optional visualization
    try:
        from causallearn.utils.GraphUtils import GraphUtils
        X = simulate(1000, W, p, np.random.default_rng(0))
        R = ges(X, node_names=names)
        GraphUtils.to_pydot(R["G"]).write_png("ges_synthetic.png"); print("saved ges_synthetic.png")
    except Exception as e:
        print("visualization skipped:", repr(e))

    print("\n=== Sachs 2005 (real data, 11 proteins) ===")
    data = np.loadtxt("/data/causal/sachs.2005.continuous.txt", skiprows=1)
    snames = open("/data/causal/sachs.2005.continuous.txt").readline().split()
    R = ges(data, score_func="local_score_BIC", node_names=snames)
    show(R["G"].graph, snames, "sachs")
    d, u = edge_sets(R["G"].graph)
    print(f"[sachs] data shape {data.shape}, #directed={len(d)}, #undirected={len(u)}, score={R['score']}")
    # Consensus Sachs ground truth (17 edges)
    ix = {n: i for i, n in enumerate(snames)}
    st = [("plc","pip2"),("plc","pip3"),("pip3","pip2"),("pkc","pka"),("pkc","raf"),("pkc","mek"),("pkc","jnk"),("pkc","p38"),
          ("pka","raf"),("pka","mek"),("pka","erk"),("pka","akt"),("pka","jnk"),("pka","p38"),("raf","mek"),("mek","erk"),("erk","akt")]
    sk_true = {tuple(sorted((ix[a], ix[b]))) for a, b in st}
    sk = skeleton(d, u)
    tp = len(sk & sk_true)
    print(f"[sachs] vs consensus network (17 edges): skeleton TP={tp} FP={len(sk-sk_true)} FN={len(sk_true-sk)} "
          f"precision={tp/max(len(sk),1):.3f} recall={tp/len(sk_true):.3f}")
    dt = {(ix[a], ix[b]) for a, b in st}
    print(f"[sachs] correctly oriented directed edges: {len(d & dt)} / {len(d)} directed edges found")
