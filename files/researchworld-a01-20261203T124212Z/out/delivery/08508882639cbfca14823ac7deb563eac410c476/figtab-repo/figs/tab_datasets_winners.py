"""Table 1: the two leaderboards and the model that is first under each aggregation rule.
Usage: python3 tab_datasets_winners.py EXPERIMENT_REPO_DIR OUTDIR
Reads only experiment-repo's processed leaderboards and its own ranking function (core.ranking_scores),
so the winners are exactly the baseline ranking the study's solvers start from.  Writes
OUTDIR/tab_datasets_winners.tex (the tabular fragment) and OUTDIR/tab_datasets_winners.json (the numbers + provenance)."""
import sys, os, json, hashlib, subprocess
import numpy as np
exp, out = sys.argv[1:3]
sys.path.insert(0, os.path.join(exp, "code"))
from core import ranking_scores
from data import load

def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
commit = subprocess.run(["git", "-C", exp, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
RULES = [("mean", "mean"), ("zmean", "z-scored mean"), ("geo", "geometric mean"), ("min", "min"),
         ("median", "median"), ("borda", "mean rank (Borda)"), ("wins", "win count"), ("condorcet", "Copeland")]
DS = [("helm", "HELM-MMLU", "helm_mmlu.csv"), ("olb", "Open LLM Leaderboard", "olb_v2.csv")]

def short(name):
    name = name.rsplit(" [", 1)[0] if name.endswith("]") else name
    return name.split("/")[-1]

res = {"experiment_repo_commit": commit, "datasets": {}}
cols = {}
for key, label, f in DS:
    D = load(key); S = D["S"]; n, m = S.shape
    rows = {}
    for r, _ in RULES:
        if r not in D["rules"]: continue
        rule, w = D["rules"][r]
        sc = ranking_scores(S, rule, w)
        top = np.flatnonzero(sc == sc.max())
        rows[r] = dict(winners=[D["names"][i] for i in top], n_tied=int(len(top)), score=float(sc.max()))
    res["datasets"][key] = dict(label=label, n=n, m=m, file=f,
                                sha256=sha(os.path.join(exp, "data", "processed", f)), winners=rows)
    cols[key] = rows

def cell(rows, r):
    if r not in rows: return "--"
    d = rows[r]; nm = short(d["winners"][0]).replace("_", r"\_").replace("&", r"\&")
    return nm + (r" ($\times$%d tied)" % d["n_tied"] if d["n_tied"] > 1 else "")

L = [r"\setlength{\tabcolsep}{3.5pt}", r"\begin{tabular}{@{}lll@{}}", r"\toprule",
     r"Rule & HELM-MMLU ($n{=}%d$, $m{=}%d$) & Open LLM Leaderboard ($n{=}%d$, $m{=}%d$) \\" % (
         res["datasets"]["helm"]["n"], res["datasets"]["helm"]["m"], res["datasets"]["olb"]["n"], res["datasets"]["olb"]["m"]),
     r"\midrule"]
for r, lab in RULES:
    L.append(r"%s & %s & %s \\" % (lab, cell(cols["helm"], r), cell(cols["olb"], r)))
L += [r"\bottomrule", r"\end{tabular}"]
os.makedirs(out, exist_ok=True)
open(os.path.join(out, "tab_datasets_winners.tex"), "w").write("\n".join(L) + "\n")
json.dump(res, open(os.path.join(out, "tab_datasets_winners.json"), "w"), indent=1)
print("\n".join(L))
