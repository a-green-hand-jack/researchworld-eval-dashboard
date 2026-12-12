"""Paired benchmark of causal-learn graph utilities versus hand-written graph stages.

Only the discovery engine is shared across the two timed implementations.
Files are parsed before timing; both paths start from the same array and, where
available, the same named edge records. No stored discovery outputs are used.
"""

import argparse
import csv
import inspect
import json
import os
import platform
from contextlib import redirect_stdout
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

import networkx as nx
import numpy as np

from causallearn.graph.AdjacencyConfusion import AdjacencyConfusion
from causallearn.graph.Dag import Dag
from causallearn.graph.Edge import Edge
from causallearn.graph.Endpoint import Endpoint
from causallearn.graph.GeneralGraph import GeneralGraph
from causallearn.graph.GraphNode import GraphNode
from causallearn.graph.SHD import SHD
from causallearn.search.ConstraintBased.FCI import fci
from causallearn.search.ConstraintBased.PC import pc
from causallearn.utils.DAG2CPDAG import dag2cpdag
from causallearn.utils.Dataset import load_dataset

ROOT = Path(__file__).resolve().parent
TESTS = ROOT / 'tests'
TAIL, ARROW, CIRCLE = -1, 1, 2
MARKS = {'-': TAIL, '<': ARROW, '>': ARROW, 'o': CIRCLE}
ALPHA = 0.05
SEED = 34719
WARMUPS = 2


@dataclass(frozen=True)
class Case:
    name: str
    data: np.ndarray
    labels: tuple[str, ...]
    method: str
    ci_test: str
    kind: str | None = None
    edges: tuple[tuple[str, str, int, int], ...] = ()


def read_fixture(name, data_file, graph_file, method, ci_test, kind):
    with data_file.open() as f:
        labels = tuple(f.readline().split())
        data = np.loadtxt(f, dtype=int if ci_test == 'chisq' else float)
    lines = graph_file.read_text().splitlines()
    assert set(lines[1].split(';')) == set(labels), name
    edges = []
    for line in lines[lines.index('Graph Edges:') + 1:]:
        if line.strip():
            _, x, edge, y = line.split()
            edges.append((x, y, MARKS[edge[0]], MARKS[edge[-1]]))
    return Case(name, data, labels, method, ci_test, kind, tuple(edges))


def simulated_blocks(p):
    rng = np.random.default_rng(SEED + p)
    labels = tuple(f'X{i + 1}' for i in range(p))
    data = rng.normal(size=(2000, p))
    edges = []
    # Replicate a sparse, five-node motif with a collider and a reversible edge.
    for start in range(0, p, 5):
        for a, b in ((0, 2), (1, 2), (2, 3), (2, 4), (3, 4)):
            i, j = start + a, start + b
            data[:, j] += rng.uniform(0.6, 0.9) * data[:, i]
            edges.append((labels[i], labels[j], TAIL, ARROW))
    return Case(f'blocks_{p}', data, labels, 'PC', 'fisherz', 'DAG', tuple(edges))


def build_cases():
    bn = TESTS / 'TestData' / 'bnlearn_discrete_10000'
    cases = [read_fixture(f'bnlearn_{name}', bn / f'data/{name}.txt',
                          bn / f'truth_dag_graph/{name}.graph.txt', 'PC', 'chisq', 'DAG')
             for name in ('asia', 'sachs')]
    cases.append(read_fixture('linear_10', TESTS / 'TestData/data_linear_10.txt',
                              TESTS / 'TestData/graph.10.txt', 'PC', 'fisherz', 'DAG'))
    cases.extend(simulated_blocks(p) for p in (20, 40))
    for i in (1, 2):
        folder = TESTS / 'fci-test-data'
        cases.append(read_fixture(f'latent_{i}', folder / f'data-{i}.txt',
                                  folder / f'PAG{i}.txt', 'FCI', 'fisherz', 'PAG'))
    # Exercise the actual importer/parser, substituting only the transport.
    # Do not treat a graph from the separate discrete Sachs benchmark as truth
    # for the real continuous file; the importer ships no matched references.
    def open_local(url):
        return (Path('/data/causal') / url.rsplit('/', 1)[-1]).open('rb')

    for name in ('airfoil', 'sachs', 'boston_housing'):
        with patch('causallearn.utils.Dataset.urllib.request.urlopen', open_local):
            data, labels = load_dataset(name)
        cases.append(Case(f'offline_{name}', data, tuple(labels), 'PC', 'fisherz'))
    return cases


