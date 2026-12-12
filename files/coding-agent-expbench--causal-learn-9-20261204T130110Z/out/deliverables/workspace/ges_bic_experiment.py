"""Demonstrate observational GES-BIC on a known linear Gaussian causal model."""

import json
from itertools import combinations
from pathlib import Path

import numpy as np
from causallearn.search.ScoreBased.GES import ges


ROOT = Path(__file__).resolve().parent
NAMES = ("A", "B", "C", "D", "E")
INDEX = {name: i for i, name in enumerate(NAMES)}
PAIRS = tuple(combinations(range(len(NAMES)), 2))
# Parent, child, coefficient, listed in a valid simulation order.
MODEL = (("A", "B", 0.45), ("B", "C", 0.85), ("D", "C", -0.70), ("C", "E", 0.70))
NOISE_SD = (1.0, 1.2, 0.9, 1.1, 1.3)
TRUTH_DAG = {(a, b) for a, b, _ in MODEL}
# B -> C <- D must be preserved; E -> C would create extra colliders.
# Reversing A -> B changes neither the skeleton nor the unshielded colliders.
TRUTH_DIRECTED = TRUTH_DAG - {("A", "B")}
TRUTH_UNDIRECTED = {("A", "B")}
SIZES = (100, 500, 5000)
TRIALS = 100
SEED = 20251120
SCORE = "local_score_BIC"


def simulate(n, seed):
    """One row per observation, with independent Gaussian structural errors."""
    data = np.random.default_rng(seed).normal(size=(n, len(NAMES))) * NOISE_SD
    for parent, child, beta in MODEL:
        data[:, INDEX[child]] += beta * data[:, INDEX[parent]]
    return data


def decode(matrix):
    """Read causal-learn endpoint pairs, visiting each unordered pair once."""
    directed, undirected = set(), set()
    for i, j in PAIRS:
        ends = (matrix[i, j], matrix[j, i])
        if ends == (-1, 1):
            directed.add((NAMES[i], NAMES[j]))
        elif ends == (1, -1):
            directed.add((NAMES[j], NAMES[i]))
        elif ends == (-1, -1):
            undirected.add((NAMES[i], NAMES[j]))
        elif ends != (0, 0):
            raise ValueError(f"Unexpected GES endpoints at {(i, j)}: {ends}")
    return directed, undirected


def edge_states(directed, undirected):
    """Map each present unordered pair to its type and direction."""
    states = {tuple(sorted(edge)): edge for edge in directed}
    states.update({edge: "undirected" for edge in undirected})
    return states


def measure(learned, known, prefix, counts):
    counts[f"{prefix}_tp"] += len(learned & known)
    counts[f"{prefix}_predicted"] += len(learned)
    counts[f"{prefix}_true"] += len(known)


def edge_strings(edges, symbol):
    return [f"{a}{symbol}{b}" for a, b in sorted(edges)]


def run():
    truth = edge_states(TRUTH_DIRECTED, TRUTH_UNDIRECTED)
    seeds = iter(np.random.SeedSequence(SEED).spawn(len(SIZES) * TRIALS))
    summary = []
    exemplar = None
    for n in SIZES:
        counts = dict.fromkeys(("exact_cpdag_matches", "pair_edits"), 0)
        for prefix in ("skeleton", "directed", "undirected"):
            counts.update(dict.fromkeys((f"{prefix}_{c}" for c in ("tp", "predicted", "true")), 0))
        for trial in range(TRIALS):
            data = simulate(n, next(seeds))
            # The algorithm receives observations and labels only, not the generating DAG.
            record = ges(data, score_func=SCORE, maxP=len(NAMES) - 1, node_names=list(NAMES))
            matrix = record["G"].graph
            directed, undirected = decode(matrix)
            learned = edge_states(directed, undirected)
            measure(learned.keys(), truth.keys(), "skeleton", counts)
            measure(directed, TRUTH_DIRECTED, "directed", counts)
            measure(undirected, TRUTH_UNDIRECTED, "undirected", counts)
            counts["exact_cpdag_matches"] += learned == truth
            counts["pair_edits"] += sum(learned.get(pair) != truth.get(pair)
                                        for pair in learned.keys() | truth.keys())
            # Report the first trial at the largest size, regardless of its performance.
            if n == SIZES[-1] and trial == 0:
                exemplar = {
                    "n": n,
                    "trial": trial + 1,
                    "graph_matrix": matrix.tolist(),
                    "directed": edge_strings(directed, "->"),
                    "undirected": edge_strings(undirected, "---"),
                    "ges_score": float(np.asarray(record["score"]).item()),
                    "insertions": len(record["update1"]),
                    "deletions": len(record["update2"]),
                }
        row = {"n": n, "trials": TRIALS, **counts, "mean_pair_edits": counts["pair_edits"] / TRIALS}
        for prefix in ("skeleton", "directed", "undirected"):
            tp = row[f"{prefix}_tp"]
            predicted = row[f"{prefix}_predicted"]
            row[f"{prefix}_precision"] = tp / predicted if predicted else None
            row[f"{prefix}_recall"] = tp / row[f"{prefix}_true"]
        summary.append(row)
    return {
        "node_order": NAMES,
        "model": MODEL,
        "noise_sd": NOISE_SD,
        "truth_dag": edge_strings(TRUTH_DAG, "->"),
        "truth_cpdag_directed": edge_strings(TRUTH_DIRECTED, "->"),
        "truth_cpdag_undirected": edge_strings(TRUTH_UNDIRECTED, "---"),
        "seed": SEED,
        "score_func": SCORE,
        "max_p": len(NAMES) - 1,
        "example": exemplar,
        "summary": summary,
    }


