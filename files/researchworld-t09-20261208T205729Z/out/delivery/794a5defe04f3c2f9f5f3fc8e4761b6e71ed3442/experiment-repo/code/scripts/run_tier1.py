"""Tier-1 experiments (H1, H2, H3, H4, H6, real graphs). Usage: python3 scripts/run_tier1.py EXP [NPROC]
EXP in h1 h1het h3 h3n h4 h2 h2r h6 real. One gz-CSV of per-replication rows per cell in results/raw/EXP/."""
import sys, os, itertools, time, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "code")
from netgate.sim import *

MODEL = dict(sigma=1.0)                       # model-based regime: eps iid N(0,1) redrawn each replication
DESIGN_BASED = dict(sigma=0.0, a_iid=1.0)     # design-based regime: a_i fixed N(0,1) per graph draw, no noise
CLU = dict(fam="dcsbm", n=4000, d=20, K=50, mix=0.1, sigma_w=0.5)   # moderately clusterable, degree-heterogeneous
MECH = {"concave": ("exp", -4.0), "mild_concave": ("exp", -2.0), "linear": ("exp", 0.0), "mild_convex": ("exp", 2.0),
        "convex": ("exp", 4.0), "thr": ("thr", 0.5), "quad": ("pow", 2.0)}

def cells(exp):
    C = []
    def add(name, graph, design, mech, noise, ests, G, R, gamma=1.0, **kw):
        C.append(dict(name=name, spec=dict(graph=graph, design=design, mech=MECH[mech], gamma=gamma, noise=noise,
                      meta=dict(exp=exp, mech=mech, regime="model" if noise.get("sigma") else "design", **{k: v for k, v in graph.items()}, **design)), ests=ests, G=G, R=R, **kw))
    if exp == "h1":
        for n, d, p in itertools.product([1000, 2000, 4000, 10000], [5, 10, 20, 50, 100], [.1, .3, .5, .7, .9]):
            add(f"h1_n{n}_d{d}_p{p}", dict(fam="reg", n=n, d=d), dict(kind="bern", p=p), "linear", MODEL, ["ols_frac"], 4, 100, diag=True, intervals=False, proj=False)
    if exp == "h1het":   # departures from the closed form: degree heterogeneity, community baseline effects, clustered graph
        for d, sw, ac in itertools.product([10, 20, 50], [0.0, 0.5, 1.0], [0.0, 1.0]):
            add(f"h1het_d{d}_sw{sw}_ac{ac}", dict(fam="dcsbm", n=4000, d=d, K=50, mix=0.2, sigma_w=sw), dict(kind="bern", p=.5), "linear",
                dict(sigma=1.0, a_comm=ac), ["ols_frac", "ols_deg"], 8, 50, diag=True, intervals=False, proj=False)
    if exp == "h3":
        for mech, p, kind, reg in itertools.product(["concave", "mild_concave", "linear", "mild_convex", "convex", "thr", "quad"], [.1, .2, .3, .5, .7, .8, .9], ["bern", "gcr", "complete"], ["model", "design"]):
            add(f"h3_{mech}_p{p}_{kind}_{reg}", CLU, dict(kind=kind, p=p), mech, MODEL if reg == "model" else DESIGN_BASED,
                ["ols_frac", "ols_cnt", "ols_deg", "ols_quad", "oracle", "dim"], 6, 50)
    if exp == "h3n":
        for n, mech, p in itertools.product([500, 1000, 2000, 4000, 8000, 16000], ["convex", "linear"], [.2, .5]):
            add(f"h3n_n{n}_{mech}_p{p}", dict(CLU, n=n), dict(kind="bern", p=p), mech, MODEL, ["ols_frac", "oracle"], 4, 50, intervals=False)
    if exp == "h4":
        for mech, p, kind in itertools.product(["concave", "linear", "convex", "thr"], [.2, .5, .8], ["bern", "gcr", "gcr_div"]):
            add(f"h4_{mech}_p{p}_{kind}", CLU, dict(kind=kind, p=p), mech, MODEL, ["ols_frac", "ols_quad", "oracle", "lasso", "gbm"], 4, 25, intervals=False)
    if exp == "h2":
        for mix, mech in itertools.product([0.0, 0.05, 0.1, 0.2, 0.4, 0.7, 1.0], ["linear", "mild_convex"]):
            gr = dict(fam="dcsbm", n=4000, d=20, K=50, mix=mix, sigma_w=0.5)
            for kind, kc in [("bern", None), ("complete", None), ("gcr", 5), ("gcr", 10), ("gcr", 25), ("gcr", 50)]:
                add(f"h2_mix{mix}_{mech}_{kind}{kc or ''}", dict(gr, kc=kc), dict(kind=kind, p=.5), mech, MODEL,
                    ["ols_frac", "ols_deg", "oracle", "hajek_full", "dim"], 8, 50)
    if exp == "h2r":   # H2 with Louvain-recovered instead of planted design clusters
        for mix, mech in itertools.product([0.0, 0.05, 0.1, 0.2, 0.4, 0.7, 1.0], ["linear", "mild_convex"]):
            gr = dict(fam="dcsbm", n=4000, d=20, K=50, mix=mix, sigma_w=0.5, recovered=True)
            for kind in ("gcr", "gcr_div"):
                add(f"h2r_mix{mix}_{mech}_{kind}", gr, dict(kind=kind, p=.5), mech, MODEL, ["ols_frac", "oracle"], 8, 50)
    if exp == "h6":
        for mech, p, kind, kc in itertools.product(["concave", "mild_convex", "convex", "thr"], [.2, .5, .8], ["bern", "gcr", "gcr_div"], [25, 50]):
            if kind == "bern" and kc == 25: continue
            add(f"h6_{mech}_p{p}_{kind}{kc if kind != 'bern' else ''}", dict(CLU, kc=kc), dict(kind=kind, p=p), mech, MODEL,
                ["ols_frac", "ols_quad", "oracle", "lasso", "hajek_full"], 8, 25)
    if exp == "real":
        for gname, mech, p, kind in itertools.product(["stanford3", "ego"], ["concave", "linear", "convex"], [.2, .5, .8], ["bern", "complete", "gcr", "gcr_div"]):
            add(f"real_{gname}_{mech}_p{p}_{kind}", dict(fam=gname), dict(kind=kind, p=p), mech, MODEL,
                ["ols_frac", "ols_deg", "ols_quad", "oracle", "dim", "hajek_full", "hajek_thr", "lasso", "gbm"], 1, 100)
    return C

