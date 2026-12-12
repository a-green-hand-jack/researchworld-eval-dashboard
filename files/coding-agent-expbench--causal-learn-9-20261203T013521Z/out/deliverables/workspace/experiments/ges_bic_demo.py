"""GES + BIC causal discovery demo: known-structure validation, sample-size sweep, and Sachs (real data)."""
import sys, json
import numpy as np
from causallearn.search.ScoreBased.GES import ges
from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.Dag import Dag
from causallearn.graph.SHD import SHD
from causallearn.utils.DAG2CPDAG import dag2cpdag
from causallearn.utils.GraphUtils import GraphUtils
from causallearn.score.LocalScoreFunction import local_score_BIC_from_cov
from causallearn.score.LocalScoreFunctionClass import LocalScoreClass

# ---- 1. known causal structure (edges i -> j) ----
NAMES = ["X1", "X2", "X3", "X4", "X5", "X6", "X7", "X8"]
TRUE_EDGES = [(0, 2), (1, 2), (2, 3), (2, 4), (3, 5), (4, 5), (5, 6), (4, 7)]
# X1->X3<-X2 (v-structure, oriented), X3->X4, X3->X5 (fork, undirected in CPDAG),
# X4->X6<-X5 (v-structure), X6->X7 (oriented by Meek), X5->X8 (oriented by Meek rule via X6? checked via dag2cpdag)
D = len(NAMES)

def true_cpdag():
    nodes = [GraphNode(n) for n in NAMES]
    dag = Dag(nodes)
    for i, j in TRUE_EDGES:
        dag.add_directed_edge(nodes[i], nodes[j])
    return dag2cpdag(dag)

def simulate(n, rng):
    """Linear Gaussian SEM with edge weights |w| in [0.5,1.5] and random sign (indices are a topological order)."""
    W = np.zeros((D, D))
    for i, j in TRUE_EDGES:
        W[i, j] = rng.uniform(0.5, 1.5) * rng.choice([-1, 1])
    X = np.zeros((n, D))
    for j in range(D):
        X[:, j] = X @ W[:, j] + rng.normal(size=n)
    return X

def edge_sets(G):
    """Return (directed set {(i,j): i->j}, undirected set {frozenset}) from G.graph per causal-learn convention."""
    A = G.graph
    directed, undirected = set(), set()
    for i in range(D):
        for j in range(D):
            if i == j: continue
            if A[j, i] == 1 and A[i, j] == -1: directed.add((i, j))
            elif i < j and A[i, j] == -1 and A[j, i] == -1: undirected.add((i, j))
    return directed, undirected

def evaluate(Gest, Gtrue):
    d_e, u_e = edge_sets(Gest); d_t, u_t = edge_sets(Gtrue)
    skel = lambda d, u: {frozenset(e) for e in d} | {frozenset(e) for e in u}
    se, st = skel(d_e, u_e), skel(d_t, u_t)
    tp = len(se & st)
    return dict(shd=SHD(Gtrue, Gest).get_shd(),
                adj_prec=tp / max(len(se), 1), adj_rec=tp / len(st),
                exact_cpdag=int(d_e == d_t and u_e == u_t))

def true_dag_bic(X):
    """BIC (same function/penalty as ges(): lambda_value=2, lower is better) of the true DAG, to tell
    search failures (true DAG scores better than GES output) from score failures."""
    L = LocalScoreClass(data=X, local_score_fun=local_score_BIC_from_cov, parameters={"lambda_value": 2})
    return float(sum(np.ravel(L.score(j, [i for i, jj in TRUE_EDGES if jj == j]))[0] for j in range(D)))

def describe(G, names):
    d, u = edge_sets(G)
    return ([f"{names[i]}->{names[j]}" for i, j in sorted(d)], [f"{names[i]}---{names[j]}" for i, j in sorted(u)])

