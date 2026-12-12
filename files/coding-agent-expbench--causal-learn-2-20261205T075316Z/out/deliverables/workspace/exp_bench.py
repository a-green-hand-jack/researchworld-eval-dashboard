"""Paired timing of causal-learn graph utilities vs Python/NumPy (see design card)."""
from __future__ import annotations

import argparse
import csv
import hashlib
import inspect
import json
import os
import platform
import random
import statistics as stats
import time
from contextlib import redirect_stdout
from dataclasses import dataclass
from io import StringIO
from importlib import metadata
from itertools import combinations, product
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import networkx as nx
import numpy as np
from threadpoolctl import threadpool_info

from causallearn.graph.AdjacencyConfusion import AdjacencyConfusion
from causallearn.graph.Dag import Dag
from causallearn.graph.Edge import Edge
from causallearn.graph.Endpoint import Endpoint
from causallearn.graph.GeneralGraph import GeneralGraph
from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.SHD import SHD
from causallearn.search.ConstraintBased.FCI import fci
from causallearn.search.ConstraintBased.PC import pc
from causallearn.search.ScoreBased.ExactSearch import bic_exact_search
from causallearn.search.ScoreBased.GES import ges
from causallearn.utils import Dataset
from causallearn.utils.DAG2CPDAG import dag2cpdag
from causallearn.utils.PDAG2DAG import pdag2dag

ROOT = Path(__file__).resolve().parent
TEST = ROOT / 'tests' / 'TestData'
BN = TEST / 'bnlearn_discrete_10000'
FCI_DATA = ROOT / 'tests' / 'fci-test-data'
SEED = 20250717
WARMUPS = 2  # per arm, in addition to preflight
TYPES = ('modular', 'manual')
STAGES = ('graph', 'discovery', 'total')


def align(names, matrix, labels):
    if tuple(names) == tuple(labels):
        return matrix.copy()
    index = {name: i for i, name in enumerate(names)}
    order = [index[name] for name in labels]
    return matrix[np.ix_(order, order)]


class Modular:
    @staticmethod
    def build(names, edges, kind):
        nodes = {name: GraphNode(name) for name in names}
        graph = Dag(list(nodes.values())) if kind == 'DAG' else GeneralGraph(list(nodes.values()))
        for u, v, a, b in edges:
            if kind == 'DAG':
                graph.add_directed_edge(nodes[u], nodes[v])
            else:
                graph.add_edge(Edge(nodes[u], nodes[v], Endpoint(a), Endpoint(b)))
        return graph

    cpdag = staticmethod(dag2cpdag)
    extension = staticmethod(pdag2dag)

    @staticmethod
    def adopt(graph):
        return graph

    @staticmethod
    def canonical(graph, labels):
        return align([node.get_name() for node in graph.get_nodes()], graph.graph, labels)

    @staticmethod
    def score(ref, est):
        adj = AdjacencyConfusion(ref, est)
        tp, fp, fn = adj.get_adj_tp(), adj.get_adj_fp(), adj.get_adj_fn()
        return dict(tp=tp, fp=fp, fn=fn, tn=adj.get_adj_tn(),
                    precision=adj.get_adj_precision() if tp + fp else None,
                    recall=adj.get_adj_recall() if tp + fn else None,
                    shd=SHD(ref, est).get_shd())


