"""Experiment grids. Usage: python grid.py EXP [--cpus N] [--out DIR] [--quick]

Each task = one world (graph+outcome seed) x design x estimators; results are appended to
results/EXP.jsonl, one JSON line per (task, estimator); finished tasks are skipped on re-run.
"""
import argparse, hashlib, json, os, sys, time

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")  # one thread per worker process
from multiprocessing import Pool

import numpy as np
import scipy.sparse as sp

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from nia import graphs as G, designs as D
from nia.sim import run_cell
from nia.theory import onehop_population
from nia.mechanisms import World, ONE_HOP

CACHE = os.path.join(G.DATA_DIR, "cache")
OLS = ["dm", "haj_q1", "haj_q75", "ols_rho", "ols_cnt", "ols_2hop", "ols_quad", "ols_rich"]
SYN = ["er", "sbm", "ba", "ws"]
REAL = ["egofb", "stanford3"]
RES = (1.0, 4.0, 16.0, 64.0)  # Louvain resolution grid for cluster randomization
MECHS = ["lim1", "count", "pow2", "pow05", "sigm", "synergy", "twohop", "equil"]


def gspec(kind, n=4000, deg=10, seed=0, **kw):
    return dict(kind=kind, n=n, deg=deg, seed=seed, kw=kw)


def get_graph(g):
    key = hashlib.md5(json.dumps(g, sort_keys=True).encode()).hexdigest()[:12]
    os.makedirs(CACHE, exist_ok=True)
    f = os.path.join(CACHE, f"g_{g['kind']}_{key}.npz")
    if os.path.exists(f):
        try:
            return sp.load_npz(f).tocsr()
        except Exception:  # file being written by another worker, or truncated: rebuild
            pass
    A = G.make_graph(g["kind"], n=g["n"], deg=g["deg"], seed=g["seed"], **g["kw"])
    tmp = f"{f}.{os.getpid()}.tmp.npz"
    sp.save_npz(tmp, A)
    os.replace(tmp, f)  # atomic: concurrent shards share the cache
    return A


def get_labels(g, A, res):
    key = hashlib.md5(json.dumps([g, res], sort_keys=True).encode()).hexdigest()[:12]
    f = os.path.join(CACHE, f"l_{g['kind']}_{key}.npy")
    if os.path.exists(f):
        try:
            return np.load(f)
        except Exception:
            pass
    lab = D.louvain_labels(A, res, seed=g["seed"])
    tmp = f"{f}.{os.getpid()}.tmp.npy"
    np.save(tmp, lab)
    os.replace(tmp, f)
    return lab


def task_id(t):
    return hashlib.md5(json.dumps(t, sort_keys=True).encode()).hexdigest()[:16]


def run_task(t):
    t0 = time.time()
    g = t["graph"]
    A = get_graph(g)
    labels = get_labels(g, A, t["res"]) if t["design"] == "cluster" else None
    cr_labels = labels
    if labels is None and t.get("cr_res"):
        cr_labels = get_labels(g, A, t["cr_res"])
    gn = None
    if t.get("noisy_graph"):
        ng = t["noisy_graph"]
        gn = lambda A_: G.perturb_edges(A_, ng.get("drop", 0), ng.get("add", 0), seed=t["seed"])
    wkw = dict(t.get("world_kw", {}))
    rows, info = run_cell(A, t["mech"], t["design"], t["p"], t["R"], tuple(t["est"]), seed=t["seed"], world_kw=wkw,
                          labels=labels, cr_labels=cr_labels, graph_noise=gn)
    gs = G.graph_stats(A)
    extra = {}
    if t["design"] == "bernoulli" and t["mech"] in ONE_HOP and not t.get("noisy_graph"):
        w = World(A, t["mech"], seed=t["seed"], **wkw)
        for name in ("ols_rho", "ols_cnt", "ols_quad"):
            if name in t["est"]:
                from nia.estimators import LINEAR_SETS
                th = onehop_population(w, t["p"], LINEAR_SETS[name])
                extra[name] = th
    if labels is not None:
        extra["cluster"] = D.cluster_stats(A, labels)
    out = []
    for r in rows:
        r = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in r.items()}
        r.update(task=task_id(t), exp=t["exp"], graph=g["kind"], n=gs["n"], mean_deg=gs["mean_deg"], harm_deg=gs["harm_deg"],
                 mech=t["mech"], design=t["design"], p=t["p"], spec_n=g["n"], spec_deg=g["deg"], gseed=g["seed"], res=t.get("res"), seed=t["seed"],
                 world_kw=wkw, noisy_graph=t.get("noisy_graph"), cr_res=t.get("cr_res"),
                 theory=extra.get(r["estimator"]), cluster=extra.get("cluster"), secs=time.time() - t0)
        out.append(r)
    return out


