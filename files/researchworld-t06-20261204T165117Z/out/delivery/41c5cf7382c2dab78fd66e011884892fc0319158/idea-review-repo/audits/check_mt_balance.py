"""Independently check the pinned MT-Bench schedules, without loading labels."""

import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
from pathlib import Path

from pyarrow.parquet import read_table

SOURCES = {
    "human": (
        "human-00000-of-00001-25f4910818759289.parquet",
        "4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769",
    ),
    "gpt4_pair": (
        "gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet",
        "57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71",
    ),
}


def rows(path: Path):
    cols = ["question_id", "turn", "model_a", "model_b", "conversation_a", "conversation_b"]
    for row in read_table(path, columns=cols).to_pylist():
        a, b = sorted((row["model_a"], row["model_b"]))
        if a == b:
            raise ValueError("unexpected self-comparison")
        x, y = row["conversation_a"], row["conversation_b"]
        yield (row["question_id"], row["turn"], a, b), (x, y) if a == row["model_a"] else (y, x)


def summarize(name, keys):
    counts = Counter((a, b) for _, _, a, b in keys)
    blocks = Counter((q, t) for q, t, _, _ in keys)
    roster = sorted({i for pair in counts for i in pair})
    pairs = list(combinations(roster, 2))

    def n(a, b):
        return counts[tuple(sorted((a, b)))]

    balanced = sum(
        all(n(u, j) == n(v, j) for j in roster if j not in (u, v)) for u, v in pairs
    )
    lo, hi = min(counts[p] for p in pairs), max(counts[p] for p in pairs)
    print(
        f"{name}: {len(keys)} unique cells, {len(counts)} dyads ({lo}–{hi} cells/dyad), "
        f"{balanced} balance-eligible contrasts, "
        f"{sum(v == len(pairs) for v in blocks.values())}/{len(blocks)} full question × turn blocks; "
        f"{lo * len(pairs)} cells after equal-count thinning."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path, help="directory with both pinned parquet filenames")
    data_dir = parser.parse_args().data_dir
    paths = {}
    for name, (filename, digest) in SOURCES.items():
        path = data_dir / filename
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"checksum mismatch: {path}")
        paths[name] = path
    gpt_rows = list(rows(paths["gpt4_pair"]))
    gpt = dict(gpt_rows)
    if len(gpt) != len(gpt_rows):
        raise ValueError("GPT-4 keys are not unique")
    human_keys = set()
    count = 0
    for key, answers in rows(paths["human"]):
        if gpt.get(key) != answers:
            raise ValueError(f"missing or mismatched model answers at {key}")
        human_keys.add(key)
        count += 1
    print(f"{count} human rows checked for same model answers on GPT-4 cells.")
    summarize("Native GPT-4", gpt)
    summarize("Common exposure", human_keys)


if __name__ == "__main__":
    main()