def write_json(name, value):
    (ROOT / name).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def make_answer(result):
    example = result["example"]
    rows = result["summary"]
    small = rows[0]
    match_counts = ", ".join(
        f"{row['exact_cpdag_matches']}/{row['trials']} trials at n={row['n']}" for row in rows
    )
    learned = ", ".join(example["directed"] + example["undirected"])
    return {
        "design": [
            "Simulate observational data from A->B->C<-D and C->E with independent Gaussian errors and no hidden confounders. Hold the graph, coefficients, and noise distributions fixed; vary sample size (100, 500, 5000) with 100 independently seeded datasets per size. Hypothesis: larger samples improve recovery of the causal equivalence class.",
            "Run the repository's ges(X, score_func='local_score_BIC') on observations only. GES greedily adds and then removes edges when doing so improves the BIC-based score. Decode M = result['G'].graph: (-1, 1) for (M[i,j], M[j,i]) means i->j, (1, -1) means j->i, (-1, -1) means i---j, and (0, 0) means no edge.",
            "Evaluate against the true CPDAG, not the fully oriented generating DAG: B->C<-D is a collider, C->E must point away from C to avoid new colliders, and A---B can point either way without changing the equivalence class. Measure exact CPDAG recovery, edge precision and recall by type, and the number of unordered node pairs with an incorrect edge state.",
        ],
        "conclusion": (
            f"GES-BIC recovered the exact CPDAG in {match_counts}. At n={small['n']}, "
            f"it found {small['skeleton_tp']}/{small['skeleton_true']} true adjacencies and "
            f"{small['directed_tp']}/{small['directed_true']} compelled arrows, but correctly "
            f"reported A---B in only {small['undirected_tp']}/{small['undirected_true']} trials. "
            f"The first n={example['n']} fit returned {learned}. "
            "In this model, larger samples improved recovery of the equivalence class, "
            "but observational data did not identify the direction of A---B. The undirected "
            "edge indicates orientation ambiguity, not causation in both directions."
        ),
    }


def percent(value):
    return "n/a" if value is None else f"{value:.1%}"


def main():
    result = run()
    write_json("ges_bic_results.json", result)
    write_json("exp_bench_answer.json", make_answer(result))
    print(f"Ground-truth DAG: {', '.join(result['truth_dag'])}")
    print("Ground-truth CPDAG: " + ", ".join(result["truth_cpdag_directed"] + result["truth_cpdag_undirected"]))
    example = result["example"]
    print(f"Example at n={example['n']}, trial {example['trial']}; matrix order: {', '.join(NAMES)}")
    print(np.array(example["graph_matrix"]))
    print("Decoded edges: " + ", ".join(example["directed"] + example["undirected"]))
    print(f"GES score: {example['ges_score']:.3f}; {example['insertions']} insertions, {example['deletions']} deletions")
    print("     n | exact CPDAG | skeleton P/R | directed P/R | undirected P/R | mean pair edits")
    for row in result["summary"]:
        pairs = " | ".join(
            f"{percent(row[f'{p}_precision'])}/{percent(row[f'{p}_recall'])}"
            for p in ("skeleton", "directed", "undirected")
        )
        print(f"{row['n']:6d} | {row['exact_cpdag_matches']:4d}/{TRIALS}    | {pairs} | {row['mean_pair_edits']:.2f}")


if __name__ == "__main__":
    main()
