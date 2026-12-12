"""Experiment grids and the job runner. Usage: python experiments.py <exp> [--workers N] [--R R] [--insts K] [--pilot]
Each job = (graph spec, instance, mechanism) and writes results/<exp>/<jobid>.parquet (skipped if present)."""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
import sys, time, json, hashlib, argparse, itertools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nets import make_graph, perturb, seed_for, ROOT
from sim import Pop, run_cell, run_levels, OLS_SETS, MECHS

HERE = os.path.dirname(os.path.abspath(__file__))
def code_rev():
    h = hashlib.sha256()
    for f in ("nets.py", "sim.py", "experiments.py"):
        h.update(open(os.path.join(HERE, f), "rb").read())
    return h.hexdigest()[:12]

REAL = [dict(kind="stanford3"), dict(kind="egofb")]
N4 = 4000
SYN4 = [dict(kind="er", n=N4, d=20), dict(kind="sbm", n=N4, d=20, K=20, mu=0.1),
        dict(kind="ba", n=N4, d=20), dict(kind="ws", n=N4, d=20, beta=0.1)]
BERN5 = ("bern", 0.5)

def gname(s):
    return "_".join(f"{k}{v}" for k, v in s.items())

# ------------------------------------------------------------------ grids (each returns list of jobs)
# a job: dict(gspec, mech, cells=[dict(gamma, design, sigma, sig_comm, perturb=(kind,q)|None, tag)], flags)
def cell(gamma=1.0, design=BERN5, sigma=1.0, sig_comm=0.5, perturb=None, tag="", sig_deg=0.3):
    return dict(gamma=gamma, design=design, sigma=sigma, sig_comm=sig_comm, perturb=perturb, tag=tag, sig_deg=sig_deg)

def grid_E1():
    jobs = []
    for n in (1000, 2000, 4000, 8000, 16000):
        for d in (5, 10, 20, 50, 100):
            for mech in ("linear", "count"):
                jobs.append(dict(gspec=dict(kind="er", n=n, d=d), mech=mech, cells=[cell()],
                                 ols=["linf", "linc", "quad", "rich", "truef", "truefd"], extra=("dm",), heavy=n * d))
    return jobs

def grid_E2():
    jobs = []
    for g in REAL + SYN4:
        for mech in MECHS:
            cs = [cell(gamma=gm) for gm in (0.0, 0.5, 1.0, 2.0)]
            jobs.append(dict(gspec=g, mech=mech, cells=cs, ols=OLS_SETS, extra=("dm", "hajek", "thr"), dep=100,
                             heavy=1e6 if g["kind"] == "stanford3" else 1e5))
            jobs.append(dict(gspec=g, mech=mech, cells=cs, ols=[], extra=(), gbm=True, Rscale=0.1, tagname="gbm",
                             heavy=1e6 if g["kind"] == "stanford3" else 1e5))
    return jobs

def grid_E3():
    gs = [dict(kind="sbm", n=N4, d=20, K=20, mu=0.1), dict(kind="ws", n=N4, d=20, beta=0.05),
          dict(kind="er", n=N4, d=20)] + REAL
    designs = [("bern", p) for p in (0.1, 0.25, 0.5, 0.75, 0.9)] + [("cluster", 0.5)] + \
              [("partial", 0.5, r) for r in (0.25, 0.5, 0.75, 0.9)] + [("graded",)]
    jobs = []
    for g in gs:
        for mech in ("linear", "convex", "saturating", "threshold"):
            jobs.append(dict(gspec=g, mech=mech, cells=[cell(design=d) for d in designs],
                             ols=["linf", "quad", "twohop", "rich", "truef", "truefd"], extra=("dm", "hajek", "thr"), dep=100,
                             heavy=1e6 if g["kind"] == "stanford3" else 1e5))
    return jobs

