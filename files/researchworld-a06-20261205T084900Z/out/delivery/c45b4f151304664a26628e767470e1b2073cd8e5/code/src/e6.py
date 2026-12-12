"""E6: decisions made from reported scores. Per replication rows (parquet) for three decision families.
 lift:   tuned (search K configs on S) vs untuned (fixed reference config Z): reported lift, corrected lifts, claim flags.
 ab:     system A (K_A configs, own search) vs system B (K_B configs); shared question set (paired) or disjoint sets.
 budget: best-so-far along a random search of K_max evaluations: reported vs fresh value at budgets 1..K_max.
 rank:   M systems with different K (and n): Kendall tau between reported and fresh ranking.
Usage: e6.py POOLSPEC OUT.parquet --reps R --seed S"""
import sys, os, argparse, json
import numpy as np, pandas as pd
from scipy.stats import kendalltau
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import poolio
from core import draw_split, fresh, run_rs, argmax_tb
import protocols as P

ap = argparse.ArgumentParser(); ap.add_argument("poolspec"); ap.add_argument("out")
ap.add_argument("--reps", type=int, default=2000); ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--gen", default="S"); ap.add_argument("--procs", type=int, default=4)
# design (defaults = the synthetic-arm design; the real arm passes its own n and K grids, K <= the generator's completed configs)
ap.add_argument("--ns", default="100,400"); ap.add_argument("--lift-K", default="4,16,64")
ap.add_argument("--ab", default="4:4,16:4,64:4,64:16"); ap.add_argument("--budget-K", default="1,2,4,8,16,32,64")
ap.add_argument("--rank-K", default="1,2,4,8,16,32,64"); ap.add_argument("--rank-n", default="50,100,200,400"); ap.add_argument("--rank-n0", type=int, default=100); ap.add_argument("--rank-nK", type=int, default=8)
ap.add_argument("--boot-w", type=int, default=None, help="draw ONE pool-bootstrap weight vector (multinomial, seeded) and run every replication on that bootstrap pool (rows are flagged boot=True)")
args = ap.parse_args()
ints = lambda s: [int(x) for x in s.split(",")]
KS = ints(args.budget_K); NS = ints(args.ns); LIFT_K = ints(args.lift_K); RANK_K = ints(args.rank_K); RANK_N = ints(args.rank_n)
AB = [tuple(map(int, p.split(":"))) for p in args.ab.split(",")]


def paired_ci_excl0(d):
    se = d.std(ddof=1) / np.sqrt(len(d))
    m = d.mean()
    return bool(m - 1.96 * se > 0), float(m), float(se)


def one(pool, gen, n, K, rng, S=None, w=None):  # w: pool-bootstrap weights (None: the pool itself)
    cand = pool.cands(gen)
    if S is None: S = draw_split(pool, n, rng, gen == "D", w)
    tr = run_rs(pool, S, cand, K, rng)
    return S, tr


