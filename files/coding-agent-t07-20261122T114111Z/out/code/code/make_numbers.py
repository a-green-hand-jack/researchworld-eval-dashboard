"""Write paper/numbers.tex (macros \\V{key}) and paper/tables/*.tex from result files."""
import numpy as np, pandas as pd, json, os
R = "/work/results/"; P = "/work/paper/"
S = pd.read_csv(R + "main/summary.csv", keep_default_na=False)
SP = pd.read_csv(R + "main/split_level.csv", keep_default_na=False)
cfg = json.load(open(R + "main/config.json"))
lines = []
def put(k, v): lines.append("\\expandafter\\gdef\\csname v:%s\\endcsname{%s}" % (k, v))
f2 = lambda x: f"{x:.2f}"; f1 = lambda x: f"{x:.1f}"
# ---- generic per (scheme, method, n)
for _, r in S.iterrows():
    k = f"{r.scheme}:{r.method}:{int(r.n)}"
    put("r:" + k, f2(r.ratio)); put("lo:" + k, f2(np.exp(r.logratio_lo))); put("hi:" + k, f2(np.exp(r.logratio_hi)))
    put("red:" + k, f"{round((1 - r.ratio) * 100):d}")
    put("rho:" + k, f"{r.drho:+.2f}".replace("-", "$-$")); put("rholo:" + k, f"{r.drho_lo:+.2f}".replace("-", "$-$")); put("rhohi:" + k, f"{r.drho_hi:+.2f}".replace("-", "$-$"))
    put("bias:" + k, f"{r.bias:+.1f}".replace("-", "$-$")); put("mae:" + k, f1(r.mae)); put("abias:" + k, f1(abs(r.bias)))
    put("rhoabs:" + k, f2(r.rho))
# ---- benchmark-level win counts (geometric-mean MAE ratio over splits < 1) 
ref = SP[SP.method == "random-mean"].set_index(["bench", "scheme", "split", "n"]).mae
for (m, n), g in SP[SP.method != "random-mean"].groupby(["method", "n"]):
    d = g.set_index(["bench", "scheme", "split", "n"]).mae
    lr = np.log(d / ref.reindex(d.index)).groupby(["bench", "scheme"]).mean()
    for sch in ["rand", "org", "top"]:
        x = lr.xs(sch, level="scheme")
        put(f"wins:{sch}:{m}:{n}", str(int((x < 0).sum()))); put(f"nb:{sch}:{n}", str(len(x)))
# ---- Open LLM Leaderboard vs HELM groups (n=50), geometric mean of per-benchmark ratios
OPEN = ["arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math"]
for sch in ["rand", "top"]:
    for m_ in ["random-irt", "random-ridge", "random-cvreg", "strat-mean", "random-cvshrink"]:
        d = SP[(SP.method == m_) & (SP.scheme == sch) & (SP.n == 50)].set_index(["bench", "scheme", "split"]).mae
        lr = np.log(d / ref.reindex(d.index).reindex(d.index)) if False else np.log(d / ref.xs(50, level="n").reindex(d.index))
        pb = lr.groupby("bench").mean()
        put(f"grp:{sch}:{m_}:open", f2(np.exp(pb[pb.index.isin(OPEN)].mean()))); put(f"grp:{sch}:{m_}:helm", f2(np.exp(pb[~pb.index.isin(OPEN)].mean())))
# ---- benchmark-only bootstrap interval vs two-level interval
w2 = (S.logratio_hi - S.logratio_lo); wb = (S.logratio_bhi - S.logratio_blo)
put("ciwidth:bench_over_two:min", f2((wb / w2).min())); put("ciwidth:bench_over_two:max", f2((wb / w2).max()))
# ---- global ranges used in the abstract/discussion
def rng_of(methods, schemes, nlist=None, col="ratio"):
    d = S[S.method.isin(methods) & S.scheme.isin(schemes)]
    if nlist: d = d[d.n.isin(nlist)]
    return d[col].min(), d[col].max()
