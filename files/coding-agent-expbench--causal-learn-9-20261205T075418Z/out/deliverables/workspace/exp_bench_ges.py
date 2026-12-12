"""Recover a known observational equivalence class using this checkout's GES."""

import json
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
from causallearn.graph.Dag import Dag
from causallearn.graph.GraphNode import GraphNode
from causallearn.search.ScoreBased.GES import ges
from causallearn.utils.DAG2CPDAG import dag2cpdag

ROOT = Path(__file__).resolve().parent
NAMES = ("D", "A", "B", "C", "E")  # Also the topological/data column order.
DAG_EDGES = (("D", "A", 0.45), ("A", "C", 1.0), ("B", "C", 1.0), ("C", "E", 0.9))
NOISE_SD = (1.0, 1.2, 0.9, 1.1, 1.3)
SAMPLE_SIZES = (100, 1_000, 5_000)
SEEDS = range(50)
SCORE = "local_score_BIC"
MAX_P = len(NAMES) - 1


def simulate(seed):
    """One row is an i.i.d. draw; each child is its noise plus weighted parents."""
    data = np.random.default_rng(seed).standard_normal((max(SAMPLE_SIZES), len(NAMES)))
    data *= NOISE_SD
    for child_index, child in enumerate(NAMES):
        for parent, target, weight in DAG_EDGES:
            if target == child:
                data[:, child_index] += weight * data[:, NAMES.index(parent)]
    return data


def true_cpdag():
    nodes = {name: GraphNode(name) for name in NAMES}
    dag = Dag(list(nodes.values()))
    for parent, child, _ in DAG_EDGES:
        dag.add_directed_edge(nodes[parent], nodes[child])
    return dag2cpdag(dag).graph


def decode(matrix, names):
    """Map each unordered pair to its directed or undirected edge, if present."""
    if matrix.shape != (len(names), len(names)) or matrix.diagonal().any():
        raise ValueError("Expected a square endpoint matrix with a zero diagonal")
    edges = {}
    for i, j in combinations(range(len(names)), 2):
        a, b = names[i], names[j]
        endpoints = (matrix[i, j], matrix[j, i])
        if endpoints == (-1, 1):
            edges[a, b] = (a, "->", b)
        elif endpoints == (1, -1):
            edges[a, b] = (b, "->", a)
        elif endpoints == (-1, -1):
            edges[a, b] = (a, "---", b)
        elif endpoints != (0, 0):
            raise ValueError(f"Unexpected endpoints for {a}, {b}: {endpoints}")
    return edges


def measure(learned, truth):
    shared = learned.keys() & truth.keys()
    correct = [truth[pair] for pair in shared if learned[pair] == truth[pair]]
    shd = len(learned.keys() | truth.keys()) - len(correct)
    return {
        "exact": int(shd == 0),
        "shd": shd,
        "skeleton_tp": len(shared),
        "skeleton_predicted": len(learned),
        "skeleton_true": len(truth),
        "directed_tp": sum(edge[1] == "->" for edge in correct),
        "directed_true": sum(edge[1] == "->" for edge in truth.values()),
        "undirected_tp": sum(edge[1] == "---" for edge in correct),
        "undirected_true": sum(edge[1] == "---" for edge in truth.values()),
    }


def run():
    matrix = true_cpdag()
    truth = decode(matrix, NAMES)
    runs = []
    totals = {n: Counter() for n in SAMPLE_SIZES}
    for seed in SEEDS:
        data = simulate(seed)
        for n in SAMPLE_SIZES:
            record = ges(data[:n], score_func=SCORE, maxP=MAX_P, node_names=list(NAMES))
            graph = record["G"]
            assert tuple(node.get_name() for node in graph.get_nodes()) == NAMES
            learned = decode(graph.graph, NAMES)
            metrics = measure(learned, truth)
            runs.append({
                "seed": seed,
                "n": n,
                "matrix": graph.graph.tolist(),
                "edges": [" ".join(edge) for edge in learned.values()],
                "bic_cost": round(np.asarray(record["score"]).item(), 8),
                "forward_inserts": len(record["update1"]),
                "backward_deletes": len(record["update2"]),
                "metrics": metrics,
            })
            totals[n].update(metrics)
    return {
        "node_order": NAMES,
        "dag_edges_with_coefficients": DAG_EDGES,
        "noise_sd": NOISE_SD,
        "score_func": SCORE,
        "bic_penalty_multiplier": 2,  # Hard-coded for this score in the local GES.
        "maxP": MAX_P,
        "true_cpdag": matrix.tolist(),
        "runs": runs,
        "totals_by_sample_size": totals,
    }