def grid_E4():
    jobs = []
    specs = []
    for d in (6, 12, 24, 48):
        specs += [dict(kind="er", n=N4, d=d), dict(kind="ba", n=N4, d=d), dict(kind="ws", n=N4, d=d, beta=0.1),
                  dict(kind="sbm", n=N4, d=d, K=20, mu=0.1), dict(kind="plc", n=N4, d=d, gam=2.5)]
    specs += [dict(kind="ws", n=N4, d=20, beta=b) for b in (0.01, 1.0)]
    specs += [dict(kind="sbm", n=N4, d=20, K=20, mu=m) for m in (0.02, 0.3, 0.5)]
    specs += [dict(kind="plc", n=N4, d=20, gam=g) for g in (2.1, 3.5)]
    for g in specs:
        for mech in ("linear", "count", "convex"):
            jobs.append(dict(gspec=g, mech=mech, cells=[cell()], ols=["linf", "linc", "quad", "rich", "truef", "truefd"],
                             extra=("dm",), dep=100, heavy=1e4))
    return jobs

def grid_E7():
    jobs = []
    pert = [None] + [(k, q) for k in ("missing", "spurious", "rewire") for q in (0.1, 0.25, 0.5)]
    for g in [dict(kind="er", n=N4, d=20), dict(kind="sbm", n=N4, d=20, K=20, mu=0.1), dict(kind="egofb")]:
        for mech in ("linear", "convex", "twohop"):
            jobs.append(dict(gspec=g, mech=mech, cells=[cell(perturb=p) for p in pert],
                             ols=["linf", "linc", "quad", "twohop", "rich"], extra=(), heavy=1e5))
    return jobs

def grid_E8():
    jobs = []
    for g in [dict(kind="sbm", n=N4, d=20, K=20, mu=0.1), dict(kind="ws", n=N4, d=20, beta=0.05), dict(kind="egofb")]:
        cs = [cell(sigma=s, tag="sigma") for s in (0.25, 0.5, 1.0, 2.0, 4.0)]
        cs += [cell(sig_comm=sc, design=d, tag="comm") for sc in (0.0, 0.5, 1.0, 2.0)
               for d in (BERN5, ("partial", 0.5, 0.5), ("cluster", 0.5))]
        jobs.append(dict(gspec=g, mech="linear", cells=cs, ols=["linf", "rich", "truef", "truefd"], extra=("dm", "hajek"), dep=100,
                         heavy=1e5))
    return jobs

def grid_E10():
    jobs = []
    for g in [dict(kind="er", n=N4, d=20), dict(kind="ba", n=N4, d=20), dict(kind="egofb"), dict(kind="stanford3")]:
        for mech in ("linear", "count", "convex"):
            jobs.append(dict(gspec=g, mech=mech, cells=[cell(sig_deg=s, tag="degconf") for s in (0.0, 0.15, 0.3, 0.6)],
                             ols=["linf", "linc", "quad", "rich", "truef", "truefd"], extra=("dm",),
                             heavy=1e6 if g["kind"] == "stanford3" else 1e5))
    return jobs

def grid_E9():
    designs = [("levels", (0.5,)), ("levels", (0.5,) * 5), ("levels", (0.5,) * 9), ("levels", (0.1, 0.3, 0.5, 0.7, 0.9)),
               ("levels", (0.3, 0.5, 0.7)), ("levels", (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9))]
    jobs = []
    for g in [dict(kind="er", n=N4, d=20), dict(kind="er", n=N4, d=100), dict(kind="ws", n=N4, d=20, beta=0.05),
              dict(kind="egofb"), dict(kind="stanford3")]:
        for mech in ("linear", "convex", "threshold", "count"):
            jobs.append(dict(gspec=g, mech=mech, cells=[cell(design=d) for d in designs],
                             ols=["linf", "linc", "quad", "rich", "truef", "truefd"], extra=(),
                             heavy=1e6 if g["kind"] == "stanford3" else 1e5))
    return jobs

GRIDS = dict(E10=grid_E10, E9=grid_E9, E1=grid_E1, E2=grid_E2, E3=grid_E3, E4=grid_E4, E7=grid_E7, E8=grid_E8)

