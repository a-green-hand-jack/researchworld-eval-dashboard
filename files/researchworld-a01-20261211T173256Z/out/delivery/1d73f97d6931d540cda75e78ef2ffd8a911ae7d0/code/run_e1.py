"""E1: price of first place per (target, rule, boost budget B) on one board.
Usage: run_e1.py BOARD OUT_CSV [--targets all|topK] [--B 2,5,10,20,50,100] [--rules mean,micro,median,min,borda,plurality,copeland]
                [--nproc 2] [--bstar 1] [--exclude 1]
Columns: board,target,off_rank,rule,B,feas,kstar,depth_kstar,depth_min,k_dmin,[bstar,uniform_depth per (target,rule) on the first B row]."""
import sys, argparse, time, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
from ltb import boards as BD, price as P, solvers as SV
from ltb.rules import aggregate

ap = argparse.ArgumentParser()
ap.add_argument("board"); ap.add_argument("out")
ap.add_argument("--targets", default="all"); ap.add_argument("--B", default="2,5,10,20,50,100")
ap.add_argument("--rules", default="mean,micro,median,min,borda,plurality,copeland")
ap.add_argument("--nproc", type=int, default=2); ap.add_argument("--bstar", type=int, default=1)
ap.add_argument("--exclude", type=int, default=1)
ap.add_argument("--restrict", type=int, default=0, help="common-incumbent variant: price against the official top-K rivals only (board = target + those K)")
args = ap.parse_args()

def load(name, exclude=1):
    if name == "helm": return BD.load_helm()
    if name == "olb6": return BD.load_olb_main(exclude=bool(exclude))
    if name == "olb_fine": return BD.load_olb_fine(exclude=bool(exclude))
    raise ValueError(name)

bd = load(args.board, args.exclude); S_full = bd.S; N, m = S_full.shape
Bs = [float(x) for x in args.B.split(",")]; rules = args.rules.split(",")
off = bd.official(); order = np.argsort(-off); rank = np.empty(N, int); rank[order] = np.arange(1, N + 1)
if args.targets == "all": targets = list(range(N))
else: targets = list(order[:int(args.targets.replace("top", ""))])

def wts(rule):
    if rule == "mean": return np.ones(m) / m if bd.weights is None else None
    if rule == "micro": return np.asarray(bd.n_items, float) / bd.n_items.sum()
    return None

def agg_for(rule):
    if rule == "mean": return "lin", dict(a=np.ones(m) / m)
    if rule == "micro": return "lin", dict(a=wts("micro"))
    return rule, {}

def work(t):
    rows = []; S = S_full; N = S_full.shape[0]; tid = t
    if args.restrict:
        I = [i for i in order if i != t][:args.restrict]; S = S_full[[t] + I]; N = S.shape[0]; t = 0; names = [bd.models[tid]] + [bd.models[i] for i in I]
    else: names = bd.models
    for rule in rules:
        fam, kw = agg_for(rule)
        a = kw.get("a")
        A = aggregate(fam, S, **kw); own_rank = int((A > A[t]).sum() + 1); leader = int(np.argmax(np.where(np.arange(N) == t, -np.inf, A)))
        s0 = SV.stats_snapshot()
        bst = P.bstar(rule if rule in ("mean", "micro") else rule, S, t, a=a) if args.bstar else np.nan
        un = P.uniform_boost(rule, S, t, rule_kw=kw) if True else np.nan
        sb = SV.stats_delta(s0); bst_notopt = sb["limit_sol"] + sb["limit_nosol"] + sb["other"]
        for B in Bs:
            t0 = time.time(); s1 = SV.stats_snapshot()
            r = P.price(rule, S, t, P.make_reach(S[t], B), a=a)
            sd = SV.stats_delta(s1)
            r.update(milp_n=sd["n"], milp_notopt=sd["limit_sol"] + sd["limit_nosol"] + sd["other"], milp_limit_nosol=sd["limit_nosol"], milp_maxgap=sd["maxgap"],
                     bstar_milp_n=sb["n"], bstar_milp_notopt=bst_notopt)
            rows.append(dict(board=bd.name, target=bd.models[tid], tid=tid, off_rank=int(rank[tid]), rule=rule, own_rank=own_rank,
                             leader=names[leader], B=B, bstar=bst, uniform_depth=un, secs=round(time.time() - t0, 2), **r))
    return rows

if __name__ == "__main__":
    t0 = time.time()
    with Pool(args.nproc) as pool:
        out = []
        for i, rows in enumerate(pool.imap_unordered(work, targets)):
            out += rows
            if i % 5 == 0: print(i, len(targets), round(time.time() - t0), flush=True)
    pd.DataFrame(out).sort_values(["off_rank", "rule", "B"]).to_csv(args.out, index=False)
    print("done", round(time.time() - t0), "s")
