"""Pipeline A (causal-learn modular utilities) vs Pipeline B (manual numpy implementation).

Both pipelines share the same causal discovery call (causallearn pc, Fisher-z) so that the
comparison isolates what the question asks about: graph operations / utilities
(graph assembly, DAG->CPDAG conversion, SHD / adjacency / arrow precision+recall).
"""
import json, sys, time, statistics, itertools, inspect
import numpy as np

from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.Dag import Dag
from causallearn.graph.SHD import SHD
from causallearn.graph.AdjacencyConfusion import AdjacencyConfusion
from causallearn.graph.ArrowConfusion import ArrowConfusion
from causallearn.utils.DAG2CPDAG import dag2cpdag
from causallearn.search.ConstraintBased.PC import pc

REPEATS = 5


def timed(fn, repeats=REPEATS):
    ts, out = [], None
    for _ in range(repeats):
        t = time.perf_counter(); out = fn(); ts.append(time.perf_counter() - t)
    return statistics.median(ts), out


# ---------------------------------------------------------------- data
def simulate(n_nodes, n_samples, seed, avg_deg=2):
    rng = np.random.default_rng(seed)
    p = avg_deg / (n_nodes - 1)
    perm = rng.permutation(n_nodes)
    D = np.zeros((n_nodes, n_nodes), dtype=int)  # D[i,j]=1: i->j
    for a in range(n_nodes):
        for b in range(a + 1, n_nodes):
            if rng.random() < p:
                D[perm[a], perm[b]] = 1
    W = D * rng.uniform(0.5, 1.5, D.shape) * rng.choice([-1, 1], D.shape)
    X = np.zeros((n_samples, n_nodes))
    for j in perm:
        X[:, j] = X @ W[:, j] + rng.normal(size=n_samples)
    return X, D


# ---------------------------------------------------------------- Pipeline A (modular utilities)
def A_setup(D):
    nodes = [GraphNode(f"X{i + 1}") for i in range(D.shape[0])]
    g = Dag(nodes)
    for i, j in zip(*np.nonzero(D)):
        g.add_directed_edge(nodes[i], nodes[j])
    return g


def A_convert(dag):
    return dag2cpdag(dag)


def A_metrics(truth, est):
    adj, arr = AdjacencyConfusion(truth, est), ArrowConfusion(truth, est)
    return dict(shd=SHD(truth, est).get_shd(),
                adj_prec=adj.get_adj_precision(), adj_rec=adj.get_adj_recall(),
                arr_prec=arr.get_arrows_precision(), arr_rec=arr.get_arrows_recall(),
                arr_prec_ce=arr.get_arrows_precision_ce(), arr_rec_ce=arr.get_arrows_recall_ce())


# ---------------------------------------------------------------- Pipeline B (manual numpy)
# Matrix convention identical to causal-learn's output: i->j  <=>  G[j,i]=1, G[i,j]=-1; i-j <=> both -1.
def B_setup(D):
    return D.copy()


def B_convert(D):
    """DAG adjacency (D[i,j]=1: i->j) -> CPDAG matrix via v-structures + Meek rules R1-R3."""
    n = D.shape[0]
    Dm = np.zeros((n, n), dtype=bool)
    adj = (D != 0) | (D.T != 0)
    for j in range(n):
        P = np.nonzero(D[:, j])[0]
        if len(P) > 1:
            nonadj = ~adj[np.ix_(P, P)]
            np.fill_diagonal(nonadj, False)
            Dm[P[nonadj.any(axis=1)], j] = True
    U = adj & ~Dm & ~Dm.T
    changed = True
    while changed:
        changed = False
        ai = adj.astype(int)
        # R1: a->b - c, a,c non-adjacent  => b->c
        X = Dm.T.astype(int) @ (1 - ai - np.eye(n, dtype=int))
        # R2: a->b->c, a - c => a->c
        Y = Dm.astype(int) @ Dm.astype(int)
        new = (U & (X > 0)) | (U & (Y > 0))
        # R3: a-b, a-c, a-d, c->b, d->b, c,d non-adjacent => a->b
        for a, b in zip(*np.nonzero(U)):
            cs = np.nonzero(U[a] & Dm[:, b])[0]
            if len(cs) > 1 and (~adj[np.ix_(cs, cs)] & ~np.eye(len(cs), dtype=bool)).any():
                new[a, b] = True
        for b, c in zip(*np.nonzero(new)):
            if U[b, c]:
                Dm[b, c] = True; U[b, c] = U[c, b] = False; changed = True
    G = np.zeros((n, n), dtype=int)
    G[Dm.T] = 1; G[Dm] = -1
    G[U] = -1
    return G