# ----------------------------------------------------------------------------------------------
def base(exp, graph, mech, design="bernoulli", p=0.5, R=300, est=OLS, seed=0, **kw):
    t = dict(exp=exp, graph=graph, mech=mech, design=design, p=p, R=R, est=list(est), seed=seed)
    t.update(kw)
    return t


def exp_e1(W=8):
    """Well-specified linear interference: scaling with n and degree."""
    T = []
    for s in range(W):
        for n in (500, 1000, 2000, 4000, 8000, 16000):
            T.append(base("e1", gspec("er", n, 10, 100 + s), "lim1", seed=s, est=OLS))
        for d in (3, 5, 10, 20, 40, 80):
            T.append(base("e1", gspec("er", 4000, d, 200 + s), "lim1", seed=s, est=OLS))
    return T


def exp_e2(W=8):
    """Map: mechanisms x graphs x p (Bernoulli)."""
    T = []
    for s in range(W):
        for gk in SYN + REAL:
            if gk == "stanford3" and s >= 4:  # large graph: 4 worlds
                continue
            for mech in MECHS:
                for p in (0.5, 0.2):
                    g = gspec(gk, 4000, 10, 300 + s) if gk in SYN else gspec(gk)
                    T.append(base("e2", g, mech, p=p, seed=s, est=OLS))
    return T


def exp_e3(W=8):
    """Floor vs n at p=0.2."""
    T = []
    for s in range(W):
        for n in (1000, 2000, 4000, 8000, 16000, 32000):
            for mech in ("pow2", "sigm", "synergy", "equil", "twohop", "pow05", "count"):
                T.append(base("e3", gspec("er", n, 10, 400 + s), mech, p=0.2, seed=s,
                              R=300 if n <= 16000 else 150,
                              est=["dm", "haj_q75", "ols_rho", "ols_cnt", "ols_2hop", "ols_quad", "ols_rich"]))
    return T


def exp_e4(W=6):
    """Design: Bernoulli p-sweep; Louvain cluster resolution sweep."""
    T = []
    est = ["dm", "haj_q1", "haj_q75", "ols_rho", "ols_2hop", "ols_quad", "ols_rich"]
    nw = dict(sbm=W, er=4, egofb=3, stanford3=2)
    for s in range(W):
        for gk, g in (("sbm", gspec("sbm", 4000, 10, 500 + s, blocks=40, frac_in=0.8)),
                      ("er", gspec("er", 4000, 10, 500 + s)),
                      ("egofb", gspec("egofb")),
                      ("stanford3", gspec("stanford3"))):
            if s >= nw[gk]:
                continue
            for mech in ("pow2", "sigm", "synergy", "equil", "twohop"):
                for p in (0.05, 0.1, 0.2, 0.35, 0.5, 0.65, 0.8, 0.9):
                    T.append(base("e4", g, mech, p=p, seed=s, est=est, R=200))
                for res in RES:
                    for p in (0.2, 0.5):
                        T.append(base("e4", g, mech, "cluster", p=p, res=res, seed=s, est=est, R=200))
    return T


def exp_e5(W=3):
    """Flexible learners."""
    T = []
    est = ["dm", "ols_rho", "ols_quad", "ols_rich", "lasso", "gbm"]
    for s in range(W):
        for gk, g in (("er", gspec("er", 4000, 10, 600 + s)), ("sbm", gspec("sbm", 4000, 10, 600 + s, blocks=40, frac_in=0.8)),
                      ("egofb", gspec("egofb"))):
            for mech in ("lim1", "pow2", "sigm", "synergy", "equil", "twohop"):
                for p in (0.2, 0.5):
                    T.append(base("e5", g, mech, p=p, seed=s, est=est, R=60))
                if gk == "sbm":
                    for p in (0.2, 0.5):
                        T.append(base("e5", g, mech, "cluster", p=p, res=16.0, seed=s, est=est, R=60))
        for n in (2000, 8000, 32000):
            for mech in ("sigm", "pow2"):
                T.append(base("e5n", gspec("er", n, 10, 700 + s), mech, p=0.2, seed=s, est=est, R=60))
    return T


def exp_e6(W=6):
    """Observed graph misspecification: dropped and spurious edges."""
    T = []
    est = ["dm", "haj_q75", "ols_rho", "ols_cnt", "ols_quad"]
    for s in range(W):
        for gk, g in (("er", gspec("er", 4000, 10, 800 + s)), ("sbm", gspec("sbm", 4000, 10, 800 + s, blocks=40, frac_in=0.8)),
                      ("egofb", gspec("egofb"))):
            for mech in ("lim1", "sigm", "equil"):
                for drop in (0.0, 0.1, 0.2, 0.3, 0.5):
                    T.append(base("e6", g, mech, p=0.5, seed=s, est=est, R=200, noisy_graph=dict(drop=drop, add=0.0)))
                for add in (0.1, 0.25, 0.5, 1.0):
                    T.append(base("e6", g, mech, p=0.5, seed=s, est=est, R=200, noisy_graph=dict(drop=0.0, add=add)))
    return T


