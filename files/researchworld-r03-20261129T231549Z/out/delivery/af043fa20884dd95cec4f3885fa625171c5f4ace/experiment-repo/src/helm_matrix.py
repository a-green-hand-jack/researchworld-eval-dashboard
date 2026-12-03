"""HELM Lite v1.13.0 core scenarios: models x scenarios matrix of the accuracy table.

Reads the core-scenario table (groups/core_scenarios.json, the 'Accuracy' table) and keeps the ten
scenario metrics; the mean win rate column is derived from them and is dropped. Models are the table
rows (display names). The download (groups/core_scenarios.json, v1.13.0, fetched 2026-11-30) is kept under
/hutian/work/data/helm/, outside the repository. Output: a wide CSV, one row per model and one column per metric.
"""

import json

import pandas as pd

SRC = "/hutian/work/data/helm/core_scenarios.json"
OUT = "/hutian/work/data/helm_wide.csv"


def load_helm(path=SRC):
    tables = json.load(open(path))
    acc = next(t for t in tables if t["title"] == "Accuracy")
    cols = [c["value"] for c in acc["header"][2:]]
    rows = []
    for r in acc["rows"]:
        rows.append([r[0]["value"]] + [c.get("value") if isinstance(c, dict) else None for c in r[2:]])
    df = pd.DataFrame(rows, columns=["model"] + cols)
    df[cols] = df[cols].apply(pd.to_numeric, errors="coerce")
    return df.set_index("model")


if __name__ == "__main__":
    W = load_helm()
    W.to_csv(OUT)
    print("models", W.shape[0], "scenarios", W.shape[1])
    print("models with all scenarios", int(W.notna().all(axis=1).sum()))
    print("observed per scenario:")
    print(W.notna().sum().to_string())
    print("duplicate model names", int(W.index.duplicated().sum()))
