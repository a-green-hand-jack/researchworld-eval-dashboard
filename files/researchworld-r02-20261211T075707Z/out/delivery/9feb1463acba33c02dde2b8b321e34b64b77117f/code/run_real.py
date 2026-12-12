"""Real-data runs (DESIGN.md addendum A).
usage: python3 code/run_real.py NPROC [--cases a,b] [--reps 200] [--ncal 100,500] [--out results/real_raw] [--failure]
One task = 10 random splits of one (case, n_cal); with --failure the calibration set comes from SNLI and the test set is MNLI-matched (and reverse).
Output per task: <id>.parquet (one row per split x method) and <id>.npz (per-item sums for the item bootstrap)."""
import sys, os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
import time, traceback, warnings
import numpy as np, pandas as pd
from compconf.realdata import Case, CASES, N_CALS, split_indices, hash_seed
from compconf.real import run_split


def run_task(t, out, data_kw):
    case = Case(t["case"], **data_kw)
    if t.get("failure"):
        src, tgt = Case(t["src"], **data_kw), Case(t["tgt"], **data_kw)
    rows = []
    sums = None
    for rep, seed in zip(t["reps"], t["seeds"]):
        if t.get("failure"):
            ns, nt = src.n, tgt.n
            Y = np.vstack([src.Y, tgt.Y]); N = np.concatenate([src.N, tgt.N])
            L = np.concatenate([src.labels, tgt.labels])
            logits = np.vstack([src.logits, tgt.logits])
            from scipy.special import softmax
            P = np.maximum(softmax(logits, 1), 1e-9); P /= P.sum(1, keepdims=True)
            rng = np.random.default_rng(seed)
            ps = rng.permutation(ns)
            n = t["n_cal"]
            sig, cal = ps[:n], ps[n:2 * n]
            te = ns + np.arange(nt)
            r, ic, il = run_split(Y, N, lambda tr: (lambda ix: P[ix]), np.array([], int), sig, cal, te, seed, floor=src.floor, labels=L)
            n_items = len(Y)
        else:
            tr, sig, cal, te = split_indices(case.n, case.n_train, t["n_cal"], seed)
            r, ic, il = run_split(case.Y, case.N, case.predictor_factory(seed), tr, sig, cal, te, seed, floor=case.floor, labels=case.labels)
            n_items = case.n
            te = te
        for row in r:
            row.update(case=t["case"], rep=rep)
        rows += r
        if sums is None:
            methods = [row["method"] for row in r]
            sums = dict(methods=np.array(methods), cov=np.zeros((n_items, len(methods))), nt=np.zeros(n_items),
                        lc=np.zeros((n_items, len(methods))), nlc=np.zeros((n_items, len(methods))))
        mi = {m: j for j, m in enumerate(sums["methods"])}
        sums["nt"][te] += 1
        for m, cv in ic.items():
            sums["cov"][te, mi[m]] += cv
        # counted items are the first positions of the test set (same order as run_split)
        for m, (lc, fail) in il.items():
            pos = te[:len(lc)]
            ok = ~np.isnan(lc)
            sums["lc"][pos[ok], mi[m]] += lc[ok]; sums["nlc"][pos[ok], mi[m]] += 1
    df = pd.DataFrame(rows)
    tmp = os.path.join(out, t["id"] + ".tmp.parquet")
    df.to_parquet(tmp, index=False); os.replace(tmp, os.path.join(out, t["id"] + ".parquet"))
    tmpz = os.path.join(out, t["id"] + ".tmp.npz")
    np.savez_compressed(tmpz, **sums); os.replace(tmpz, os.path.join(out, t["id"] + ".npz"))


def build_tasks(cases, reps, ncals, block=10, failure=False):
    T = []
    if failure:
        for src, tgt, d in (("snli-deberta", "mnli-deberta", "F1"), ("mnli-deberta", "snli-deberta", "F2"),
                            ("snli-minilm", "mnli-minilm", "F1m"), ("mnli-minilm", "snli-minilm", "F2m")):
            for r0 in range(0, reps, block):
                rr = list(range(r0, min(r0 + block, reps)))
                T.append(dict(id=f"real-{d}-n500-r{r0:04d}", case=src, failure=True, src=src, tgt=tgt, n_cal=500,
                              reps=rr, seeds=[hash_seed("real", d, 500, r) for r in rr]))
        return T
    for c in cases:
        for n in ncals or N_CALS[CASES[c][0]]:
            if n not in N_CALS[CASES[c][0]]:
                continue
            for r0 in range(0, reps, block):
                rr = list(range(r0, min(r0 + block, reps)))
                T.append(dict(id=f"real-{c}-n{n}-r{r0:04d}", case=c, n_cal=n, reps=rr, seeds=[hash_seed("real", c, n, r) for r in rr]))
    return T


def worker(tasks, out, lockdir, wid, data_kw):
    warnings.filterwarnings("ignore")
    for t in tasks:
        if os.path.exists(os.path.join(out, t["id"] + ".parquet")):
            continue
        try:
            os.mkdir(os.path.join(lockdir, t["id"]))
        except FileExistsError:
            continue
        t0 = time.time()
        try:
            run_task(t, out, data_kw)
            print(f"[w{wid}] {t['id']} done in {time.time() - t0:.0f}s", flush=True)
        except Exception:
            traceback.print_exc(); print(f"[w{wid}] {t['id']} FAILED", flush=True)


if __name__ == "__main__":
    import multiprocessing as mp
    nproc = int(sys.argv[1])
    arg = lambda f, d=None: sys.argv[sys.argv.index(f) + 1] if f in sys.argv else d
    cases = arg("--cases", ",".join(CASES)).split(",")
    reps = int(arg("--reps", 200))
    ncals = tuple(int(x) for x in arg("--ncal", "").split(",")) if arg("--ncal") else None
    out = arg("--out", "results/real_raw")
    data_kw = dict(data=arg("--data", "/hutian/data"), feat=arg("--feat", "/hutian/feat"))
    tasks = build_tasks(cases, reps, ncals, failure="--failure" in sys.argv)
    os.makedirs(out, exist_ok=True); lockdir = os.path.join(out, "locks"); os.makedirs(lockdir, exist_ok=True)
    print(len(tasks), "tasks", flush=True)
    ps = [mp.Process(target=worker, args=(tasks, out, lockdir, i, data_kw)) for i in range(nproc)]
    [p.start() for p in ps]; [p.join() for p in ps]