def verify_saved_results(results):
    # Separate hand-derived reference: collider at C and no extra collider at C,
    # so C -> E; reversing D -> A alone leaves skeleton and collider unchanged.
    ref = np.array([
        [ 0, -1,  0,  0,  0],
        [-1,  0,  0, -1,  0],
        [ 0,  0,  0, -1,  0],
        [ 0,  1,  1,  0, -1],
        [ 0,  0,  0,  1,  0],
    ])
    assert tuple(results["node_order"]) == NAMES
    assert np.array_equal(results["true_cpdag"], ref)
    # A reverse arrow, a reversible edge and an absent pair in one fixture.
    fixture = np.array([[0, 1, -1], [-1, 0, 0], [-1, 0, 0]])
    assert decode(fixture, ("X", "Y", "Z")) == {
        ("X", "Y"): ("Y", "->", "X"), ("X", "Z"): ("X", "---", "Z")
    }
    assert [(r["seed"], r["n"]) for r in results["runs"]] == [
        (seed, n) for seed in SEEDS for n in SAMPLE_SIZES
    ]
    totals = {str(n): Counter() for n in SAMPLE_SIZES}
    for row in results["runs"]:
        matrix = np.array(row["matrix"])
        assert matrix.shape == ref.shape and not matrix.diagonal().any()
        assert np.isfinite(row["bic_cost"])
        forward_arrows = (matrix == -1) & (matrix.T == 1)
        undirected = np.triu((matrix == -1) & (matrix.T == -1), k=1)
        present = np.triu((matrix != 0) | (matrix.T != 0), k=1)
        assert present.sum() == forward_arrows.sum() + undirected.sum()
        assert row["forward_inserts"] - row["backward_deletes"] == present.sum()
        labels = {f"{NAMES[i]} -> {NAMES[j]}" for i, j in zip(*np.where(forward_arrows))}
        labels |= {f"{NAMES[i]} --- {NAMES[j]}" for i, j in zip(*np.where(undirected))}
        assert len(row["edges"]) == len(labels) and set(row["edges"]) == labels
        mismatch = matrix != ref
        expected = {
            "exact": int(np.array_equal(matrix, ref)),
            "shd": np.triu(mismatch | mismatch.T, k=1).sum(),
            "skeleton_tp": (present & (ref != 0)).sum(),
            "skeleton_predicted": present.sum(),
            "skeleton_true": 4,
            "directed_tp": (forward_arrows & (ref.T == 1)).sum(),
            "directed_true": 3,
            "undirected_tp": int(undirected[0, 1]),
            "undirected_true": 1,
        }
        assert row["metrics"] == expected, row
        totals[str(row["n"])].update(expected)
    assert results["totals_by_sample_size"] == totals


def answer(results):
    total = results["totals_by_sample_size"]
    conditions = [f'{total[str(n)]["exact"]}/{len(SEEDS)} at n={n:,}' for n in SAMPLE_SIZES]
    smallest = total[str(min(SAMPLE_SIZES))]
    largest = total[str(max(SAMPLE_SIZES))]
    example = next(r for r in results["runs"] if r["seed"] == 0 and r["n"] == max(SAMPLE_SIZES))

    def pct(num, den):
        return f"{100 * num / den:.1f}%"

    return {
        "design": [
            "Hypothesis: GES with Gaussian BIC recovers the true observational equivalence class more often with more data. Simulate 50 independent datasets from the known DAG D → A → C ← B, C → E, with independent Gaussian errors and no hidden variables. Use matched prefixes of 100, 1,000 and 5,000 rows to vary sample size while keeping the data-generating model and search settings fixed.",
            "Run ges(X, score_func='local_score_BIC', maxP=4, node_names=['D', 'A', 'B', 'C', 'E']). GES searches for score-improving insertions, then deletions (this checkout uses BIC penalty multiplier 2). Extract the completed partially directed acyclic graph (CPDAG) from record['G'].graph: for i ≠ j, M[i,j]=-1 and M[j,i]=1 means i → j; (-1,-1) means i — j, and (0,0) means no edge.",
            "Compare with the CPDAG of the generating DAG rather than requiring every simulated arrow to be recovered. Measure exact graph matches, pooled skeleton precision and recall, and recovery of compelled directions and reversible adjacencies. Run ./reproduce_exp_bench.sh to regenerate the per-run matrices and metrics in exp_bench_results.json.",
        ],
        "conclusion": (
            f"GES–BIC recovered the exact true CPDAG in {', '.join(conditions[:-1])}, and {conditions[-1]}. "
            f"At 100 rows, it recovered {smallest['directed_tp']}/{smallest['directed_true']} compelled arrows, "
            f"but D — A in only {smallest['undirected_tp']}/{smallest['undirected_true']} runs. "
            f"At 5,000 rows, pooled skeleton precision and recall were "
            f"{pct(largest['skeleton_tp'], largest['skeleton_predicted'])} and "
            f"{pct(largest['skeleton_tp'], largest['skeleton_true'])}, respectively. "
            f"The seed-0 graph at 5,000 rows contained {', '.join(example['edges'])}. "
            "The undirected D — A edge is not a failure to detect a link: both orientations occur in the true Markov equivalence class. "
            "Under the simulation's causal assumptions, the directed edges are compelled, but observational GES–BIC does not identify a unique causal DAG."
        ),
    }


def main():
    results_path = ROOT / "exp_bench_results.json"
    results_path.write_text(json.dumps(run(), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    results = json.loads(results_path.read_text(encoding="utf-8"))
    verify_saved_results(results)
    response = json.dumps(answer(results), indent=2, ensure_ascii=False)
    (ROOT / "exp_bench_answer.json").write_text(response + "\n", encoding="utf-8")
    print(response)


if __name__ == "__main__":
    main()
