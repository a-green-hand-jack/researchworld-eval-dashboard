"""Ablations (sensitivity to number of source models, IRT dimension, target prior strength) on small benchmarks.
Monkey-patches the split function to subsample sources; everything else is the main-grid code path."""
import os, sys, time, itertools, hashlib
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, "/work/code")
import numpy as np, pandas as pd, multiprocessing as mp
import bp, run_grid

BEN = ["arc_challenge", "gpqa", "ifeval", "musr", "mmlu", "gsm", "legalbench", "med_qa"]
TAGS = ([("nsrc%d" % m, dict(max_src=m)) for m in (10, 25, 50, 100)] +
        [("d%d" % d, dict(d=d)) for d in (1, 5)] +
        [("lamt%g" % l, dict(lam_t=l)) for l in (0.01, 0.03, 1.0, 3.0)])
OUT = "/work/results/ablate"
_orig = bp.make_split

def job(a):
    bench, scheme, sp, tag, kw = a
    fn = f"{OUT}/raw/{bench}_{scheme}_{sp}_{tag}.csv.gz"
    if os.path.exists(fn): return fn
    cfg = dict(bp.CFG); max_src = kw.get("max_src")
    cfg.update({k: v for k, v in kw.items() if k != "max_src"})
    def ms(Y, names, scheme_, split_idx, bid):
        src, tgt = _orig(Y, names, scheme_, split_idx, bid)
        if max_src is not None and len(src) > max_src:
            r = np.random.default_rng(np.random.SeedSequence([bid, split_idx, max_src, 5]))
            src = np.sort(r.choice(src, size=max_src, replace=False))
        return src, tgt
    run_grid.make_split = ms
    df, info = run_grid.run_split(bench, scheme, sp, cfg, 5, ns=[10, 25, 50, 100])
    df["tag"] = tag; df["rev"] = run_grid.code_rev()
    df.to_csv(fn + ".tmp", index=False, compression="gzip"); os.replace(fn + ".tmp", fn)
    return fn

if __name__ == "__main__":
    os.makedirs(OUT + "/raw", exist_ok=True)
    jobs = [(b, s, sp, t, kw) for b in BEN for s in ("rand", "top") for sp in range(10) for t, kw in TAGS]
    t0 = time.time()
    with mp.Pool(4) as p:
        for k, f in enumerate(p.imap_unordered(job, jobs)):
            if k % 50 == 0: print(k, len(jobs), time.time() - t0, flush=True)