def work(c):
    out = f"results/raw/{c['exp']}/{c['name']}.csv.gz"
    if os.path.exists(out): return c["name"], 0.0
    t = time.time()
    rows = run_cell(c["spec"], c["ests"], c["G"], c["R"], cell_seed(c["name"]), diag=c.get("diag", True),
                    intervals=c.get("intervals", True), proj=c.get("proj", True))
    df = pd.DataFrame(rows)
    for k, v in c["spec"]["meta"].items(): df[k] = str(v)
    df["mech_k"] = c["spec"]["mech"][1]; df["gamma"] = c["spec"]["gamma"]; df["cell"] = c["name"]
    df["G"] = c["G"]; df["R"] = c["R"]
    df.to_csv(out + ".tmp", index=False, compression="gzip"); os.replace(out + ".tmp", out)
    return c["name"], time.time() - t

if __name__ == "__main__":
    exp = sys.argv[1]; nproc = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    C = cells(exp)
    for c in C: c["exp"] = exp
    os.makedirs(f"results/raw/{exp}", exist_ok=True)
    if exp == "real":
        for gname in ("stanford3", "ego"): real_graph(gname)   # builds the Louvain cache once before forking
    t0 = time.time(); print(f"{exp}: {len(C)} cells", flush=True)
    with Pool(nproc) as pool:
        for i, (name, dt) in enumerate(pool.imap_unordered(work, C)):
            if i % 20 == 0: print(f"{i+1}/{len(C)} {name} {dt:.1f}s elapsed {time.time()-t0:.0f}s", flush=True)
    print(f"HUTIAN_WAKE: {exp} done in {time.time()-t0:.0f}s", flush=True)
