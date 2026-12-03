"""Fills @@key:arg:...@@ placeholders in paper/main.tex.in from results tables -> paper/main.tex. Fails loudly on any missing value.
usage: python build_paper.py IN.tex OUT.tex"""
import sys, re, json, numpy as np, pandas as pd
T = "/work/results/tables"
g = pd.read_csv(f"{T}/gap.csv"); m = pd.read_csv(f"{T}/methods.csv"); c = pd.read_csv(f"{T}/claims.csv"); cp = pd.read_csv(f"{T}/compare.csv")
pr = pd.read_csv(f"{T}/gauss_pred.csv"); ws = pd.read_csv(f"{T}/world_stats.csv").set_index("world"); H = json.load(open(f"{T}/hypotheses.json"))
import os
syn = pd.read_csv(f"{T}/synth_summary.csv") if os.path.exists(f"{T}/synth_summary.csv") else None
def F(x, fmt): return format(x, fmt)
def one(df, **kw):
    for k, v in kw.items(): df = df[df[k] == v]
    assert len(df) == 1, (kw, len(df)); return df.iloc[0]
def f_gap(w, p, n, mm, fmt=".1f"): return F(one(g, world=w, proc=p, n=int(n), m=int(mm)).gap, fmt)
def f_gapci(w, p, n, mm, fmt=".1f"): return F(1.96 * one(g, world=w, proc=p, n=int(n), m=int(mm)).gap_se, fmt)
def f_pred(w, n, mm, fmt=".1f"): return F(one(pr, world=w, n=int(n), m=int(mm)).pred, fmt)
def f_naive(w, p, n, mm, fmt=".1f"): return F(one(g, world=w, proc=p, n=int(n), m=int(mm)).naive, fmt)
def f_sel(w, p, n, mm, fmt=".1f"): return F(one(g, world=w, proc=p, n=int(n), m=int(mm)).true_sel, fmt)
def f_ws(w, col, fmt=".1f"): return F(ws.loc[w, col], fmt)
def f_met(w, p, n, mm, meth, col, fmt=".2f"):
    return F(one(m, world=w, proc=p, n=int(n), m=int(mm), method=meth)[col], fmt)
def f_cov(w, p, n, mm, meth, fmt=".0f"): return F(100 * one(m, world=w, proc=p, n=int(n), m=int(mm), method=meth).cover, fmt)
def f_claim(w, b, n, mm, meth, col, fmt=".1f"): return F(100 * one(c, world=w, baseline=b, n=int(n), m=int(mm), method=meth)[col], fmt)
def f_claimpp(w, b, n, mm, meth, col, fmt=".1f"): return F(one(c, world=w, baseline=b, n=int(n), m=int(mm), method=meth)[col], fmt)
def f_cmp(w, dsg, rep, n, col, fmt=".1f"):
    r = one(cp, world=w, design=dsg, report=rep, n=int(n))
    if col == "overstatement_ci": return F(1.96 * r.overstatement_se, fmt)
    return F(r[col] * (100 if col.startswith("p_") else 1), fmt)
def f_hyp(path, fmt=".2f"):
    x = H
    for k in (path.split("/") if "/" in path else path.split(".")): x = x[int(k)] if isinstance(x, list) else x[k]
    return F(x, fmt) if not isinstance(x, (bool, str)) else str(x)
CONSTS = json.load(open(f"{T}/consts.json"))
def f_const(name, fmt=None):
    d = {"N": "2000", "fresh_frac": "$0.5n$"}
    if name in d: return d[name]
    return F(CONSTS[name], fmt or ".1f")
def f_synth(world, n, mm, meth, col, fmt=".2f"): return F(one(syn, world=world, n=int(n), m=int(mm), method=meth)[col], fmt)
sp = pd.read_csv(f"{T}/split_pool.csv")
def f_split(half, mm, meth, col, fmt=".1f"): return F(one(sp, half=half, m=int(mm), method=meth)[col], fmt)
R = {"split": f_split, "gap": f_gap, "gapci": f_gapci, "pred": f_pred, "naive": f_naive, "sel": f_sel, "ws": f_ws, "met": f_met, "cov": f_cov, "claim": f_claim, "claimpp": f_claimpp, "cmp": f_cmp, "hyp": f_hyp, "const": f_const, "synth": f_synth}
def sub(mo):
    parts = mo.group(1).split(":"); return R[parts[0]](*parts[1:])
def fill_special(t):
    for k, fn, dflt in [("@@REPLICATION@@", "repl_text.tex", "The replication on Qwen2.5-0.5B-Instruct was not completed within the compute budget; no results are claimed for it."),
                        ("@@REPLNOTE@@", "repl_note.txt", "not completed"), ("@@REPLCOMPUTE@@", "repl_compute.txt", "not completed")]:
        p = "/work/paper/" + fn; t = t.replace(k, open(p).read().strip() if os.path.exists(p) else dflt)
    return t
txt = fill_special(open(sys.argv[1]).read()); out = re.sub(r"@@(.+?)@@", sub, txt); open(sys.argv[2], "w").write(out); print("placeholders filled:", len(re.findall(r"@@(.+?)@@", txt)))