class Manual:
    @staticmethod
    def build(names, edges, kind):
        index = {name: i for i, name in enumerate(names)}
        m = np.zeros((len(names), len(names)), dtype=int)
        for u, v, a, b in edges:
            i, j = index[u], index[v]
            m[i, j], m[j, i] = a, b
        return names, m

    @staticmethod
    def cpdag(graph):
        # Label arrows as compelled or reversible, processing children in
        # topological order and handling all incoming arrows of a child together.
        names, m = graph
        n = len(names)
        directed = nx.DiGraph()
        directed.add_nodes_from(range(n))
        directed.add_edges_from(zip(*np.nonzero(m == 1)[::-1]))
        order = list(nx.topological_sort(directed))
        rank = {i: r for r, i in enumerate(order)}
        compelled = [set() for _ in names]
        out = m.copy()
        for y in order:
            parents = set(directed.predecessors(y))
            if not parents:
                continue
            x = max(parents, key=rank.__getitem__)
            if ((compelled[x] - parents) or
                    (parents - {x} - set(directed.predecessors(x)))):
                compelled[y] = parents
            else:
                compelled[y] = set(compelled[x])
            for p in parents - compelled[y]:
                out[y, p] = -1
        return names, out

    @staticmethod
    def extension(graph):
        # Repeatedly remove a sink whose undirected neighbors are adjacent
        # to every other neighbor/parent of the sink (consistent extension).
        names, m = graph
        nodes = range(len(names))
        active = set(nodes)
        adjacent = [set(np.flatnonzero(row)) for row in m]
        undirected = [set(np.flatnonzero((m[i] == -1) & (m[:, i] == -1))) for i in nodes]
        children = [set(np.flatnonzero((m[i] == -1) & (m[:, i] == 1))) for i in nodes]
        out = m.copy()
        while active:
            changed = False
            for i in nodes:
                if i not in active or children[i] & active:
                    continue
                neighbors = undirected[i] & active
                incident = adjacent[i] & active
                if any((incident - {j}) - adjacent[j] for j in neighbors):
                    continue
                for j in neighbors:
                    out[i, j] = 1  # j -> i; endpoint at j is already a tail
                active.remove(i)
                changed = True
            if not changed:
                raise ValueError('No consistent DAG extension')
        return names, out

    @staticmethod
    def adopt(graph):
        # Boundary adapter only: discovery returns the native graph in both arms.
        return tuple(node.get_name() for node in graph.nodes), graph.graph

    @staticmethod
    def canonical(graph, labels):
        return align(*graph, labels)

    @staticmethod
    def score(ref, est):
        names, a = ref
        b = Manual.canonical(est, names)
        i, j = np.triu_indices(len(names), 1)
        x, y = a[i, j] != 0, b[i, j] != 0
        tp = int(np.count_nonzero(x & y))
        fp = int(np.count_nonzero(~x & y))
        fn = int(np.count_nonzero(x & ~y))
        shd = int(np.count_nonzero((a[i, j] != b[i, j]) | (a[j, i] != b[j, i])))
        return dict(tp=tp, fp=fp, fn=fn, tn=len(x) - tp - fp - fn,
                    precision=tp / (tp + fp) if tp + fp else None,
                    recall=tp / (tp + fn) if tp + fn else None, shd=shd)


BACKENDS = dict(zip(TYPES, (Modular, Manual), strict=True))


@dataclass
class Case:
    id: str
    method: str
    data: np.ndarray
    labels: tuple
    source: str
    reference: tuple | None = None  # (input kind, ordered labels, endpoint edge records)


def names_for(n):
    return tuple(f'X{i+1}' for i in range(n))


def directed_edges(binary, names):
    return [(names[i], names[j], -1, 1) for i, j in zip(*np.nonzero(binary))]


def load_table(path):
    with path.open() as handle:
        names = tuple(handle.readline().split())
        return np.loadtxt(handle), names


def load_reference(path, kind):
    lines = [line.strip() for line in path.read_text().splitlines()]
    node_names = tuple(lines[lines.index('Graph Nodes:') + 1].split(';'))
    marks = {'-': -1, '<': 1, '>': 1, 'o': 2}
    edges = []
    for line in filter(None, lines[lines.index('Graph Edges:') + 1:]):
        _, u, s, v = line.split()
        edges.append((u, v, marks[s[0]], marks[s[-1]]))
    return kind, node_names, edges


def offline_benchmarks(data_dir):
    mapping = {'airfoil': 'airfoil-self-noise.continuous.txt',
               'boston_housing': 'boston-housing.continuous.txt',
               'sachs': 'sachs.2005.continuous.txt'}

    def local_open(url):
        parsed = urlsplit(url)
        name = Path(parsed.path).name
        if parsed.hostname != 'raw.githubusercontent.com' or name not in mapping.values():
            raise ValueError(f'unexpected data loader URL {url!r}')
        return (data_dir / name).open('rb')

    with patch.object(Dataset.urllib.request, 'urlopen', side_effect=local_open):
        for key, filename in mapping.items():
            data, labels = Dataset.load_dataset(key)
            method = 'ges' if key == 'airfoil' else 'pc-fisherz'
            yield Case(key + '_continuous', method, data, tuple(labels), filename)


