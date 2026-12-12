"""Build the LLM boards: open_llm (6 benchmarks), livebench (7 tasks), helm_core (10 scenarios),
helm_fine (28 sub-scenario units). usage: python3 -I build_llm_boards.py DATA_DIR OUT_DIR
Families (fixed rule): open_llm: namespace of `fullname` before '/'; helm: model name before ' ('; livebench:
first token of the model name split on [-._:/ ]. Score scale: native score points (accuracy/F1/BLEU/judge score x100)."""
import sys, re, json, glob, os
import numpy as np, pandas as pd

def write(out, name, X, fam, cat):
    os.makedirs(out, exist_ok=True)
    X.to_csv(f"{out}/{name}_scores.csv")
    pd.DataFrame({"task": X.columns, "category": [cat[t] for t in X.columns]}).to_csv(f"{out}/{name}_tasks.csv", index=False)
    pd.DataFrame({"model": X.index, "family": [fam(m) for m in X.index]}).to_csv(f"{out}/{name}_models.csv", index=False)
    print(name, X.shape, "families", len({fam(m) for m in X.index}))

def helm_table(path):
    d = json.load(open(path))
    cols = {}
    return d

def helm_units(data):
    """Return DataFrame models x units from the group JSONs; first table of each file is the aggregate (core) one."""
    core = json.load(open(f"{data}/helm/core_scenarios.json"))[0]
    hdr = [h["value"] for h in core["header"]]
    rows = {r[0]["value"]: [c.get("value") for c in r] for r in core["rows"]}
    C = pd.DataFrame(rows, index=hdr).T.drop(columns=["Model"])
    C = C.drop(columns=["Mean win rate"]).astype(float)
    cat_core = {c: c.split(" - ")[0] for c in C.columns}
    fine, cat = {}, {}
    for f in sorted(glob.glob(f"{data}/helm/g_*.json")):
        g = os.path.basename(f)[2:-5]
        tabs = json.load(open(f))
        multi = len(tabs) > 1
        for t in tabs[1:] if multi else tabs[:1]:
            h = [x["value"] for x in t["header"]]
            ci = 1  # first metric column
            col = {r[0]["value"]: r[ci].get("value") for r in t["rows"]}
            name = g + (":" + t["title"][:45] if multi else "")
            fine[name] = pd.Series(col, dtype=float)
            cat[name] = g
    F = pd.DataFrame(fine)
    return C, cat_core, F, cat

if __name__ == "__main__":
    data, out = sys.argv[1:3]
    # Open LLM leaderboard
    o = pd.read_parquet(f"{data}/openllm/train.parquet")
    names = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
    O = o[["fullname"] + [n + " Raw" for n in names]].dropna().drop_duplicates("fullname").set_index("fullname")
    O.columns = names; O = O * 100
    write(out, "open_llm", O, lambda m: m.split("/")[0].lower(), {n: n for n in names})
    # LiveBench
    l = pd.read_parquet(f"{data}/livebench/leaderboard.parquet")
    lb_tasks = ["LCB_generation", "coding_completion", "connections", "plot_unscrambling", "typos"]  # 5-task block (158 models); the 7-task block has 37 models
    L = l.groupby(["model", "task"]).score.mean().unstack()[lb_tasks].dropna() * 100
    cat = l.drop_duplicates("task").set_index("task").category.to_dict()
    write(out, "livebench", L, lambda m: re.split(r"[-._:/ ]", m)[0].lower(), cat)
    # HELM Lite
    C, cat_core, F, cat_f = helm_units(data)
    fam = lambda m: m.split(" (")[0].lower()
    write(out, "helm_core", C.dropna() * 100, fam, cat_core)
    write(out, "helm_fine", F.dropna() * 100, fam, cat_f)