def B_metrics(T, E):
    n = T.shape[0]
    diff = T != E
    shd = int(np.triu(diff | diff.T).sum())
    ta, ea = np.triu(T != 0), np.triu(E != 0)
    tp, fp, fn = (ta & ea).sum(), (~ta & ea).sum(), (ta & ~ea).sum()
    t_arr, e_arr = T == 1, E == 1
    atp, afp, afn = (t_arr & e_arr).sum(), (~t_arr & e_arr).sum(), (t_arr & ~e_arr).sum()
    t_adj, e_adj = T != 0, E != 0
    t_ce, e_ce = t_arr & e_adj, e_arr & t_adj
    ctp, cfp, cfn = (t_ce & e_ce).sum(), (~t_ce & e_ce).sum(), (t_ce & ~e_ce).sum()
    r = lambda a, b: a / (a + b) if a + b else float('nan')
    return dict(shd=shd, adj_prec=r(tp, fp), adj_rec=r(tp, fn), arr_prec=r(atp, afp), arr_rec=r(atp, afn),
                arr_prec_ce=r(ctp, cfp), arr_rec_ce=r(ctp, cfn))


# ---------------------------------------------------------------- run
def loc(*fns):
    return sum(len([l for l in inspect.getsource(f).splitlines() if l.strip() and not l.strip().startswith('#')]) for f in fns)


def same(a, b):
    return all((np.isnan(a[k]) and np.isnan(b[k])) or abs(a[k] - b[k]) < 1e-12 for k in a)


def run_one(X, D, label):
    t0 = time.perf_counter(); res = pc(X, 0.05, show_progress=False, node_names=[f"X{i + 1}" for i in range(X.shape[1])]); t_disc = time.perf_counter() - t0
    est_mat = res.G.graph
    out = dict(dataset=label, n_nodes=int(X.shape[1]), discovery_s=t_disc)
    # truth setup
    tA, dagA = timed(lambda: A_setup(D)); tB, DB = timed(lambda: B_setup(D))
    # conversion
    cA, cpA = timed(lambda: A_convert(dagA)); cB, cpB = timed(lambda: B_convert(DB))
    out['cpdag_equal'] = bool(np.array_equal(cpA.graph, cpB))
    # metrics
    mA, resA = timed(lambda: A_metrics(cpA, res.G)); mB, resB = timed(lambda: B_metrics(cpB, est_mat))
    out.update(A=dict(setup=tA, convert=cA, metrics=mA, total=tA + cA + mA, res=resA),
               B=dict(setup=tB, convert=cB, metrics=mB, total=tB + cB + mB, res=resB),
               metrics_equal=same(resA, resB))
    return out