def exp_e7(W=6):
    """Inference: coverage of sandwich / cluster-robust intervals; noise correlated on the graph."""
    T = []
    est = ["ols_rho", "ols_quad", "ols_rich"]
    for s in range(W):
        for gk, g in (("er", gspec("er", 4000, 10, 900 + s)), ("sbm", gspec("sbm", 4000, 10, 900 + s, blocks=40, frac_in=0.8)),
                      ("egofb", gspec("egofb"))):
            for mech in ("lim1", "pow2", "sigm"):
                for nr in (0.0, 0.5, 0.8, 0.95):
                    for p in (0.2, 0.5):
                        T.append(base("e7", g, mech, p=p, seed=s, est=est, R=400, cr_res=4.0,
                                      world_kw=dict(noise_rho=nr)))
    return T


def exp_e8(W=8):
    """Interference strength."""
    T = []
    est = ["dm", "haj_q75", "ols_rho", "ols_quad", "ols_rich"]
    for s in range(W):
        g = gspec("er", 4000, 10, 1000 + s)
        for mech in ("lim1", "sigm", "pow2"):
            for gam in (0.0, 0.25, 0.5, 1.0, 2.0, 4.0):
                T.append(base("e8", g, mech, p=0.2, seed=s, est=est, R=300, world_kw=dict(gamma=gam)))
        for eq in (0.1, 0.3, 0.5, 0.7, 0.85):
            T.append(base("e8", g, "equil", p=0.2, seed=s, est=est, R=300, world_kw=dict(equil=eq)))
    return T


def exp_e9(W=8):
    """Post-hoc ablation (added after e3 showed a large ols_quad floor at p=0.2): baseline-outcome
    dependence on degree. base_deg = loading of the standardised log-degree in the baseline a_i."""
    T = []
    est = ["dm", "ols_rho", "ols_quad", "ols_rich"]
    for s in range(W):
        g = gspec("er", 4000, 10, 1100 + s)
        for mech in ("lim1", "pow2", "sigm", "synergy"):
            for bd in (0.0, 0.25, 0.5, 1.0):
                for p in (0.2, 0.5):
                    T.append(base("e9", g, mech, p=p, seed=s, est=est, R=300, world_kw=dict(base_deg=bd)))
    return T


def exp_e10(W=6):
    """Floor vs mean degree (H3): ER graphs, n = 4000, one-hop mechanisms, two treated fractions."""
    T = []
    est = ["dm", "ols_rho", "ols_cnt", "ols_quad"]
    for s in range(W):
        for d in (3, 5, 10, 20, 40, 80):
            g = gspec("er", 4000, d, 1200 + s)
            for mech in ("pow2", "sigm", "pow05", "synergy"):
                for p in (0.2, 0.35):
                    T.append(base("e10", g, mech, p=p, seed=s, est=est, R=200))
    return T


def exp_e11(W=6):
    """Post-hoc check of the explanation for under-coverage on hub-dominated graphs (ego-Facebook, Stanford3):
    does the degree loading of the baseline drive sd/SE of OLS-rho under a well-specified linear response?"""
    T = []
    est = ["ols_rho", "ols_quad", "ols_rich"]
    for s in range(W):
        for gk, g in (("egofb", gspec("egofb")), ("stanford3", gspec("stanford3"))):
            if gk == "stanford3" and s >= 3:
                continue
            for bd in (0.0, 0.25, 0.5, 1.0):
                for p in (0.2, 0.5):
                    T.append(base("e11", g, "lim1", p=p, seed=s, est=est, R=400, world_kw=dict(base_deg=bd)))
    return T


EXPS = {k[4:]: v for k, v in globals().items() if k.startswith("exp_e")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("exp")
    ap.add_argument("--cpus", type=int, default=4)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "..", "results"))
    ap.add_argument("--worlds", type=int, default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--shard", default="0/1", help="i/k: run every k-th task starting at i")
    a = ap.parse_args()
    T = EXPS[a.exp](a.worlds) if a.worlds else EXPS[a.exp]()
    if a.limit:
        T = T[:a.limit]
    si, sk = map(int, a.shard.split("/"))
    T = T[si::sk]
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"{a.exp}_s{si}of{sk}.jsonl")
    done = set()
    if os.path.exists(path):
        for l in open(path):
            done.add(json.loads(l)["task"])
    todo = [t for t in T if task_id(t) not in done]
    print(f"{a.exp}: {len(T)} tasks, {len(todo)} to run", flush=True)
    t0 = time.time()
    with Pool(a.cpus) as pool, open(path, "a") as f:
        for i, rows in enumerate(pool.imap_unordered(run_task, todo), 1):
            for r in rows:
                f.write(json.dumps(r) + "\n")
            f.flush()
            if i % 20 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)} done, {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