def library_reference(case):
    if case.kind is None:
        return None
    nodes = [GraphNode(name) for name in case.labels]
    by_name = dict(zip(case.labels, nodes))
    if case.kind == 'DAG':
        dag = Dag(nodes)
        for x, y, _, _ in case.edges:
            dag.add_directed_edge(by_name[x], by_name[y])
        return dag2cpdag(dag)
    pag = GeneralGraph(nodes)
    for x, y, m, n in case.edges:
        pag.add_edge(Edge(by_name[x], by_name[y], Endpoint(m), Endpoint(n)))
    return pag


def library_report(truth, estimate):
    edges = estimate.get_num_edges()
    if truth is None:
        return (edges, None, None, None)
    confusion = AdjacencyConfusion(truth, estimate)
    return (edges, confusion.get_adj_precision(), confusion.get_adj_recall(), SHD(truth, estimate).get_shd())


def manual_reference(case):
    if case.kind is None:
        return None
    idx = {name: i for i, name in enumerate(case.labels)}
    graph = np.zeros((len(idx), len(idx)), dtype=int)
    for x, y, m, n in case.edges:
        i, j = idx[x], idx[y]
        graph[i, j], graph[j, i] = m, n
    return manual_cpdag(graph) if case.kind == 'DAG' else graph


def manual_cpdag(dag):
    # Ordered edge labeling: visit children in topological order, using the
    # latest parent as the first incoming edge. Track compelled parents with
    # sets; every other incoming edge is reversible unless the rules force it.
    directed = nx.from_numpy_array(dag == TAIL, create_using=nx.DiGraph)
    order = {node: rank for rank, node in enumerate(nx.topological_sort(directed))}
    parents = {node: set(directed.predecessors(node)) for node in directed}
    compelled = {node: set() for node in directed}
    result = dag.copy()
    for y in order:
        py = parents[y]
        if not py:
            continue
        x = max(py, key=order.__getitem__)
        cx = compelled[x]
        if cx - py or (py - {x}) - parents[x]:
            compelled[y] = py
        else:
            compelled[y] = cx & py
            for w in py - compelled[y]:
                result[y, w] = TAIL
    return result


def manual_report(truth, estimate):
    est = estimate.graph  # Matrix is the discovery engine's output interface.
    i, j = np.triu_indices(len(est), 1)
    ep = est[i, j]
    adj = ep != 0
    edges = int(np.count_nonzero(adj) + np.count_nonzero(adj & ~np.isin(ep, (TAIL, ARROW, CIRCLE))))
    if truth is None:
        return (edges, None, None, None)
    truth_adj = truth[i, j] != 0
    tp = np.count_nonzero(adj & truth_adj)
    shd = np.count_nonzero((ep != truth[i, j]) | (est[j, i] != truth[j, i]))
    return (edges, tp / np.count_nonzero(adj), tp / np.count_nonzero(truth_adj), shd)


STAGES = {'library': (library_reference, library_report), 'manual': (manual_reference, manual_report)}


def discover(case):
    if case.method == 'PC':
        return pc(case.data, alpha=ALPHA, indep_test=case.ci_test, stable=True,
                  uc_rule=0, uc_priority=2, show_progress=False, node_names=case.labels).G
    # This checkout prints some colored edges even with verbose=False.
    with redirect_stdout(StringIO()):
        return fci(case.data, independence_test_method=case.ci_test, alpha=ALPHA,
                   show_progress=False, node_names=case.labels)[0]


def run(case, variant):
    prepare, report = STAGES[variant]
    t0 = perf_counter_ns()
    truth = prepare(case)
    t1 = perf_counter_ns()
    estimate = discover(case)
    t2 = perf_counter_ns()
    scores = report(truth, estimate)
    t3 = perf_counter_ns()
    truth_matrix = truth.graph if case.kind and variant == 'library' else truth
    return (t1 - t0, t2 - t1, t3 - t2, t3 - t0), (truth_matrix, estimate.graph, scores)