def main(outpath):
    results = []
    for n in [10, 20, 30, 50, 100]:
        for seed in range(3):
            X, D = simulate(n, 1000, seed)
            r = run_one(X, D, f"sim_n{n}_s{seed}")
            results.append(r)
            print(f"{r['dataset']:12s} disc={r['discovery_s']:7.2f}s | A total={r['A']['total']*1e3:9.2f}ms "
                  f"(setup {r['A']['setup']*1e3:.2f}, conv {r['A']['convert']*1e3:.2f}, met {r['A']['metrics']*1e3:.2f}) | "
                  f"B total={r['B']['total']*1e3:8.2f}ms (setup {r['B']['setup']*1e3:.2f}, conv {r['B']['convert']*1e3:.2f}, met {r['B']['metrics']*1e3:.2f}) "
                  f"| cpdag_equal={r['cpdag_equal']} metrics_equal={r['metrics_equal']} SHD={r['A']['res']['shd']}", flush=True)

    # Real benchmark datasets (no ground truth in the repo): treat GES-free comparison: PC(fisherz) estimate
    # as "truth" proxy vs PC(alpha=0.01) estimate, only to exercise the metric code on real-data graphs.
    # Here we use the offline files, loaded via load_dataset (patched urlopen) for A and np.loadtxt for B.
    import urllib.request, io
    from causallearn.utils import Dataset
    real = {}
    for name, f in [('sachs', 'sachs.2005.continuous.txt'), ('boston_housing', 'boston-housing.continuous.txt'),
                    ('airfoil', 'airfoil-self-noise.continuous.txt')]:
        path = f"{DATA_DIR}/{f}"
        class _R(io.BytesIO):
            def __enter__(s): return s
            def __exit__(s, *a): return False
        orig = urllib.request.urlopen
        urllib.request.urlopen = lambda url, p=path: _R(open(p, 'rb').read())
        try:
            tA, (data, labels) = timed(lambda: Dataset.load_dataset(name))
        finally:
            urllib.request.urlopen = orig
        tB, dataB = timed(lambda: np.loadtxt(path, skiprows=1))
        assert np.array_equal(data, dataB)
        g1 = pc(data, 0.05, show_progress=False, node_names=labels).G
        g2 = pc(data, 0.001, show_progress=False, node_names=labels).G
        mA, rA = timed(lambda: A_metrics(g1, g2)); mB, rB = timed(lambda: B_metrics(g1.graph, g2.graph))
        real[name] = dict(load_A=tA, load_B=tB, metrics_A=mA, metrics_B=mB, equal=same(rA, rB), shd=rA['shd'], n_nodes=len(labels))
        print(name, real[name], flush=True)

    # summary
    summ = {}
    for n in sorted({r['n_nodes'] for r in results}):
        rs = [r for r in results if r['n_nodes'] == n]
        m = lambda f: statistics.mean(f(r) for r in rs)
        summ[n] = dict(discovery_s=m(lambda r: r['discovery_s']),
                       A_total_ms=m(lambda r: r['A']['total'] * 1e3), B_total_ms=m(lambda r: r['B']['total'] * 1e3),
                       A_convert_ms=m(lambda r: r['A']['convert'] * 1e3), B_convert_ms=m(lambda r: r['B']['convert'] * 1e3),
                       A_setup_ms=m(lambda r: r['A']['setup'] * 1e3), B_setup_ms=m(lambda r: r['B']['setup'] * 1e3),
                       A_metrics_ms=m(lambda r: r['A']['metrics'] * 1e3), B_metrics_ms=m(lambda r: r['B']['metrics'] * 1e3),
                       A_share_of_pipeline=m(lambda r: r['A']['total'] / (r['A']['total'] + r['discovery_s'])),
                       B_share_of_pipeline=m(lambda r: r['B']['total'] / (r['B']['total'] + r['discovery_s'])),
                       all_cpdag_equal=all(r['cpdag_equal'] for r in rs), all_metrics_equal=all(r['metrics_equal'] for r in rs))
    print("\nSUMMARY (mean over 3 seeds)")
    for n, s in summ.items():
        print(n, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()})
    # lines of code of the utility part of each pipeline (excluding shared discovery)
    loc_A = loc(A_setup, A_convert, A_metrics); loc_B = loc(B_setup, B_convert, B_metrics)
    print(f"\nLines of user-written utility code: A={loc_A}  B={loc_B}")
    json.dump(dict(per_run=results, summary=summ, real=real, loc_A=loc_A, loc_B=loc_B), open(outpath, 'w'), indent=1, default=float)


if __name__ == '__main__':
    DATA_DIR = sys.argv[2] if len(sys.argv) > 2 else '/data/causal'
    main(sys.argv[1] if len(sys.argv) > 1 else 'bench_results.json')
