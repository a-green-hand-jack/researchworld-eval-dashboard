"""Additional grids run through the same runner (kept separate so that experiments.py, whose hash is the code
revision of E1-E10, is unchanged).  Usage: python extra.py E11 [--workers N]"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
import sys, time, argparse, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import experiments as X
from nets import ROOT

def grid_E11():
    """Dense limit: ER graphs, n=8000, mean degree 10..640, Bernoulli p in {.25,.5,.75}, smooth/steep nonlinear g."""
    jobs = []
    for d in (10, 40, 160, 640):
        for mech in ("convex", "saturating", "threshold"):
            jobs.append(dict(gspec=dict(kind="er", n=8000, d=d), mech=mech,
                             cells=[X.cell(design=("bern", p), tag="dense") for p in (0.25, 0.5, 0.75)],
                             ols=["linf", "quad", "truefd"], extra=("dm",), heavy=d))
    return jobs

GRIDS = dict(E11=grid_E11)

# ---------------------------------------------------------------- E12: does cross-validated model selection pick the right regression?
import numpy as np, pandas as pd
from sim import Pop, exposures, draw_assign, feat, design_matrix, ols_gate
from nets import make_graph, seed_for

CV_SETS = ["linf_d", "quad_d", "cubic_d", "twohop_d"]

def feat_cv(nm, z, f, c, f2, net, mech=None):
    """candidate models all contain log-degree so that selection is about the exposure form"""
    ld = net.ld
    return {"linf_d": [z, f, ld], "quad_d": [z, f, f * f, ld], "cubic_d": [z, f, f * f, f ** 3, ld],
            "twohop_d": [z, f, f2, ld]}[nm]

def cv_mse(X, y, folds):
    err = 0.0
    for k in np.unique(folds):
        tr, te = folds != k, folds == k
        b = np.linalg.lstsq(X[tr], y[tr], rcond=1e-10)[0]
        err += ((y[te] - X[te] @ b) ** 2).sum()
    return err / len(y)

def run_cv_job(args):
    exp, gspec, mech, inst, R, outdir, rev = args
    gn = X.gname(gspec)
    path = os.path.join(outdir, f"{gn}__{mech}__cv__i{inst}.parquet")
    if os.path.exists(path):
        return path, 0.0, "skip"
    t0 = time.time()
    net = X.get_net(gspec, inst)
    pop = Pop(net, mech, 1.0, inst)
    tau = pop.tau()[0]
    rng = np.random.default_rng(seed_for(exp, gn, inst, mech, "run"))
    n = net.n
    Z = draw_assign(net, ("bern", 0.5), R, rng)
    C, F, F2 = exposures(net, Z)
    Y = pop.mean_y(Z, C, F, F2) + pop.sigma * rng.standard_normal((n, R))
    one, zero = np.ones(n), np.zeros(n)
    dX = {}
    for nm in CV_SETS:
        dX[nm] = (design_matrix(feat_cv(nm, one, one, net.deg, one, net), n) - design_matrix(feat_cv(nm, zero, zero, zero, zero, net), n)).mean(0)
    rows = []
    for r in range(R):
        folds = rng.integers(0, 5, n)
        est, cv = {}, {}
        for nm in CV_SETS:
            Xo = design_matrix(feat_cv(nm, Z[:, r], F[:, r], C[:, r], F2[:, r], net), n)
            est[nm] = ols_gate(Xo, Y[:, r], dX[nm], net.comm)[0]
            cv[nm] = cv_mse(Xo, Y[:, r], folds)
        sel = min(cv, key=cv.get)
        best = min(est, key=lambda k: abs(est[k] - tau))
        rows.append(dict(rep=r, **{f"tau_{k}": v for k, v in est.items()}, **{f"cv_{k}": v for k, v in cv.items()},
                         sel=sel, tau_sel=est[sel], tau_best=est[best]))
    df = pd.DataFrame(rows)
    df["tau_true"], df["graph"], df["mech"], df["inst"], df["rev"] = tau, gn, mech, inst, rev
    tmp = path + f".{os.getpid()}.tmp"; df.to_parquet(tmp); os.replace(tmp, path)
    return path, time.time() - t0, f"rows={len(df)}"

def main_cv(workers, R=400, insts=5):
    outdir = os.path.join(ROOT, "results", "E12"); os.makedirs(outdir, exist_ok=True)
    rev = X.code_rev()
    gs = [dict(kind="er", n=4000, d=20), dict(kind="sbm", n=4000, d=20, K=20, mu=0.1), dict(kind="egofb"), dict(kind="stanford3")]
    work = [("E12", g, m, i, R, outdir, rev) for g in gs for m in ("linear", "convex", "saturating", "threshold", "twohop") for i in range(insts)]
    import multiprocessing as mp
    t0 = time.time()
    with mp.Pool(workers) as pool:
        for k, (p, dt, msg) in enumerate(pool.imap_unordered(run_cv_job, work), 1):
            print(f"[{k}/{len(work)}] {os.path.basename(p)} {dt:.1f}s {msg} (elapsed {time.time()-t0:.0f}s)", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("exp"); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--R", type=int, default=400); ap.add_argument("--insts", type=int, default=5)
    a = ap.parse_args()
    if a.exp == "E12":
        main_cv(a.workers, a.R, a.insts); sys.exit(0)
    jobs = GRIDS[a.exp]()
    outdir = os.path.join(ROOT, "results", a.exp); os.makedirs(outdir, exist_ok=True)
    rev = X.code_rev()
    work = [(a.exp, j, i, a.R, outdir, rev) for j in jobs for i in range(a.insts)]
    work.sort(key=lambda w: -w[1].get("heavy", 0) * len(w[1]["cells"]))
    print(f"{a.exp}: {len(work)} jobs, rev={rev}", flush=True)
    import multiprocessing as mp
    t0 = time.time()
    with mp.Pool(a.workers) as pool:
        for k, (jid, dt, msg) in enumerate(pool.imap_unordered(X.run_job, work), 1):
            print(f"[{k}/{len(work)}] {jid} {dt:.1f}s {msg} (elapsed {time.time()-t0:.0f}s)", flush=True)


