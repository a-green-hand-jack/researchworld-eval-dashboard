"""Collect the validity checks that are written as per-cell json files into the delivered results.
usage: export_validity.py -> results/e0d.csv (prefix-of-stream grid runs vs freshly seeded runs, from scripts/e0d.py),
                             results/validity_trees.json (TreeSHAP vs the exact tables, scripts/validity_trees.py, one entry per dataset)"""
import os, glob, json
import pandas as pd

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.path.join(os.path.dirname(__file__), "..", "results")


def main():
    rows, ident = [], []
    for f in sorted(glob.glob(f"{WORK}/e0d/*.json")):
        j = json.load(open(f)); ds, model = j["cell"].split("_")
        ident.append(dict(dataset=ds, model=model, identity_max_abs_diff=j["identity_max_abs_diff"]))
        for r in j["rows"]:
            rows.append(dict(dataset=ds, model=model, estimator=r["est"], claim=r["claim"], budget=r["budget"], grid_mean=r["grid_mean"],
                             fresh_mean=r["fresh_mean"], diff=r["diff"], se=r["se"], z=r["z"]))
    df = pd.DataFrame(rows).merge(pd.DataFrame(ident), on=["dataset", "model"])
    df.to_csv(f"{OUT}/e0d.csv", index=False)
    tr = {os.path.basename(f)[len("validity_trees_"):-5]: json.load(open(f)) for f in sorted(glob.glob(f"{WORK}/validity_trees_*.json"))}
    json.dump(tr, open(f"{OUT}/validity_trees.json", "w"), indent=1)
    print(len(df), "e0d rows from", df[["dataset", "model"]].drop_duplicates().shape[0], "cells;", "tree validity for", list(tr))
    print("max |z|:", df.z.abs().max(), "identity max:", df.identity_max_abs_diff.max())


if __name__ == "__main__":
    main()
