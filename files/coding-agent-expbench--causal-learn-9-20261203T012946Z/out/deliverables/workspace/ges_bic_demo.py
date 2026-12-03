"""GES + BIC causal discovery demo on synthetic data with a known DAG."""
import sys
import numpy as np
from causallearn.search.ScoreBased.GES import ges
from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.Dag import Dag
from causallearn.graph.Edge import Edge
from causallearn.graph.Endpoint import Endpoint
from causallearn.utils.DAG2CPDAG import dag2cpdag

# ---- known structure: 9 nodes. Component A has a v-structure (orientable); component B is a chain (not orientable)
N = 9
TRUE_EDGES = [(0, 2), (1, 2), (2, 3), (3, 4), (2, 5), (6, 7), (7, 8)]  # i -> j


def simulate(n, rng):
    X = np.zeros((n, N))
    for j in range(N):
        X[:, j] = rng.normal(size=n)
        for (i, k) in TRUE_EDGES:
            if k == j:
                X[:, j] += rng.uniform(0.6, 1.2) * rng.choice([-1, 1]) * X[:, i]
    return X


def true_cpdag():
    nodes = [GraphNode(f"X{i}") for i in range(N)]
    dag = Dag(nodes)
    for i, j in TRUE_EDGES:
        dag.add_edge(Edge(nodes[i], nodes[j], Endpoint.TAIL, Endpoint.ARROW))
    return dag2cpdag(dag).graph


def parse(G):
    """Return (directed set {(i,j): i->j}, undirected set {(i,j): i<j})."""
    d, u = set(), set()
    for i in range(N):
        for j in range(N):
            if i == j:
                continue
            if G[j, i] == 1 and G[i, j] == -1:
                d.add((i, j))
            elif i < j and G[i, j] == -1 and G[j, i] == -1:
                u.add((i, j))
    return d, u


def evaluate(Gest, Gtrue):
    de, ue = parse(Gest)
    dt, ut = parse(Gtrue)
    adj = lambda d, u: {frozenset(e) for e in d} | {frozenset(e) for e in u}
    ae, at = adj(de, ue), adj(dt, ut)
    tp = len(ae & at); fp = len(ae - at); fn = len(at - ae)
    # SHD between CPDAGs: count node pairs whose edge type differs
    shd = 0
    for i in range(N):
        for j in range(i + 1, N):
            if (Gest[i, j], Gest[j, i]) != (Gtrue[i, j], Gtrue[j, i]):
                shd += 1
    return dict(adj_prec=tp / max(tp + fp, 1), adj_rec=tp / max(tp + fn, 1), shd=shd,
                exact=shd == 0)


if __name__ == "__main__":
    Gt = true_cpdag()
    dt, ut = parse(Gt)
    print("True DAG edges:", [f"X{i}->X{j}" for i, j in TRUE_EDGES])
    print("True CPDAG directed:", sorted(f"X{i}->X{j}" for i, j in dt), " undirected:", sorted(f"X{i}---X{j}" for i, j in ut))

    # ---- single illustrative run
    rng = np.random.default_rng(0)
    X = simulate(5000, rng)
    rec = ges(X, score_func="local_score_BIC", node_names=[f"X{i}" for i in range(N)])
    G = rec["G"]
    d, u = parse(G.graph)
    print("\n[n=5000, seed 0] BIC score:", rec["score"])
    print("Estimated directed:", sorted(f"X{i}->X{j}" for i, j in d))
    print("Estimated undirected:", sorted(f"X{i}---X{j}" for i, j in u))
    print("Metrics:", evaluate(G.graph, Gt))
    try:  # optional visualisation
        from causallearn.utils.GraphUtils import GraphUtils
        GraphUtils.to_pydot(G).write_png("ges_bic_graph.png")
        print("Saved ges_bic_graph.png")
    except Exception as e:
        print("Visualization skipped:", type(e).__name__, e)

    # ---- sample-size sweep, 5 seeds each
    print("\nSample-size sweep (mean over 5 seeds):")
    for n in [200, 1000, 5000]:
        res = []
        for s in range(5):
            Xs = simulate(n, np.random.default_rng(100 + s))
            res.append(evaluate(ges(Xs, score_func="local_score_BIC")["G"].graph, Gt))
        print(f"n={n}: adj_prec={np.mean([r['adj_prec'] for r in res]):.3f} "
              f"adj_rec={np.mean([r['adj_rec'] for r in res]):.3f} "
              f"SHD={np.mean([r['shd'] for r in res]):.2f} exact_CPDAG={sum(r['exact'] for r in res)}/5")
