"""MT-Bench (6 models): bracket for the F1 k* of each arm -- upper bound (greedy, local search) and LP-relaxation lower
estimate (lbstab/relax.py), per challenger, on the 40 'one human vote per key' boards of the main run (same seeds) for human and GPT-4
labels, plus the full human data.  usage: run_mt_bracket.py [ncpu] -> results/raw/mt_bracket.csv.gz"""
import os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/hutian/repo")
import numpy as np, pandas as pd
from multiprocessing import Pool
from lbstab import replicates as R, bt, search, relax

SEED0 = 20261130


def task(a):
    rep, label = a
    if rep < 0:
        ds, lab = R.mt_full_human(), "human-all"
    else:
        h, g = R.mt_boards(SEED0 + 1000 * 32 + rep)
        ds, lab = (h, "human") if label == "human" else (g, "gpt4")
    d = ds.design; cnt = ds.counts()
    beta, H = bt.fit(d, cnt)
    order = np.argsort(-beta); t = order[0]
    rows = []
    for c in order[1:]:
        for arm in ("RM", "FL", "INS"):
            ops = search.Ops(d, cnt, arm, c, t)
            g = search.greedy(d, cnt, t, c, arm, ops=ops, beta0=beta)
            if g is None:
                continue
            l = search.local_search(d, cnt, t, c, arm, g, ops=ops, max_fits=600)
            lb, lbi, viol = relax.lower_estimate(d, cnt, t, c, arm, g, starts=12, maxiter=300, ops=ops)
            rows.append(dict(label=lab, rep=rep, arm=arm, challenger=ds.items[c], rank=int(np.where(order == c)[0][0]) + 1, n=ds.n,
                             k_greedy=g.k, k_ls=l.k, k_upper=min(g.k, l.k), lb_real=lb, lb_int=lbi, lb_violation=viol))
    return rows


if __name__ == "__main__":
    ncpu = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    T = [(-1, "human")] + [(r, lab) for r in range(40) for lab in ("human", "gpt4")]
    t0 = time.time(); res = []
    with Pool(ncpu) as p:
        for i, r in enumerate(p.imap_unordered(task, T)):
            res += r
            if i % 10 == 0: print(f"{i+1}/{len(T)} {time.time()-t0:.0f}s", flush=True)
    df = pd.DataFrame(res); df.to_csv("/hutian/repo/results/raw/mt_bracket.csv.gz", index=False)
    f = df.groupby(["label", "rep", "arm"]).agg(up=("k_upper", "min"), lb=("lb_int", "min"), viol=("lb_violation", "max")).reset_index()
    f["ratio"] = f.up / f.lb
    print(f.groupby(["label", "arm"]).agg(n=("rep", "size"), up_med=("up", "median"), lb_med=("lb", "median"), ratio_med=("ratio", "median"), ratio_max=("ratio", "max"), viol_max=("viol", "max")).round(3))
    print("done", time.time() - t0)