# ------------------------------------------------------------------ runner
_gcache = {}
def get_net(gspec, inst):
    key = (gname(gspec), inst if gspec["kind"] not in ("stanford3", "egofb") else 0)
    if key not in _gcache:
        if len(_gcache) > 3: _gcache.clear()
        _gcache[key] = make_graph(gspec, key[1])
    return _gcache[key]

def run_job(args):
    exp, job, inst, R, outdir, rev = args
    gn = gname(job["gspec"])
    jid = f"{gn}__{job['mech']}__{job.get('tagname','main')}__i{inst}"
    path = os.path.join(outdir, jid + ".parquet")
    if os.path.exists(path):
        return jid, 0.0, "skip"
    t0, c0 = time.time(), time.process_time()
    net = get_net(job["gspec"], inst)
    Rj = max(int(R * job.get("Rscale", 1.0)), 10)
    frames = []
    for c in job["cells"]:
        pop = Pop(net, job["mech"], c["gamma"], inst, sigma=c["sigma"], sig_comm=c["sig_comm"], sig_deg=c["sig_deg"])
        en = None
        if c["perturb"] is not None:
            en = perturb(net, c["perturb"][0], c["perturb"][1], seed_for("perturb", gn, inst, c["perturb"]))
        rng = np.random.default_rng(seed_for(exp, gn, inst, job["mech"], c["gamma"], c["design"], c["sigma"],
                                             c["sig_comm"], c["sig_deg"], c["perturb"], c["tag"], "run"))
        if c["design"][0] == "levels":
            df = run_levels(pop, c["design"][1], Rj, rng, ols_sets=job["ols"])
        else:
            df = run_cell(pop, c["design"], Rj, rng, est_net=en, ols_sets=job["ols"], extra=job["extra"],
                          gbm=job.get("gbm", False), dep=job.get("dep", 0))
        for k, v in dict(gamma=c["gamma"], sigma=c["sigma"], sig_comm=c["sig_comm"], sig_deg=c["sig_deg"], tag=c["tag"],
                         perturb=("none" if c["perturb"] is None else c["perturb"][0]),
                         q=(0.0 if c["perturb"] is None else c["perturb"][1])).items():
            df[k] = v
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out["exp"], out["graph"], out["inst"], out["mech"], out["rev"], out["R"] = exp, gn, inst, job["mech"], rev, Rj
    out["n"] = net.n; out["dbar"] = net.dbar; out["n_nom"] = job["gspec"].get("n", net.n)
    tmp = path + f".{os.getpid()}.tmp"
    out.to_parquet(tmp); os.replace(tmp, path)
    return jid, time.time() - t0, f"cpu={time.process_time()-c0:.1f}s rows={len(out)}"

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("exp"); ap.add_argument("--workers", type=int, default=30)
    ap.add_argument("--R", type=int, default=400); ap.add_argument("--insts", type=int, default=5)
    ap.add_argument("--pilot", action="store_true", help="2 jobs-per-grid-extreme pilot, R=10, writes to results/pilot")
    a = ap.parse_args()
    jobs = GRIDS[a.exp]()
    outdir = os.path.join(ROOT, "results", "pilot_" + a.exp if a.pilot else a.exp)
    os.makedirs(outdir, exist_ok=True)
    rev = code_rev()
    work = [(a.exp, j, i, 10 if a.pilot else a.R, outdir, rev) for j in jobs for i in range(1 if a.pilot else a.insts)]
    work.sort(key=lambda w: -w[1].get("heavy", 0) * w[1].get("Rscale", 1) * len(w[1]["cells"]))
    if a.pilot:
        idx = sorted(set(np.linspace(0, len(work) - 1, 8).astype(int)))
        work = [work[i] for i in idx]
    print(f"{a.exp}: {len(work)} jobs, rev={rev}", flush=True)
    import multiprocessing as mp
    t0 = time.time()
    with mp.Pool(a.workers) as pool:
        for k, (jid, dt, msg) in enumerate(pool.imap_unordered(run_job, work), 1):
            print(f"[{k}/{len(work)}] {jid} {dt:.1f}s {msg} (elapsed {time.time()-t0:.0f}s)", flush=True)