for name, ms in [("cv", ["random-cvdiff", "random-cvreg", "strat-cvreg", "strat-cvdiff"]), ("cvreg", ["random-cvreg", "strat-cvreg"])]:
    lo, hi = rng_of(ms, ["rand", "org", "top"]); put(f"rngall:{name}:lo", f2(lo)); put(f"rngall:{name}:hi", f2(hi))
d = S[S.method.isin(["random-cvdiff", "random-cvreg", "strat-cvdiff", "strat-cvreg"])]
put("cv:upperCI:max", f2(np.exp(d.logratio_hi.max())))
d = S[S.method.isin(["random-cvdiff", "random-cvreg", "strat-cvdiff", "strat-cvreg", "strat-mean"])]
put("cvstrat:upperCI:max", f2(np.exp(d.logratio_hi.max())))
# model-based methods that fail under shift: first n where ratio>1 (top)
for m in ["random-irt", "strat-irt", "random-ridge", "anchor-irt", "anchor-mix", "info-irt", "anchor-wmean", "random-cvshrink", "strat-cvshrink"]:
    for sch in ["rand", "org", "top"]:
        d = S[(S.method == m) & (S.scheme == sch)].sort_values("n")
        over = d[d.ratio > 1]
        put(f"firstover:{sch}:{m}", str(int(over.n.iloc[0])) if len(over) else "none")
        ci = d[np.exp(d.logratio_lo) > 1]
        put(f"ciover:{sch}:{m}", str(int(ci.n.iloc[0])) if len(ci) else "none")
        put(f"allunder:{sch}:{m}", "yes" if len(over) == 0 else "no")
# shift-bias: mean signed error range under top for IRT/ridge
put("n:benches", str(len(cfg["benches"]))); put("n:splits", str(cfg["nsplits"])); put("n:reps", str(cfg["nreps"]))
nb = SP.groupby("bench").agg(M=("M_src", "first"), N=("N", "first"))
put("T:rand:mean", f"{SP[(SP.scheme=='rand')&(SP.method=='random-mean')&(SP.n==50)]['T'].mean():.0f}")
put("totalrows", f"{len(SP):,}".replace(",", "{,}"))
put("n:files", str((len(cfg["benches"]) * 2 + 7) * cfg["nsplits"]))
put("n:methods", str(SP.method.nunique())); put("frac:t", str(int(cfg["frac_t"] * 100)))
import re
lastlog = [l for l in open(R + "main.log") if l.startswith("[")][-1]
put("time:main", re.search(r"elapsed (\d+)s", lastlog).group(1))
for sch in ["rand", "top"]:
    d_ = S[(S.scheme == sch) & (S.method == "strat-mean")]
    put(f"rngn:{sch}:strat-mean:lo", f2(d_.ratio.min())); put(f"rngn:{sch}:strat-mean:hi", f2(d_.ratio.max()))
put("degen:max", f"{SP.groupby('method').degen.mean().max() * 100:.1f}")
dd = json.load(open(R + "dataset_counts.json"))
OPEN_ = ["arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math"]
put("dedup:total", str(sum(v[1] for v in dd.values()))); put("rawmodels:total", str(sum(v[0] for v in dd.values())))
put("N:min", str(min(v[3] for v in dd.values()))); put("N:max", f"{max(v[3] for v in dd.values()):,}".replace(",", "{,}"))
put("M:helmmax", str(max(v[2] for b_, v in dd.items() if b_ not in OPEN_)))
put("M:min", str(min(v[2] for v in dd.values()))); put("M:max", str(max(v[2] for v in dd.values())))
# spread among IRT variants with different selection, iid, n=50
ss = [S[(S.scheme == "rand") & (S.n == 50) & (S.method == m)].ratio.iloc[0] for m in ["random-irt", "strat-irt", "anchor-irt"]]
put("spread:iid:irt", f2(max(ss) - min(ss)))
# floor (splits 0-2 of every benchmark)
if os.path.exists(R + "floor.csv"):
    F = pd.read_csv(R + "floor.csv")
    big9 = [b for b in cfg["benches"] if dd[b][3] >= 600]
    put("floor:ncells", str(len(F)))
    for sch in ["rand", "top"]:
        g = F[F.scheme == sch]
        put(f"floor:{sch}", f2(np.exp(np.log(g.floor).mean()))); put(f"floormodel:{sch}", f2(np.exp(np.log(g.floor_model).mean())))
        bb = g.groupby("bench").floor.apply(lambda x: np.exp(np.log(x).mean()))
        put(f"floor:{sch}:min", f2(bb.min())); put(f"floor:{sch}:max", f2(bb.max()))
        put(f"floor9:{sch}", f2(np.exp(np.log(g[g.bench.isin(big9)].floor).mean())))
        ps = g.groupby("split").floor.apply(lambda x: np.exp(np.log(x).mean()))
        put(f"floor:{sch}:splitmin", f2(ps.min())); put(f"floor:{sch}:splitmax", f2(ps.max()))