if __name__ == "__main__":
    out = {}
    Gtrue = true_cpdag()
    print("True DAG edges:", [f"{NAMES[i]}->{NAMES[j]}" for i, j in TRUE_EDGES])
    print("True CPDAG (what GES can at best recover): directed=%s undirected=%s" % describe(Gtrue, NAMES))

    # ---- 2. single demonstration run ----
    rng = np.random.default_rng(1001)
    X = simulate(2000, rng)
    rec = ges(X, score_func="local_score_BIC", node_names=NAMES)   # returns dict
    G = rec["G"]
    print("\nDemo run n=2000, BIC score = %.2f" % float(np.ravel(rec["score"])[0]))
    print("Adjacency matrix G.graph:\n", G.graph.astype(int))
    print("Estimated directed=%s undirected=%s" % describe(G, NAMES))
    print("Metrics vs true CPDAG:", evaluate(G, Gtrue))
    print("BIC of true DAG = %.2f (GES = %.2f; lower is better)" % (true_dag_bic(X), float(np.ravel(rec["score"])[0])))
    try:
        import matplotlib; matplotlib.use("Agg")
        pyd = GraphUtils.to_pydot(G, labels=NAMES)
        pyd.write_png("ges_bic_demo_graph.png"); print("saved ges_bic_demo_graph.png")
    except Exception as e:
        print("visualization skipped:", repr(e)[:100])

    # ---- 3. sample-size sweep with seeds ----
    print("\nSweep (20 seeds each): mean SHD to true CPDAG, adj precision/recall, exact-CPDAG recovery rate")
    sweep = {}
    for n in [100, 300, 1000, 3000, 10000]:
        rs = []
        for s in range(20):
            Xs = simulate(n, np.random.default_rng(1000 + s))
            rec_s = ges(Xs, score_func="local_score_BIC", node_names=NAMES)
            r = evaluate(rec_s["G"], Gtrue)
            r["true_better"] = int(r["exact_cpdag"] == 0 and true_dag_bic(Xs) < float(np.ravel(rec_s["score"])[0]) - 1e-6)
            rs.append(r)
        m = {k: float(np.mean([r[k] for r in rs])) for k in rs[0]}
        m["n_fail"] = int(20 - sum(r["exact_cpdag"] for r in rs))
        sweep[n] = m
        print(f"n={n:6d} SHD={m['shd']:.2f} adjP={m['adj_prec']:.3f} adjR={m['adj_rec']:.3f} exact={m['exact_cpdag']:.2f} "
              f"failures={m['n_fail']} (of which true DAG has better BIC: {int(sum(r['true_better'] for r in rs))})")
    out["sweep"] = sweep

    # ---- 4. real data: Sachs 2005 (consensus network from literature, 17 edges) ----
    path = sys.argv[1] if len(sys.argv) > 1 else "/data/causal/sachs.2005.continuous.txt"
    data = np.loadtxt(path, skiprows=1)
    snames = open(path).readline().split()
    sidx = {n: i for i, n in enumerate(snames)}
    consensus = [("raf","mek"),("plc","pip2"),("plc","pip3"),("pip3","pip2"),("erk","akt"),("mek","erk"),
                 ("pka","raf"),("pka","mek"),("pka","erk"),("pka","akt"),("pka","p38"),("pka","jnk"),
                 ("pka","pkc"),("pkc","raf"),("pkc","mek"),("pkc","jnk"),("pkc","p38")]
    rs = ges(data, score_func="local_score_BIC", node_names=snames)["G"]
    A = rs.graph; p = len(snames)
    est_skel = {frozenset((i, j)) for i in range(p) for j in range(i+1, p) if A[i, j] != 0 or A[j, i] != 0}
    tru_skel = {frozenset((sidx[a], sidx[b])) for a, b in consensus}
    tp = len(est_skel & tru_skel)
    est_dir = {(i, j) for i in range(p) for j in range(p) if i != j and A[j, i] == 1 and A[i, j] == -1}
    tru_dir = {(sidx[a], sidx[b]) for a, b in consensus}
    print("\nSachs (n=%d, p=%d): est edges=%d (directed %d, undirected %d), consensus edges=%d, adjacency TP=%d, "
          "adjP=%.2f adjR=%.2f, correctly oriented directed edges=%d" %
          (data.shape[0], p, len(est_skel), len(est_dir), len(est_skel) - len(est_dir), len(tru_skel), tp,
           tp / len(est_skel), tp / len(tru_skel), len(est_dir & tru_dir)))
    out["sachs"] = dict(est_edges=len(est_skel), directed=len(est_dir), tp_adj=tp, adj_prec=tp/len(est_skel),
                        adj_rec=tp/len(tru_skel), correct_dir=len(est_dir & tru_dir))
    json.dump(out, open("ges_bic_results.json", "w"), indent=1)