def workloads(data_dir):
    cases = list(offline_benchmarks(data_dir))
    n = 4
    names = names_for(n)
    path = TEST / 'test_exact_search_simulated_linear_gaussian_data.txt'
    data = np.loadtxt(path)
    edges = [(names[i], names[j], -1, 1) for i, j in ((0, 1), (1, 2), (3, 2))]
    cases.append(Case('exact_linear4', 'exact-bic', data - data.mean(axis=0), names,
                      str(path.relative_to(ROOT)), ('DAG', names, edges)))
    for name in ('asia', 'sachs'):
        path = BN / 'data' / f'{name}.txt'
        data, labels = load_table(path)
        truth = load_reference(BN / 'truth_dag_graph' / f'{name}.graph.txt', 'DAG')
        cases.append(Case(f'{name}_discrete', 'pc-chisq', data, labels, str(path.relative_to(ROOT)), truth))
    path = TEST / 'data_linear_1.txt'
    data, labels = load_table(path)
    cases.append(Case('linear20_fixture', 'pc-fisherz', data, labels, str(path.relative_to(ROOT)),
                      load_reference(TEST / 'graph.1.txt', 'DAG')))
    for i in (1, 2):
        path = FCI_DATA / f'data-{i}.txt'
        data, labels = load_table(path)
        cases.append(Case(f'latent_pag{i}', 'fci', data, labels, str(path.relative_to(ROOT)),
                          load_reference(FCI_DATA / f'PAG{i}.txt', 'PAG')))
    # Nested fixed-n, fixed-degree sparse scaling control: independent diamond blocks.
    noise = np.random.default_rng(SEED).normal(size=(2000, 32))
    data = noise.copy()
    all_arrows = []
    for k in range(0, 32, 4):
        for u, v, weight in ((k, k+1, 0.85), (k, k+2, -0.8), (k+1, k+3, 0.9), (k+2, k+3, 0.8)):
            data[:, v] += weight * data[:, u]
            all_arrows.append((u, v))
    for n in (8, 16, 32):
        names = names_for(n)
        edges = [(names[u], names[v], -1, 1) for u, v in all_arrows if v < n]
        cases.append(Case(f'scale{n}', 'pc-fisherz', np.ascontiguousarray(data[:, :n]), names,
                          'seeded diamond-block SEM', ('DAG', names, edges)))
    for case in cases:
        assert case.data.shape[1] == len(case.labels) == len(set(case.labels))
        if case.reference:
            assert set(case.reference[1]) == set(case.labels), case.id
        assert np.isfinite(case.data).all(), case.id
        case.data.flags.writeable = False
    return cases


def discover(case):
    labels = list(case.labels)
    if case.method.startswith('pc-'):
        return pc(case.data, alpha=0.05, indep_test=case.method[3:], stable=True,
                  uc_rule=0, uc_priority=2, show_progress=False, node_names=labels).G
    if case.method == 'fci':
        # Some edge-property messages are printed even with verbose=False.
        with redirect_stdout(StringIO()):
            return fci(case.data, 'fisherz', alpha=0.05, depth=-1, max_path_length=-1,
                       verbose=False, show_progress=False, node_names=labels)[0]
    if case.method == 'ges':
        return ges(case.data, score_func='local_score_BIC', node_names=labels)['G']
    if case.method == 'exact-bic':
        return bic_exact_search(case.data, search_method='astar')[0]
    raise ValueError(case.method)


def pipeline(case, arm):
    backend = BACKENDS[arm]
    now = time.perf_counter_ns
    t0 = now()
    ref = None
    if case.reference:
        kind, names, edges = case.reference
        ref = backend.build(names, edges, kind)
        if kind == 'DAG':
            ref = backend.cpdag(ref)
    t1 = now()
    raw = discover(case)
    t2 = now()
    if case.method == 'exact-bic':
        dag = backend.build(case.labels, directed_edges(raw, case.labels), 'DAG')
        est = backend.cpdag(dag)
        graphs = {'estimate': est, 'discovered_dag': dag, 'representative_dag': backend.extension(est)}
    else:
        est = backend.adopt(raw)
        graphs = {'estimate': est}
        if case.method == 'ges':
            graphs['representative_dag'] = backend.extension(est)
    score = None if ref is None else backend.score(ref, est)
    if ref is not None:
        graphs['reference'] = ref
    matrices = {key: backend.canonical(g, case.labels) for key, g in graphs.items()}
    t3 = now()
    return matrices, score, dict(setup_ns=t1-t0, discovery_ns=t2-t1, post_ns=t3-t2,
                                 graph_ns=t1-t0+t3-t2, total_ns=t3-t0)


