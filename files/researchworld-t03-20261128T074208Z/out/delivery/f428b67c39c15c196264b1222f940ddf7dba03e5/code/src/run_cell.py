"""Run one cell: (dataset, model, model-seed) x explainers x budgets. Writes results/raw/<cell>.npz.
Usage: python src/run_cell.py --dataset german --model gbdt --mseed 0 --n 60 --R 20 --explainers kernel,permutation
Seeds are deterministic functions of (mseed, instance index, run, budget index)."""
import os, sys, time, argparse, json, zlib
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
from multiprocessing import Pool
from sklearn.model_selection import train_test_split
import data, models, explainers as E

OUT = os.path.join(os.path.dirname(__file__), "..", "results", "raw")
NB = 50  # background size

def setup(dataset, model, mseed, n, bgseed=None):
    model, _, output = model.partition("_")      # e.g. gbdt_logit = explain the raw score
    X, y, names, cat = data.load(dataset)
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3, random_state=0, stratify=y)
    rng = np.random.RandomState(1234)                      # fixed across model seeds: background and instances
    Bperm = rng.permutation(len(Xtr)); inst = rng.permutation(len(Xte))[:n]
    if bgseed is not None: Bperm = np.random.RandomState(5000 + bgseed).permutation(len(Xtr))   # background-resampling floor (E4)
    B = Xtr[Bperm[:NB]]
    sub = np.random.RandomState(100 + mseed).permutation(len(Xtr))[: int(0.8 * len(Xtr))]   # model seed = 80% subsample + init seed
    m = models.make_model(model, mseed, cat).fit(Xtr[sub], ytr[sub])
    acc = float(m.score(Xte, yte))
    return models.fast(m, cat), B, Xte[inst], inst, acc, names, (output or "prob")

def budgets(d, extra_top=True):
    default = 2 * d + 2048
    full = 2 ** d - 2
    L = [2 * d, 8 * d, 32 * d, default] + ([4 * default] if extra_top else [])
    out = []
    for m in L:
        if m >= full: m = full
        if m not in out: out.append(m)
    return out

def seed_of(*a): return zlib.crc32(repr(a).encode()) % (2**31 - 1)

_G = {}

def _work(args):
    i, names, ms, R, mseed, tag = args
    ex, x = _G["ex"], _G["Xi"][i]
    res = {}
    for nm in names:
        phi = np.zeros((len(ms), R, len(x)), np.float32); se = np.full_like(phi, np.nan); rows = np.zeros((len(ms), R), np.int64); sec = np.zeros((len(ms), R), np.float32)
        for bi, m in enumerate(ms):
            for r in range(R):
                t = time.perf_counter()
                p, s, nr = ex.run(nm, x, m, seed_of(tag, mseed, i, r, bi))
                sec[bi, r] = time.perf_counter() - t; phi[bi, r] = p; rows[bi, r] = nr
                if s is not None: se[bi, r] = s
        res[nm] = (phi, se, rows, sec)
    return i, res

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--model"); ap.add_argument("--mseed", type=int, default=0)
    ap.add_argument("--n", type=int, default=60); ap.add_argument("--R", type=int, default=20)
    ap.add_argument("--explainers", default="kernel"); ap.add_argument("--ref", default="auto")
    ap.add_argument("--budgets", default=""); ap.add_argument("--no_top", action="store_true")
    ap.add_argument("--ref_m", type=int, default=40000); ap.add_argument("--procs", type=int, default=2)
    ap.add_argument("--tag", default="main")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    name = f"{a.tag}__{a.dataset}__{a.model}__s{a.mseed}"
    m, B, Xi, inst, acc, fnames, output = setup(a.dataset, a.model, a.mseed, a.n)
    d = Xi.shape[1]
    ms = [int(v) for v in a.budgets.split(",")] if a.budgets else budgets(d, not a.no_top)
    ref = a.ref
    if ref == "auto":
        fam = a.model.split("_")[0]
        if fam == "rf" or (fam == "gbdt" and output == "logit"): ref = "treeshap"        # exact interventional TreeSHAP
        elif d <= 16: ref = "exact"                                                      # full enumeration (<= 65k coalitions)
        elif fam == "lr" and output == "logit": ref = "linear"                           # closed form
        else: ref = "unbiased_ref"                                                       # converged estimator, SE stored
    names = a.explainers.split(",")
    t0 = time.time()
    _G.update(m=m, B=B, Xi=Xi, ex=E.Explainers(models.predict_fn(m, output), B, m, output))   # inherited by forked workers
    with Pool(a.procs) as pool:
        # reference
        if ref == "unbiased_ref":
            jobs = [(i, ["unbiased"], [a.ref_m], 1, a.mseed, "ref") for i in range(len(Xi))]
        else:
            jobs = [(i, [ref], [0], 1, a.mseed, "ref") for i in range(len(Xi))]
        refphi = np.zeros((len(Xi), d)); refse = np.full((len(Xi), d), np.nan); refrows = np.zeros(len(Xi), np.int64)
        for i, res in pool.imap_unordered(_work, jobs):
            (ph, se, rw, sc), = res.values(); refphi[i] = ph[0, 0]; refse[i] = se[0, 0]; refrows[i] = rw[0, 0]
        print(f"[{name}] reference {ref} done {time.time()-t0:.0f}s", flush=True)
        out = dict(ref=refphi, ref_se=refse, ref_rows=refrows, instances=inst, X=Xi, budgets=np.array(ms), acc=acc, d=d,
                   ref_method=ref, bg_size=NB, n=len(Xi), R=a.R, mseed=a.mseed,
                   pred=models.predict_fn(m, output)(Xi), base=models.predict_fn(m, output)(B).mean(), output=output)
        for nm in names:
            jobs = [(i, [nm], ms, a.R, a.mseed, a.tag) for i in range(len(Xi))]
            phi = np.zeros((len(Xi), len(ms), a.R, d), np.float32); se = np.full_like(phi, np.nan)
            rows = np.zeros((len(Xi), len(ms), a.R), np.int64); sec = np.zeros((len(Xi), len(ms), a.R), np.float32)
            for i, res in pool.imap_unordered(_work, jobs):
                p, s, r, t = res[nm]; phi[i], se[i], rows[i], sec[i] = p, s, r, t
            out.update({f"{nm}__phi": phi, f"{nm}__se": se, f"{nm}__rows": rows, f"{nm}__sec": sec})
            print(f"[{name}] {nm} done {time.time()-t0:.0f}s", flush=True)
    np.savez_compressed(os.path.join(OUT, name + ".npz"), **out)
    json.dump(dict(cell=name, acc=acc, wall_s=time.time() - t0, procs=a.procs, budgets=ms, ref=ref, args=vars(a)),
              open(os.path.join(OUT, name + ".json"), "w"))
    print(f"[{name}] saved, wall {time.time()-t0:.0f}s, acc {acc:.3f}", flush=True)

if __name__ == "__main__":
    main()
