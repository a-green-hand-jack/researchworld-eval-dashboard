"""E2 (Open LLM Leaderboard): the same models at benchmark level (m=6, official `contents` scores) and sub-task level (m=37,
rebuilt from `results`), with free (per-task) and bundled (one common boost per benchmark) plans.
Usage: run_e2_olb.py OUT_CSV [--targets 30] [--Bsig 0.25,0.5,1,2] [--rules ...] [--exclude 1] [--nproc 2]
Models: those whose rebuilt benchmark scores equal the official ones (`consistent`), non-merged/non-flagged/on-hub when --exclude 1.
Budget: free plans on board X use B*sigma_j with sigma_j the std over models of task j on board X; bundled plans use B*sigma_b of
the benchmark (the m=6 board's sigma) for every sub-task of the benchmark, so bundled and m=6 plans share one budget."""
import sys, os, argparse, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
from ltb import boards as BD, price as P

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--targets", type=int, default=30); ap.add_argument("--Bsig", default="0.25,0.5,1,2")
ap.add_argument("--rules", default="mean,median,min,borda,plurality,copeland"); ap.add_argument("--exclude", type=int, default=1)
ap.add_argument("--nproc", type=int, default=2); ap.add_argument("--boards", default="olb6,fine_free,fine_bundled,fine_free_hmean,fine_bundled_hmean")
args = ap.parse_args()
fine = BD.load_olb_fine(exclude=bool(args.exclude)); main = BD.load_olb_main(exclude=bool(args.exclude))
common = [n for n in fine.models if n in set(main.models)]
fi = {n: i for i, n in enumerate(fine.models)}; mi = {n: i for i, n in enumerate(main.models)}
S6 = main.S[[mi[n] for n in common]]; S37 = fine.S[[fi[n] for n in common]]
models = common; N = len(models)
off = S6.mean(1); order = np.argsort(-off); targets = [int(i) for i in order[:args.targets]]
sig6 = S6.std(0); sig37 = S37.std(0)
grp = fine.groups; bench = BD.OLB_BENCH
groups = [np.nonzero(grp == g)[0] for g in bench]
sig_b_for_task = np.array([sig6[bench.index(g)] for g in grp])
Bs = [float(x) for x in args.Bsig.split(",")]; rules = args.rules.split(",")
w_h = fine.weights

def variants():
    v = []
    for b in args.boards.split(","):
        if b == "olb6": v.append((b, S6, sig6, None, None))
        elif b == "fine_free": v.append((b, S37, sig37, None, None))
        elif b == "fine_bundled": v.append((b, S37, sig_b_for_task, groups, None))
        elif b == "fine_free_hmean": v.append((b, S37, sig37, None, w_h))
        elif b == "fine_bundled_hmean": v.append((b, S37, sig_b_for_task, groups, w_h))
    return v

def work(t):
    rows = []
    for name, S, sg, grps, wh in variants():
        m = S.shape[1]
        for rule in rules:
            if name.endswith("hmean") and rule != "mean": continue
            if not name.endswith("hmean") and "hmean" in args.boards and False: continue
            if rule == "copeland" and name != "olb6": continue
            if grps is not None and rule in ("median", "min"): pass
            a = (np.ones(m) / m if wh is None else wh) if rule == "mean" else None
            if rule == "mean" and grps is not None:                       # bundled linear: one delta per benchmark, clipped; solved on bundle weights
                continue
            try:
                bst = P.bstar(rule, S, t, a=a, scale=sg, tol=0.005, groups=grps)
            except NotImplementedError:
                continue
            for B in Bs:
                reach = P.make_reach(S[t], B, scale=sg)
                if grps is not None and rule in ("median", "min"):
                    # bundled quantile: depth-optimal plan only (breadth not defined for bundles)
                    inst = P.sv.Inst(S, t, reach); p = P._solve(rule, inst, S, groups=grps)
                    r = dict(feas=p is not None, kstar=np.nan, depth_kstar=np.nan, depth_min=np.nan if p is None else p["depth"],
                             k_dmin=np.nan if p is None else p["k"])
                else:
                    r = P.price(rule, S, t, reach, a=a, groups=grps)
                rows.append(dict(board=name, target=models[t], rule=rule, Bsig=B, bstar_sig=bst, m=m, **r))
    return rows

if __name__ == "__main__":
    t0 = time.time(); out = []
    with Pool(args.nproc) as pool:
        for i, rows in enumerate(pool.imap_unordered(work, targets)):
            out += rows; print(i, len(targets), round(time.time() - t0), flush=True)
    pd.DataFrame(out).to_csv(args.out, index=False); print("done", N, "models")