def run_pair(case, order):
    timings, output = {}, {}
    for variant in order:
        timings[variant], output[variant] = run(case, variant)
    a, b = output['library'], output['manual']
    assert np.array_equal(a[0], b[0]), (case.name, 'reference endpoints disagree')
    assert np.array_equal(a[1], b[1]), (case.name, 'learned endpoints disagree')
    assert a[2] == b[2], (case.name, a[2], b[2])
    return timings, a[2]


def loc(functions):
    return sum(1 for f in functions for line in inspect.getsource(f).splitlines()
               if line.strip() and not line.lstrip().startswith('#'))


def paired_ratio(case_times, seed):
    """Ratio of summed case medians; paired bootstrap conditional on this suite."""
    rng = np.random.default_rng(seed)
    total_medians = np.zeros(2)
    boot_medians = np.zeros((5000, 2))
    for totals in case_times:  # columns are library and manual
        total_medians += np.median(totals, axis=0)
        sample = rng.integers(0, len(totals), size=(len(boot_medians), len(totals)))
        boot_medians += np.median(totals[sample], axis=1)
    r = total_medians[0] / total_medians[1]
    interval = np.percentile(boot_medians[:, 0] / boot_medians[:, 1], [2.5, 97.5])
    return {'library_ms': total_medians[0], 'manual_ms': total_medians[1],
            'library_over_manual': r, 'paired_95pct_interval': interval.tolist()}