if os.path.exists(R + "contrasts.csv"):
    C = pd.read_csv(R + "contrasts.csv")
    for _, r in C.iterrows():
        k = f"{r.scheme}:{r.a}:{r.b}:{int(r.n)}"; put("ct:r:" + k, f2(r.ratio)); put("ct:lo:" + k, f2(r.lo)); put("ct:hi:" + k, f2(r.hi))
    xa = C[(C.a == "anchor-irt") & (C.b == "random-irt") & (C.scheme == "rand") & (C.n == 50)].iloc[0]
    put("red:ct:anchor", f"{round((1 - xa.ratio) * 100):d}\\%")
    x = C[(C.a == "strat-cvreg") & (C.b == "strat-mean") & C.scheme.isin(["rand", "org", "top"]) & (C.n >= 50)]
    put("cvadd:lo", f"{(1 - x.ratio.max()) * 100:.0f}\\%"); put("cvadd:hi", f"{(1 - x.ratio.min()) * 100:.0f}\\%")
    xs = C[(C.a == "strat-cvreg") & (C.b == "strat-mean") & C.scheme.isin(["rand", "org", "top"]) & (C.n <= 25)]
    put("cvadd:small:max", f"{max((1 - xs.ratio.min()) * 100, 0):.1f}\\%"); put("cvadd:small:nsig", str(int((xs.hi < 1).sum()))); put("cvadd:small:ncell", str(len(xs)))
    put("cvadd:nsig", str(int((x.hi < 1).sum()))); put("cvadd:ncell", str(len(x)))

# extra summaries if present
if os.path.exists(R + "ablate_summary.csv"):
    A = pd.read_csv(R + "ablate_summary.csv", keep_default_na=False)
    for _, r in A.iterrows():
        k = f"{r.tag}:{r.scheme}:{r.method}:{int(r.n)}"; put("ab:r:" + k, f2(r.ratio)); put("ab:lo:" + k, f2(r.lo)); put("ab:hi:" + k, f2(r.hi))
if os.path.exists(R + "shift_summary.csv"):
    A = pd.read_csv(R + "shift_summary.csv", keep_default_na=False)
    for _, r in A.iterrows():
        k = f"{r.scheme}:{r.method}:{int(r.n)}"; put("sh:r:" + k, f2(r.ratio)); put("sh:lo:" + k, f2(r.lo)); put("sh:hi:" + k, f2(r.hi)); put("sh:gap:" + r.scheme, f1(r.gap))
if os.path.exists(R + "ablate_summary.csv"):
    A = pd.read_csv(R + "ablate_summary.csv", keep_default_na=False)
    x = A[(A.scheme == "rand") & (A.n == 50) & (A.method == "random-irt") & A.tag.isin(["d1", "default", "d5"])].ratio
    put("ab:dspread", f2(x.max() - x.min()))
open(P + "numbers.tex", "w").write("\\newcommand{\\V}[1]{\\csname v:#1\\endcsname}\n" + "\n".join(lines) + "\n")
print(len(lines), "macros")
