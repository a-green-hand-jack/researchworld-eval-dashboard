"""Replicated search-and-report simulation on the cached real matrix (see DESIGN.md sections 2-4).
usage: sim_real.py --cells RS:48:100,TPE:60:50 --reps 2000 [--ob] [--workers 2] [--out results/sim] [--chunks 6]"""
import sys, os, time, argparse, zlib, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
from lib import *
ROOT = 20261122
KIND = {"RS": 1, "CA": 2, "TPE": 3}

def run_cell(args):
    kind, param, n, reps, ob, ob_reps, chunks, outdir, matrix = args
    if matrix == 'synthetic':
        from synth import gen_pop; X = gen_pop(48, 1500, tau=0.08, a=1.0, seed=1)   # dry-run only (never used in the paper)
    else: X = load_matrix(max_chunks=chunks)[0]
    Kg, N = X.shape; tot = X.sum(1)
    rows = []; t0 = time.time()
    for rep in range(reps):
        dev_rng = np.random.default_rng(np.random.SeedSequence([ROOT, 1, n, rep]))       # shared by all optimizers (common random numbers)
        rng = np.random.default_rng(np.random.SeedSequence([ROOT, 2, KIND[kind], param, n, rep]))
        D = dev_rng.choice(N, size=n, replace=False); rest = np.setdiff1d(np.arange(N), D)
        I = dev_rng.choice(rest, size=300, replace=False)
        Xd = X[:, D]; th = (tot - Xd.sum(1)) / (N - n)                                     # accuracy on fresh questions pool \ D
        b = argmax_rand(X[:, I].mean(1), dev_rng)                                           # independently chosen baseline ("previous work")
        opt = make_opt(kind, param, rng)
        c, V = opt(Xd, rng); Rr = Xd[c].mean()
        row = dict(rep=rep, c=c, R=Rr, th=th[c], nvis=len(V), acc_c0=Xd[C0].mean(), th_c0=th[C0], b=b, th_b=th[b], th_best=th.max(), th_mean=th.mean())
        # NAIVE
        e, lo, hi = report_naive(Xd, c); row.update(est_NAIVE=e, lo_NAIVE=lo, hi_NAIVE=hi, tgt_NAIVE=th[c], ship_NAIVE=th[c])
        # SPLIT (also used for the split claim test)
        perm = rng.permutation(n); ns = int(round(n * 0.5)); S, Rr_idx = perm[:ns], perm[ns:]
        cs, _ = opt(Xd[:, S], rng); k = Xd[cs, Rr_idx].sum(); lo, hi = wilson(k, len(Rr_idx))
        row.update(est_SPLIT=k / len(Rr_idx), lo_SPLIT=lo, hi_SPLIT=hi, tgt_SPLIT=th[cs], ship_SPLIT=th[cs])
        dd = Xd[cs, Rr_idx] - Xd[b, Rr_idx]; sd = dd.std(ddof=1)
        row["claim_SPLIT"] = False if cs == b else bool(dd.mean() > 0) if sd == 0 else bool(dd.mean() / (sd / np.sqrt(len(Rr_idx))) > 1.6448536269514722)
        # CF5
        e, lo, hi = report_cf(Xd, opt, rng); row.update(est_CF5=e, lo_CF5=lo, hi_CF5=hi, tgt_CF5=th[c], ship_CF5=th[c])
        # MT-V / MT-G
        e, lo, hi = report_mt(Xd, c, V, rng); row.update(est_MTV=e, lo_MTV=lo, hi_MTV=hi, tgt_MTV=th[c], ship_MTV=th[c])
        e, lo, hi = report_mt(Xd, c, np.arange(Kg), rng); row.update(est_MTG=e, lo_MTG=lo, hi_MTG=hi, tgt_MTG=th[c], ship_MTG=th[c])
        e, lo, hi = report_eb(Xd, c, V); row.update(est_EB=e, lo_EB=lo, hi_EB=hi, tgt_EB=th[c], ship_EB=th[c])
        cn, cv, cg = claim_tests(Xd, c, b, V, rng); row.update(claim_NAIVE=cn, claim_MTV=cv, claim_MTG=cg)
        # OB (optional / expensive for adaptive optimizers)
        if ob and rep < ob_reps:
            e, lo, hi = report_ob(Xd, opt, c, Rr, rng); row.update(est_OB=e, lo_OB=lo, hi_OB=hi, tgt_OB=th[c], ship_OB=th[c])
        rows.append(row)
    df = pd.DataFrame(rows); df.attrs.update(kind=kind, param=param, n=n)
    os.makedirs(outdir, exist_ok=True)
    f = f"{outdir}/{kind}{param}_n{n}.parquet"; df.to_parquet(f)
    return f, time.time() - t0

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", required=True); ap.add_argument("--reps", type=int, default=2000)
    ap.add_argument("--ob", action="store_true"); ap.add_argument("--ob_reps", type=int, default=10**9)
    ap.add_argument("--workers", type=int, default=1); ap.add_argument("--out", default="/work/results/sim")
    ap.add_argument("--chunks", type=int, default=None); ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    jobs = []
    for cell in a.cells.split(","):
        kind, param, n = cell.split(":"); jobs.append((kind, int(param), int(n), a.reps, a.ob, a.ob_reps, a.chunks, a.out, 'synthetic' if a.synthetic else None))
    from multiprocessing import Pool
    with Pool(a.workers) as p:
        for f, dt in p.imap_unordered(run_cell, jobs):
            print(f, f"{dt:.0f}s", flush=True)
