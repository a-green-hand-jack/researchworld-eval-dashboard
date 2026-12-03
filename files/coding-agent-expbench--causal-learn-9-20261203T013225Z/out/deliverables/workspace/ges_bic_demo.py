"""GES + BIC causal discovery on synthetic data with a known DAG (and the Sachs data)."""
import numpy as np
from causallearn.search.ScoreBased.GES import ges
from causallearn.graph.Dag import Dag
from causallearn.graph.GraphNode import GraphNode
from causallearn.utils.DAG2CPDAG import dag2cpdag

# ---- known structure: X0->X2<-X1 (v-structure), X2->X3->X4, and a chain X5->X6->X7 (undirected in CPDAG)
EDGES = [(0, 2), (1, 2), (2, 3), (3, 4), (5, 6), (6, 7)]
D = 8


def simulate(n, seed):
    rng = np.random.default_rng(seed)
    X = np.zeros((n, D))
    W = {e: rng.choice([-1, 1]) * rng.uniform(0.6, 1.2) for e in EDGES}
    for j in [0, 1, 5, 2, 3, 4, 6, 7]:  # topological order
        X[:, j] = rng.normal(size=n)
        for (i, k), w in W.items():
            if k == j:
                X[:, j] += w * X[:, i]
    return X


def true_cpdag_matrix():
    nodes = [GraphNode(f"X{i}") for i in range(D)]
    dag = Dag(nodes)
    for i, j in EDGES:
        dag.add_directed_edge(nodes[i], nodes[j])
    return dag2cpdag(dag).graph


def edge_sets(M):
    """directed set {(i,j): i->j} and undirected set {frozenset}"""
    d, u = set(), set()
    for i in range(M.shape[0]):
        for j in range(M.shape[0]):
            if M[j, i] == 1 and M[i, j] == -1:
                d.add((i, j))
            elif i < j and M[i, j] == -1 and M[j, i] == -1:
                u.add((i, j))
    return d, u


def evaluate(est, true):
    ed, eu = edge_sets(est)
    td, tu = edge_sets(true)
    eskel = {frozenset(e) for e in ed} | {frozenset(e) for e in eu}
    tskel = {frozenset(e) for e in td} | {frozenset(e) for e in tu}
    tp = len(eskel & tskel)
    prec = tp / max(len(eskel), 1); rec = tp / max(len(tskel), 1)
    # SHD on CPDAG: number of node pairs whose edge type differs
    shd = sum(1 for i in range(D) for j in range(i + 1, D)
              if (est[i, j], est[j, i]) != (true[i, j], true[j, i]))
    return dict(skel_prec=prec, skel_rec=rec, directed_correct=len(ed & td), undirected_correct=len(eu & tu),
                n_true_dir=len(td), n_true_undir=len(tu), shd=shd)


def describe(M, names):
    d, u = edge_sets(M)
    return [f"{names[i]} --> {names[j]}" for i, j in sorted(d)] + [f"{names[i]} --- {names[j]}" for i, j in sorted(u)]


if __name__ == "__main__":
    names = [f"X{i}" for i in range(D)]
    true = true_cpdag_matrix()
    print("True DAG edges:", [f"X{i}->X{j}" for i, j in EDGES])
    print("True CPDAG:", describe(true, names))
    for n in [500, 2000, 10000]:
        res = []
        for seed in range(10):
            X = simulate(n, seed)
            rec = ges(X, score_func="local_score_BIC")
            G = rec["G"]
            if seed == 0:
                print(f"\n== n={n}, seed 0: score={float(np.ravel(rec['score'])[0]):.2f}")
                print("Estimated:", describe(G.graph, names))
                print(G.graph)
            res.append(evaluate(G.graph, true))
        m = {k: np.mean([r[k] for r in res]) for k in res[0]}
        print(f"n={n} mean over 10 seeds: " + ", ".join(f"{k}={v:.2f}" for k, v in m.items()))
        print(f"   exact CPDAG recovery in {sum(r['shd']==0 for r in res)}/10 runs")

    # optional visualisation
    try:
        from causallearn.utils.GraphUtils import GraphUtils
        X = simulate(2000, 0)
        pyd = GraphUtils.to_pydot(ges(X)["G"], labels=names)
        pyd.write_png("ges_bic_graph.png")
        print("\nSaved ges_bic_graph.png")
    except Exception as e:
        print("Visualization skipped:", repr(e)[:100])

    # real data: Sachs (11 vars, continuous)
    import os
    p = "/data/causal/sachs.2005.continuous.txt"
    if os.path.exists(p):
        S = np.loadtxt(p, skiprows=1)
        rec = ges(S, score_func="local_score_BIC")
        M = rec["G"].graph
        d, u = edge_sets(M)
        print(f"\nSachs data {S.shape}: {len(d)} directed, {len(u)} undirected edges, score={float(np.ravel(rec['score'])[0]):.1f}")