def same_output(got, expected, name):
    got_graphs, got_metrics, _ = got
    ref_graphs, ref_metrics, _ = expected
    assert got_metrics == ref_metrics, (name, got_metrics, ref_metrics)
    assert got_graphs.keys() == ref_graphs.keys(), name
    for key in ref_graphs:
        np.testing.assert_array_equal(got_graphs[key], ref_graphs[key], err_msg=f'{name}: {key}')


def adjacency_signature(matrix, names):
    return {(names[i], names[j]): (int(matrix[i, j]), int(matrix[j, i]))
            for i, j in combinations(range(len(names)), 2) if matrix[i, j] or matrix[j, i]}


def score_from_records(ref, est, n):
    rr, ee = set(ref), set(est)
    common = rr & ee
    tp, fp, fn = len(common), len(ee-rr), len(rr-ee)
    return dict(tp=tp, fp=fp, fn=fn, tn=n*(n-1)//2-len(rr | ee),
                precision=tp/len(ee) if ee else None, recall=tp/len(rr) if rr else None,
                shd=len(set(ref.items()) ^ set(est.items())) - sum(ref[e] != est[e] for e in common))


def colliders(edges, names):
    """Unshielded collider triples; circles are not arrowheads."""
    arrowheads = {n: set() for n in names}
    skeleton = {frozenset(edge) for edge in edges}
    for (u, v), (a, b) in edges.items():
        if a == 1:
            arrowheads[u].add(v)
        if b == 1:
            arrowheads[v].add(u)
    return {(a, b, c) for b in names for a, c in combinations(sorted(arrowheads[b]), 2)
            if frozenset((a, c)) not in skeleton}


def validate_extension(partial, dag, names):
    assert partial.keys() == dag.keys()
    assert all(marks == (-1, -1) or dag[e] == marks for e, marks in partial.items())
    d = nx.DiGraph()
    d.add_nodes_from(names)
    for (u, v), marks in dag.items():
        assert marks in ((-1, 1), (1, -1))
        d.add_edge(u, v) if marks == (-1, 1) else d.add_edge(v, u)
    assert nx.is_directed_acyclic_graph(d)
    assert colliders(partial, names) == colliders(dag, names)


def semantic_preflight():
    names = tuple('abcd')
    ref = [('a', 'b', -1, 1), ('a', 'c', -1, 1), ('b', 'd', 2, 2)]
    est = [('b', 'a', -1, 1), ('c', 'd', -1, 1), ('b', 'd', 1, 1)]
    expectation = dict(tp=2, fp=1, fn=1, tn=2, precision=2/3, recall=2/3, shd=4)
    for arm in BACKENDS.values():
        a, b = arm.build(names, ref, 'PAG'), arm.build(names[::-1], est, 'PAG')
        assert arm.score(a, b) == expectation
        aa, bb = (adjacency_signature(arm.canonical(g, names), names) for g in (a, b))
        assert score_from_records(aa, bb, len(names)) == expectation

    # Independent MEC oracle: enumerate all oriented four-node skeletons,
    # group acyclic orientations by unshielded colliders, find invariant marks.
    pairs = list(combinations(names, 2))
    classes = {}
    for states in product((0, 1, -1), repeat=len(pairs)):
        d = nx.DiGraph()
        d.add_nodes_from(names)
        edges = {(u, v): (-state, state) for (u, v), state in zip(pairs, states) if state}
        d.add_edges_from((u, v) if b == 1 else (v, u) for (u, v), (_, b) in edges.items())
        if nx.is_directed_acyclic_graph(d):
            classes.setdefault((tuple(edges), frozenset(colliders(edges, names))), []).append(edges)
    assert sum(map(len, classes.values())) == 543
    for (skeleton, _), members in classes.items():
        oracle = {e: members[0][e] if all(m[e] == members[0][e] for m in members) else (-1, -1)
                  for e in skeleton}
        sample = [(*e, *marks) if marks == (-1, 1) else (*e[::-1], *marks[::-1])
                  for e, marks in members[0].items()]
        for arm in BACKENDS.values():
            cp = arm.cpdag(arm.build(names, sample, 'DAG'))
            result = adjacency_signature(arm.canonical(cp, names), names)
            assert result == oracle, (arm.__name__, sample, result, oracle)
            dag = arm.canonical(arm.extension(cp), names)
            validate_extension(oracle, adjacency_signature(dag, names), names)


