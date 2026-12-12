"""RQ2 (b)/(c)/(d): comparing separately tuned systems from reported scores.

G systems are tuned on the same search questions D; system g searches its own random K_g-subset of the menu (c0 always in
it) with random search or successive halving. Each system's reported score is computed by each reporter:
  R0   best score on D (paired test between systems on D)
  R0c  the top-5 configs of the search on D are re-ranked on a separate test set T (n questions) and the best one is reported
       with its score on T (paired test on T)
  R1   one common hold-out of 30% of D for all systems; every system searches the remaining 70%, reports on the hold-out
       (paired test on the hold-out)
  R3b  empirical-Bayes shrinkage of the winner's score (random search only; no test)
Truth = fresh accuracy of the config each reporter reports on. For each rep and reporter we record top-1 agreement,
Kendall tau, flipped pairs and false claims "A > B" (one-sided paired test p < 0.05 while theta_A <= theta_B).
  python rq2.py --world synth --params ... --budgets 5,10,25,50 --ns 100,200 --reps 200 --out results/synth_rq2 [--null]"""
import argparse, os, sys, time, numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rwe.loader import make_world
from rwe.replicate import OPT, sample_cfgs, _amax
from rwe import reporters as R
from rwe.optim import greedy_local
from functools import partial


def run_system(Yd, Yt, cfgs, opt, th, rng, split, search_fn):
    n = Yd.shape[0]
    Yobs, sel, vis = search_fn(Yd, cfgs, rng)
    out = {}
    c = int(vis[sel]); out["R0"] = (c, Yd[:, c], Yobs[:, sel].mean())
    sc = np.nanmean(Yobs, axis=0)
    top = np.argsort(-sc + 1e-9 * rng.random(len(sc)))[:5]
    tcol = np.array([Yt[:, vis[j]].mean() for j in top]); cc = int(vis[top[_amax(tcol, rng)]])
    out["R0c"] = (cc, Yt[:, cc], Yt[:, cc].mean())
    rep_idx, s_idx = split
    _, s2, v2 = search_fn(Yd[s_idx], cfgs, rng); c1 = int(v2[s2])
    out["R1"] = (c1, Yd[rep_idx, c1], Yd[rep_idx, c1].mean())
    if not np.isnan(Yobs).any() and Yobs.shape[1] > 1:
        e = R.eb_shrink(Yobs, sel)[0]
        out["R3b"] = (c, Yd[:, c], float(e))
    return out


def kendall(a, b):
    if len(a) < 2: return np.nan
    t = stats.kendalltau(a, b).statistic
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", default="synth"); ap.add_argument("--params", default="{}"); ap.add_argument("--matrix", default="")
    ap.add_argument("--menu_cols", default="0:60"); ap.add_argument("--null", action="store_true")
    ap.add_argument("--budgets", default="5,10,25,50"); ap.add_argument("--opt", default="random")
    ap.add_argument("--ns", default="100,200"); ap.add_argument("--reps", type=int, default=200); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    world = make_world(a.world, a.params, a.matrix, a.menu_cols, a.null, a.seed)
    th = world.theta
    budgets = [int(x) for x in a.budgets.split(",")]
    search_fn = partial(greedy_local, attrs=world.attrs) if a.opt == "greedy" else OPT[a.opt]
    rows, prow = [], []
    t0 = time.time()
    for n in [int(x) for x in a.ns.split(",")]:
        nblk = max(2, world.YW.shape[0] // n) if a.world != "synth" else 1
        for rep in range(a.reps):
            if a.world == "synth":
                Yd, Yt, block, permid = world.draw(n, rng), world.draw(n, rng), rep, rep
            else:
                if rep % nblk == 0: perm = rng.permutation(world.YW.shape[0])
                permid = rep // nblk
                block = rep % nblk
                Yd = world.draw(n, rng, perm[block * n:(block + 1) * n]); tb = (block + 1) % nblk
                Yt = world.draw(n, rng, perm[tb * n:(tb + 1) * n])
            p = rng.permutation(n); m = int(round(0.3 * n)); split = (p[:m], p[m:])
            M = Yd.shape[1]
            res = []
            for K in budgets:
                cf = sample_cfgs(M, K, rng)
                res.append(run_system(Yd, Yt, cf, a.opt, th, rng, split, search_fn))
            for Rn in ("R0", "R0c", "R1", "R3b"):
                if not all(Rn in r for r in res): continue
                est = np.array([r[Rn][2] for r in res])
                cfg = np.array([r[Rn][0] for r in res]); tgt = th[cfg]
                top1 = int(np.argmax(est) == np.argmax(tgt)) if np.ptp(tgt) > 0 else np.nan
                rows.append(dict(n=n, rep=rep, block=block, perm=permid, nblk=nblk, reporter=Rn, G=len(res), top1=top1, kendall=kendall(est, tgt),
                                 regret=tgt.max() - tgt[int(np.argmax(est))],
                                 pick_budget=budgets[int(np.argmax(est))], true_budget=budgets[int(np.argmax(tgt))]))
                for i in range(len(res)):
                    for j in range(len(res)):
                        if i == j: continue
                        d = res[i][Rn][1] - res[j][Rn][1] if Rn != "R3b" else None
                        if d is None:
                            pv = np.nan
                        else:
                            sd = d.std(ddof=1); pv = float(stats.norm.sf(d.mean() / (sd / np.sqrt(len(d))))) if sd > 0 else 1.0
                        prow.append(dict(n=n, rep=rep, block=block, perm=permid, nblk=nblk, reporter=Rn, Ka=budgets[i], Kb=budgets[j], est_diff=est[i] - est[j],
                                         true_diff=tgt[i] - tgt[j], p_A_better=pv))
        print(f"n={n} {time.time() - t0:.0f}s", flush=True)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    tag = a.world + ("_null" if a.null else "")
    pd.DataFrame(rows).assign(world=tag, opt=a.opt, seed=a.seed).to_parquet(a.out + "_rank.parquet")
    pd.DataFrame(prow).assign(world=tag, opt=a.opt, seed=a.seed).to_parquet(a.out + "_syspairs.parquet")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