def lift_rep(pool, rng, n, K, gen, w=None):
    S, tr = one(pool, gen, n, K, rng, w=w)
    z = pool.meta["ref"]
    y = tr.Y[:, tr.selcol]; yz = pool.X[S, z].astype(float)
    ob, _ = P.est_ob(tr.Y, rng); eb = P.est_eb(tr.Y, tr.selcol)
    d = y - yz
    excl, m, se = paired_ci_excl0(d)
    # corrected lifts: replace the winner's mean by the corrected estimate, keep the untuned score (a fixed config)
    row = dict(n=n, K=K, true_lift=float(fresh(pool, tr.sel, S, w) - fresh(pool, z, S, w)), rep_lift=float(d.mean()),
               lift_ob=ob - yz.mean(), lift_eb=eb - yz.mean(), ci_excl0_naive=excl, paired_se=se)
    # CI-based corrected rule: lower end of the Bonferroni-over-K paired interval excludes 0
    from scipy.stats import norm
    row["ci_excl0_bonf"] = bool(m - norm.ppf(1 - 0.025 / max(K, 1)) * se > 0)
    # disjoint-report-set lift (R2): search on half of S, report both systems on the other half
    perm = rng.permutation(n); Sa, Sb = S[perm[: n // 2]], S[perm[n // 2:]]
    tra = run_rs(pool, Sa, pool.cands(gen), K, rng)
    d2 = pool.X[Sb, tra.sel].astype(float) - pool.X[Sb, z]
    e2, m2, se2 = paired_ci_excl0(d2)
    row.update(true_lift_r2=float(fresh(pool, tra.sel, S, w) - fresh(pool, z, S, w)), rep_lift_r2=m2, ci_excl0_r2=e2)
    return row


def ab_rep(pool, rng, n, KA, KB, gen, shared, w=None):
    SA, trA = one(pool, gen, n, KA, rng, w=w)
    SB, trB = (SA, None)
    if shared: _, trB = one(pool, gen, n, KB, rng, S=SA, w=w)
    else: SB, trB = one(pool, gen, n, KB, rng, w=w)
    ra, rb = trA.Y[:, trA.selcol].mean(), trB.Y[:, trB.selcol].mean()
    # fresh accuracy of both on a common truth block: exclude both search sets
    both = np.union1d(SA, SB)
    fa = float(fresh(pool, trA.sel, both, w)); fb = float(fresh(pool, trB.sel, both, w))
    out = dict(n=n, KA=KA, KB=KB, shared=shared, true_diff=fa - fb, rep_diff=float(ra - rb))
    if shared:
        d = trA.Y[:, trA.selcol] - trB.Y[:, trB.selcol]; e, m, se = paired_ci_excl0(d); out["ci_excl0_naive"] = e
        ea, _ = P.est_ob(trA.Y, rng); eb_, _ = P.est_ob(trB.Y, rng)
        out["diff_ob"] = float(ea - eb_)
        out["diff_eb"] = float(P.est_eb(trA.Y, trA.selcol) - P.est_eb(trB.Y, trB.selcol))
    return out


def budget_rep(pool, rng, n, gen, w=None):
    cand = pool.cands(gen); S = draw_split(pool, n, rng, gen == "D", w)
    order = rng.permutation(cand)[:max(KS)]
    Y = pool.X[S][:, order].astype(float).mean(0)
    rows = []
    best = -1; bi = 0
    for k in range(len(order)):
        if Y[k] > best: best, bi = Y[k], k
        if (k + 1) in KS:
            rows.append(dict(n=n, budget=k + 1, reported=float(best), fresh=float(fresh(pool, order[bi], S, w))))
    return rows


def rank_rep(pool, rng, gen, M=8, mode="K", w=None):
    ks, ns = [], []
    for m in range(M):
        ks.append(int(rng.choice(RANK_K) if mode == "K" else args.rank_nK))
        ns.append(args.rank_n0 if mode == "K" else int(rng.choice(RANK_N)))
    reps, frs = [], []
    for k, n in zip(ks, ns):
        S, tr = one(pool, gen, n, k, rng, w=w)
        reps.append(tr.Y[:, tr.selcol].mean()); frs.append(float(fresh(pool, tr.sel, S, w)))
    tau = kendalltau(reps, frs)[0]
    return dict(mode=mode, tau=float(tau), sd_logK=float(np.std(np.log(ks))), sd_logn=float(np.std(np.log(ns))),
                M=M)


def work(a):
    spec, seedseq, reps, gen = a
    pool = poolio.load(spec); rng = np.random.default_rng(seedseq)
    w = None
    if args.boot_w is not None:   # one bootstrap pool for the whole run (same weights in every worker: seeded by --boot-w)
        w = np.random.default_rng(args.boot_w).multinomial(pool.N, np.full(pool.N, 1.0 / pool.N)).astype(float)
    rows = []
    for r in range(reps):
        for n in NS:
            for K in LIFT_K:
                rows.append(dict(fam="lift", rep=r, gen=gen, **lift_rep(pool, rng, n, K, gen, w)))
            for KA, KB in AB:
                for shared in [True, False]:
                    rows.append(dict(fam="ab", rep=r, gen=gen, **ab_rep(pool, rng, n, KA, KB, gen, shared, w)))
            for b in budget_rep(pool, rng, n, gen, w):
                rows.append(dict(fam="budget", rep=r, gen=gen, **b))
        for mode in ["K", "n"]:
            rows.append(dict(fam="rank", rep=r, gen=gen, **rank_rep(pool, rng, gen, mode=mode, w=w)))
    for x in rows: x["boot"] = w is not None
    return rows


if __name__ == "__main__":
    from multiprocessing import Pool as MP
    ss = np.random.SeedSequence(args.seed).spawn(args.procs)
    per = int(np.ceil(args.reps / args.procs))
    with MP(args.procs) as p:
        res = p.map(work, [(args.poolspec, s, per, args.gen) for s in ss])
    df = pd.DataFrame([r for rr in res for r in rr])
    df.to_parquet(args.out); print("rows", len(df))