def noncomment_lines(cls):
    return sum(bool(line.strip()) and not line.lstrip().startswith('#')
               for line in inspect.getsource(cls).splitlines())


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')


def run(cases, repeats, output):
    semantic_preflight()
    order_rng = random.Random(SEED)
    canonical, rows = {}, []
    for case in cases:
        expected = {arm: pipeline(case, arm) for arm in TYPES}
        same_output(expected['modular'], expected['manual'], f'{case.id} preflight')
        for i in range(WARMUPS):
            for arm in TYPES[::(-1)**i]:
                same_output(pipeline(case, arm), expected[arm], f'{case.id} warmup')
        orders = [TYPES, TYPES[::-1]] * (repeats // 2)
        order_rng.shuffle(orders)
        for rep, order in enumerate(orders, start=1):
            measurements = {arm: pipeline(case, arm) for arm in order}
            for position, arm in enumerate(order, start=1):
                sample = measurements[arm]
                same_output(sample, expected[arm], f'{case.id} pair {rep} {arm}')
                rows.append(dict(case=case.id, pair=rep, position=position, arm=arm, **sample[2]))
        raw_digest = hashlib.sha256(np.ascontiguousarray(case.data).tobytes()).hexdigest()
        canonical[case.id] = dict(labels=case.labels, method=case.method, source=case.source,
                                  shape=case.data.shape, input_array_sha256=raw_digest,
                                  reference_input=case.reference,
                                  outputs={arm: dict(graphs={k: v.tolist() for k, v in expected[arm][0].items()},
                                                     metrics=expected[arm][1]) for arm in TYPES})
        print(f'{case.id}: validated {repeats} paired runs ({case.data.shape[1]} nodes)', flush=True)
    write_json(output / 'graphs.json', canonical)
    with (output / 'timings.csv').open('w', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    config = dict(python=platform.python_version(), architecture=platform.machine(),
                  clock='perf_counter_ns wall time', paired_repeats=repeats, warmups=WARMUPS, seed=SEED,
                  affinity=sorted(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None,
                  thread_pools=threadpool_info(), source_lines={k: noncomment_lines(v) for k, v in BACKENDS.items()},
                  dependencies={name: metadata.version(name) for name in ('numpy', 'scipy', 'networkx', 'scikit-learn',
                                     'pandas', 'matplotlib', 'statsmodels', 'pydot', 'tqdm', 'momentchi2', 'graphviz')})
    write_json(output / 'config.json', config)
    return canonical, rows, config


def summarize(cases, rows, config):
    results = {}
    for case, info in cases.items():
        pairs = {}
        for r in (row for row in rows if row['case'] == case):
            pairs.setdefault(r['pair'], {})[r['arm']] = r
        record = dict(method=info['method'], nodes=info['shape'][1], samples=info['shape'][0],
                      metrics=info['outputs']['modular']['metrics'])
        for stage in STAGES:
            values = [(p['modular'][stage+'_ns'], p['manual'][stage+'_ns']) for p in pairs.values()]
            ratios = [a/b for a, b in values]
            record[stage] = dict(modular_ms=stats.median(a for a, _ in values)/1e6,
                                 manual_ms=stats.median(b for _, b in values)/1e6,
                                 ratio=stats.median(ratios),
                                 ratio_q1=stats.quantiles(ratios, n=4, method='inclusive')[0],
                                 ratio_q3=stats.quantiles(ratios, n=4, method='inclusive')[2],
                                 paired_delta_ms=stats.median(a-b for a, b in values)/1e6)
        results[case] = record
    suite = {arm+'_ms': sum(r['total'][arm+'_ms'] for r in results.values()) for arm in TYPES}
    suite['ratio'] = suite['modular_ms'] / suite['manual_ms']
    return dict(workloads=results, suite_sum_of_total_medians=suite, source_lines=config['source_lines'])


def verify_saved(output):
    cases = json.loads((output / 'graphs.json').read_text())
    config = json.loads((output / 'config.json').read_text())
    summary = json.loads((output / 'summary.json').read_text())
    with (output / 'timings.csv').open(newline='') as fh:
        rows = list(csv.DictReader(fh))
    assert set(cases) == set(summary['workloads']) == {r['case'] for r in rows}
    repeats = config['paired_repeats']
    suite = np.zeros(2)
    for name, case in cases.items():
        labels = case['labels']
        assert case['outputs']['modular'] == case['outputs']['manual'], name
        saved = summary['workloads'][name]
        for arm in TYPES:
            out = case['outputs'][arm]
            sig = {}
            for key, raw in out['graphs'].items():
                m = np.asarray(raw)
                assert m.shape == (len(labels), len(labels)) and not m.diagonal().any(), (name, key)
                assert np.isin(m, [-1, 0, 1, 2]).all() and np.array_equal(m != 0, m.T != 0), (name, key)
                sig[key] = adjacency_signature(m, labels)
            if 'reference' in sig:
                kind, _, edges = case['reference_input']
                source = {(u, v) if labels.index(u) < labels.index(v) else (v, u):
                          (a, b) if labels.index(u) < labels.index(v) else (b, a) for u, v, a, b in edges}
                if kind == 'DAG':
                    validate_extension(sig['reference'], source, labels)
                else:
                    assert sig['reference'] == source
                score = score_from_records(sig['reference'], sig['estimate'], len(labels))
                assert out['metrics'] == saved['metrics'] == score, name
            else:
                assert case['reference_input'] is out['metrics'] is saved['metrics'] is None
            for key in ('representative_dag', 'discovered_dag'):
                if key in sig:
                    validate_extension(sig['estimate'], sig[key], labels)
        lookup = {}
        for row in (r for r in rows if r['case'] == name):
            key = (int(row['pair']), row['arm'])
            assert key not in lookup
            lookup[key] = row
            setup, discovery, post = [int(row[f'{s}_ns']) for s in ('setup', 'discovery', 'post')]
            assert min(setup, discovery, post) > 0
            assert int(row['graph_ns']) == setup + post
            assert int(row['total_ns']) == setup + discovery + post
        assert len(lookup) == repeats*2
        positions = [[int(lookup[i, arm]['position']) for arm in TYPES] for i in range(1, repeats+1)]
        assert positions.count([1, 2]) == positions.count([2, 1]) == repeats//2
        for stage in STAGES:
            ns = np.array([[int(lookup[i, arm][stage+'_ns']) for arm in TYPES] for i in range(1, repeats+1)])
            ms = np.median(ns, axis=0)/1e6
            q = np.quantile(ns[:, 0]/ns[:, 1], [0.25, 0.50, 0.75])
            vals = [*ms, *q, np.median(ns[:, 0]-ns[:, 1])/1e6]
            fields = ('modular_ms', 'manual_ms', 'ratio_q1', 'ratio', 'ratio_q3', 'paired_delta_ms')
            np.testing.assert_allclose(vals, [saved[stage][k] for k in fields], rtol=1e-12, atol=1e-12)
            if stage == 'total':
                suite += ms
    expected = summary['suite_sum_of_total_medians']
    np.testing.assert_allclose([*suite, suite[0]/suite[1]],
                               [expected['modular_ms'], expected['manual_ms'], expected['ratio']])
    return summary, config


def answer(summary, config):
    workloads = summary['workloads']
    suite = summary['suite_sum_of_total_medians']
    lines = summary['source_lines']
    speed = 100*(suite['ratio']-1)
    totals = [r['total']['ratio'] for r in workloads.values()]
    changed = [r['graph']['ratio'] for n, r in workloads.items()
               if n not in ('boston_housing_continuous', 'sachs_continuous')]
    scale = [workloads[f'scale{n}'] for n in (8, 16, 32)]
    graph_times = ', '.join(f'{r["graph"]["modular_ms"]:.2f} vs {r["graph"]["manual_ms"]:.2f}' for r in scale)
    biggest = scale[-1]['total']
    sample_scores = []
    for name in ('linear20_fixture', 'latent_pag1'):
        m = workloads[name]['metrics']
        sample_scores.append(f'{m["precision"]:.3f}/{m["recall"]:.3f}/{m["shd"]}')
    suite_effect = ('higher' if speed >= 0 else 'lower')
    headline = ('No, not on this benchmark.' if speed >= 0 else 'Yes in aggregate on this run, but not consistently.')
    return dict(
        design=[
            'Hypothesis: causal-learn’s modular graph utilities reduce elapsed pipeline time. Compare them against hand-written Python/NumPy graph construction, conversion and scoring, holding each discovery algorithm and its settings fixed (the two arms independently run the same causal-learn PC, FCI, GES or exact BIC search).',
            'Run 12 workloads on 4–32 variables: the offline Dataset loader benchmarks (Airfoil, Boston Housing, continuous Sachs), repository fixtures (linear Gaussian, discrete Asia and Sachs, and two latent-variable cases), and a fixed-2,000-row sparse linear-Gaussian sweep at 8, 16 and 32 nodes. Compare estimates and references in the same graph representation and node order; produce consistent DAG extensions for Airfoil and the exact-search fixture.',
            f'After output-equivalence checks and warmups, time {config["paired_repeats"]} balanced randomized modular-first/manual-first pairs per workload with one numerical thread. Separate graph setup/processing from discovery and report paired ratios and IQRs. Total wall time covers both stages, excluding shared data loading, imports, validation and reporting. Count backend source lines as a code-size proxy, not as development time.',
            'Verify endpoint matrices and scores exactly. Where a matched reference exists, compute skeleton precision and recall and count one SHD edit per node pair whose endpoints differ. The three continuous loader datasets have no matched graph reference here, so check output agreement but do not report causal accuracy for them.',
        ],
        conclusion=(f'{headline} Summing the median total runtimes across the 12 workloads gave '
                    f'{suite["modular_ms"]/1000:.3f} s modular vs {suite["manual_ms"]/1000:.3f} s manual '
                    f'({abs(speed):.1f}% {suite_effect} for modular). Per-workload median paired total-time ratios '
                    f'(modular/manual) ranged from {min(totals):.3f} to {max(totals):.3f}. On workloads with '
                    f'graph conversion or scoring, modular graph stages took {min(changed):.1f}–{max(changed):.1f}× '
                    f'as long; discovery diluted that difference in the full pipeline. At 8, 16 and 32 nodes in '
                    f'the controlled sweep, median graph times were {graph_times} ms (modular vs manual). '
                    f'At 32 nodes the median paired total-time ratio was {biggest["ratio"]:.3f} '
                    f'(IQR {biggest["ratio_q1"]:.3f}–{biggest["ratio_q3"]:.3f}). All graphs and all defined '
                    f'scores agreed between arms; for example, precision/recall/SHD was {sample_scores[0]} on '
                    f'the 20-node fixture and {sample_scores[1]} on the first PAG fixture. The modular backend '
                    f'used {lines["modular"]} nonblank, noncomment lines vs {lines["manual"]} for manual: less '
                    'pipeline code, but not a runtime advantage over this baseline. Reproduce with '
                    './reproduce_exp_bench.sh; paired timings and verified summaries are in exp_bench_results/.'),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=Path('/data/causal'))
    parser.add_argument('--output', type=Path, default=ROOT / 'exp_bench_results')
    parser.add_argument('--answer', type=Path, default=None)
    parser.add_argument('--repeats', type=int, default=32)
    args = parser.parse_args()
    if args.repeats < 2 or args.repeats % 2:
        parser.error('use a positive, even repetition count (minimum 2)')
    args.output.mkdir(parents=True, exist_ok=True)
    cases, rows, config = run(workloads(args.data_dir), args.repeats, args.output)
    write_json(args.output / 'summary.json', summarize(cases, rows, config))
    summary, config = verify_saved(args.output)
    print('Verified graph and timing artifacts.')
    for name, row in summary['workloads'].items():
        graph, total = row['graph'], row['total']
        print(f'{name:27} graph {graph["modular_ms"]:8.3f}/{graph["manual_ms"]:8.3f} ms, '
              f'total {total["modular_ms"]:8.3f}/{total["manual_ms"]:8.3f} ms, '
              f'total ratio {total["ratio"]:.3f} [{total["ratio_q1"]:.3f}, {total["ratio_q3"]:.3f}]')
    if args.answer:
        write_json(args.answer, answer(summary, config))


if __name__ == '__main__':
    main()