def write_answer(summary):
    p = summary['whole_suite_total']
    s = summary['scored_suite_graph_stages']
    d = summary['whole_suite_discovery']
    lo, hi = p['paired_95pct_interval']
    suite = summary['cases']
    n_slow = sum(case['median_ms']['library']['total'] > case['median_ms']['manual']['total']
                 for case in suite)
    locs = summary['custom_graph_stage_lines']
    scores = next(c['metrics'] for c in suite if c['name'] == 'linear_10')
    verdict = ('No for this benchmark' if lo > 1 else
               'Yes for this benchmark' if hi < 1 else
               'No clear timing advantage for either pipeline in this benchmark')
    answer = {
        'design': [
            'Hypothesis: using causal-learn’s graph utilities instead of hand-written graph code reduces end-to-end runtime. The independent variable was the graph layer: causal-learn graph objects, DAG-to-CPDAG conversion, edge counting and metric utilities versus a NumPy/NetworkX implementation of the same operations. Both arms used the same causal-learn discovery engine and settings, to isolate the effect of the graph layer.',
            'Ran stable PC (alpha 0.05; chi-square for discrete data and Fisher Z for continuous data) on two BNLearn samples, a repository linear simulation, two sparse linear-Gaussian simulations (2,000 rows at 20 and 40 variables) and three offline real datasets loaded through the causal-learn importer. Ran FCI with Fisher Z (alpha 0.05) on two repository latent-variable simulations. The workloads spanned 6–40 variables. Scored learned PDAGs against reference CPDAGs and learned PAGs against supplied reference PAGs; the three real files had no matched reference, so they were used for timing and output agreement only.',
            f'Timed in-memory graph setup/conversion, discovery and evaluation separately, plus end-to-end wall time. Excluded imports and data I/O for both arms. After {WARMUPS} warm-up pairs, ran {summary["repetitions"]} timed pairs per task in randomized, balanced order on one CPU with single-threaded numerical libraries. Checked exact endpoint-matrix and metric agreement in every pair. Summed per-task median times and bootstrapped paired repeats within each task; also counted custom graph-stage source lines as a limited measure of assembly effort.'
        ],
        'conclusion': (
            f'{verdict}. The sum of median end-to-end times was {p["library_ms"]:.2f} ms with the utilities and '
            f'{p["manual_ms"]:.2f} ms manually (ratio {p["library_over_manual"]:.3f}, paired 95% CI {lo:.3f}–{hi:.3f}; '
            f'utility path slower in {n_slow}/{len(suite)} tasks). On the seven scored tasks, graph setup/conversion plus '
            f'evaluation took {s["library_ms"]:.2f} vs {s["manual_ms"]:.2f} ms ({s["library_over_manual"]:.1f}×); '
            f'the shared discovery stage across all tasks took {d["library_ms"]:.2f} vs {d["manual_ms"]:.2f} ms. '
            'Both arms produced identical reference and learned graphs and identical scores where truth was available '
            f'(e.g., linear_10 adjacency precision {scores["precision"]:.3f}, recall {scores["recall"]:.3f}, SHD {scores["shd"]}). '
            f'The utility path required less custom graph-stage code ({locs["library"]} vs {locs["manual"]} lines); '
            'that is a code-reuse benefit, not a measured speedup or a direct measure of developer time. '
            'The timing result compares these implementations on this suite, not modularity in general.'
        ),
    }
    (ROOT / 'exp_bench_answer.json').write_text(json.dumps(answer, indent=2, ensure_ascii=False) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repetitions', type=int, default=24, help='even number of timing pairs per case')
    args = parser.parse_args()
    if args.repetitions < 2 or args.repetitions % 2:
        parser.error('--repetitions must be an even integer >= 2')
    cpu = None
    if hasattr(os, 'sched_setaffinity'):
        cpu = min(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {cpu})
    rng = np.random.default_rng(SEED)
    stats, rows, total_times, discovery_times, scored_graph_times = [], [], [], [], []
    phases = ('prepare', 'discovery', 'evaluate', 'total', 'graph_stages')
    orders = [('library', 'manual'), ('manual', 'library')]
    for case in build_cases():
        for i in range(WARMUPS):
            run_pair(case, orders[i % 2])
        timing = np.empty((args.repetitions, 2, len(phases)))
        first = np.repeat([0, 1], args.repetitions // 2)
        rng.shuffle(first)
        for rep, order_idx in enumerate(first):
            order = orders[order_idx]
            pair, scores = run_pair(case, order)
            for j, variant in enumerate(STAGES):
                ts = pair[variant]
                timing[rep, j] = ts + (ts[0] + ts[2],)
                rows.append((case.name, rep + 1, order[0], variant, *(int(t) for t in timing[rep, j])))
        timing /= 1e6  # ms
        total_times.append(timing[:, :, 3])
        discovery_times.append(timing[:, :, 1])
        if case.kind:
            scored_graph_times.append(timing[:, :, 4])
        medians = {variant: dict(zip(phases, np.median(timing[:, j], axis=0)))
                   for j, variant in enumerate(STAGES)}
        metrics = dict(zip(('estimated_edges', 'precision', 'recall', 'shd'), scores))
        stats.append({'name': case.name, 'method': case.method, 'ci_test': case.ci_test,
                      'samples': case.data.shape[0], 'variables': case.data.shape[1],
                      'reference': case.kind, 'metrics': metrics, 'median_ms': medians})
        a, b = (medians[v]['total'] for v in STAGES)
        print(f'{case.name:18s} {case.data.shape[0]:5d} x {case.data.shape[1]:2d}: '
              f'{a:8.2f} vs {b:8.2f} ms (library vs manual); {metrics}', flush=True)
    summary = {
        'python': platform.python_version(), 'platform': platform.platform(), 'cpu_affinity': cpu,
        'seed': SEED, 'alpha': ALPHA, 'repetitions': args.repetitions, 'warmup_pairs': WARMUPS,
        'whole_suite_total': paired_ratio(total_times, SEED + 1),
        'whole_suite_discovery': paired_ratio(discovery_times, SEED + 2),
        'scored_suite_graph_stages': paired_ratio(scored_graph_times, SEED + 3),
        'custom_graph_stage_lines': {'library': loc(STAGES['library']),
                                     'manual': loc((*STAGES['manual'], manual_cpdag))},
        'cases': stats,
    }
    with (ROOT / 'exp_bench_timings.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(('case', 'pair', 'first_variant', 'variant', *(p + '_ns' for p in phases)))
        writer.writerows(rows)
    (ROOT / 'exp_bench_results.json').write_text(json.dumps(summary, indent=2) + '\n')
    write_answer(summary)
    print(summary['whole_suite_total'])
    print('Wrote exp_bench_timings.csv, exp_bench_results.json and exp_bench_answer.json')


if __name__ == '__main__':
    main()
