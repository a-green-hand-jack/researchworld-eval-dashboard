"""P3 adaptivity test (synthetic arm): failure-conditioned proposals. Spec: Brief page of idea-repo, section 'Adaptivity test (P3)'.

World (one fresh world per replication, so the replication interval includes question sampling; there is no fixed pool):
  questions q = 1..n+m, n search questions then m fresh (truth) questions; latent difficulty b_q ~ N(0,1); the *type* of a question is its
  difficulty quantile bin (--types bins of N(0,1); the type only restricts which fresh questions a genuine fix can repair); a root config is correct on q with p = g + (1-g) sigmoid(a (theta0 - b_q)).
Search (hill climb): rounds r = 1..R; each round B children are made from the current best-so-far config ('parent') and scored on the n search
  questions; the best child replaces the parent if its search accuracy is strictly higher. K = 1 + B * r configs have been scored after r rounds.
Child of a parent (the three mechanisms of the spec, plus exchangeable noise):
  * every question the parent gets WRONG on the search set is attended with probability phi: the child is then correct on it (instance fitting);
  * an attended fix is a GENUINE (transferring) fix with probability rho: besides the attended question, the child also corrects wrong questions of the same
    type among the questions outside the search set (the fresh ones; for the R2 climb also the held-out half Sb). PARITY: a genuine fix repairs in expectation
    m_o / n_s of them (m_o = number of such questions, n_s = search size), so it raises the fresh accuracy by 1/n_s, exactly the search-set gain of the
    attended question: rho = 1 is pure improvement (no reported-fresh gap from the fixes), rho = 0 pure instance fitting (gain on the search set only);
  * every question the parent gets right is broken with probability psi (on search and fresh questions alike);
  * exchangeable noise: every question the parent gets wrong is accidentally fixed with probability nu = psi * a / (1 - a), a = parent accuracy,
    on search and fresh questions alike (keeps the accuracy stationary and makes children differ randomly even when phi = 0; this is the
    selection-only world: phi = 0 is the control, the 'adaptivity' of a cell is its excess over the phi = 0 cell at the same n, rounds).
  The fresh part of a child is only realised when the child becomes the incumbent (it is never needed otherwise).
Truth: fresh accuracy of the delivered config on the m fresh questions (m = 4000; the truth-block noise is part of the replication noise).
Protocols (all computed on the same trace Y, n x K correctness of every scored config on the search set, selected column = incumbent):
  R0 resubstitution; R4a optimism bootstrap (argmax re-applied to a fixed trace; protocols.est_ob); R4b empirical Bayes (protocols.est_eb);
  R4d Bonferroni band; R2 = search on a random half Sa of S (the SAME process on n/2 questions), report accuracy of its incumbent on the other
  half Sb (never used for search: Sb behaves like fresh questions in the child construction); R2' (R2 without the demo reservoir) equals R2 here (no demos).
  Intervals are Wald, as in protocols.py; the target of an estimate is the fresh accuracy of the config that protocol delivers.
Usage: p3_adapt.py OUT.parquet --reps R --seed S [--phis ..] [--rhos ..] [--ns ..] [--psis ..] [--procs P]
The selection-only control proc='rs' (K-1 independent noise children of the root) is written for the phi=0 cell; proc='chain' rows are the hill climb."""
import sys, os, argparse, time
import numpy as np, pandas as pd
from scipy.stats import norm
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from protocols import est_ob, est_eb, wald
from core import argmax_tb

ap = argparse.ArgumentParser(); ap.add_argument("out")
ap.add_argument("--reps", type=int, default=600); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--procs", type=int, default=4)
ap.add_argument("--phis", default="0.01,0.03,0.1"); ap.add_argument("--rhos", default="0,0.25,0.5,0.75,1"); ap.add_argument("--ns", default="100,400")
ap.add_argument("--psis", default="0.003,0.01"); ap.add_argument("--B", type=int, default=4); ap.add_argument("--R", type=int, default=64)
ap.add_argument("--m", type=int, default=4000); ap.add_argument("--types", type=int, default=20)
ap.add_argument("--theta0", type=float, default=-0.6); ap.add_argument("--a", type=float, default=1.4); ap.add_argument("--g", type=float, default=0.1)
ap.add_argument("--checkpoints", default="1,2,4,8,16,32,64")
args = ap.parse_args()
CKPT = [int(x) for x in args.checkpoints.split(",")]


class Climb:
    """One hill-climb on a world. Search questions = idx_s; 'other' questions (fresh to the process) = idx_o. State: parent correctness on both."""

    def __init__(self, root, types, ns, rng, phi, rho, psi, B):
        self.rng = rng; self.phi, self.rho, self.psi, self.B = phi, rho, psi, B
        self.ts, self.to = types[:ns], types[ns:]
        self.ps, self.po = root[:ns].copy(), root[ns:].copy()      # incumbent correctness: search / other
        self.cols = [self.ps.astype(np.float64)]                  # scored configs on the search set (trace)
        self.best = self.ps.mean(); self.hist = {}                # hist[r] = (K, trace snapshot size, incumbent search acc, incumbent other-set correctness mean parts)
        self.po_mean_parts = None

    def round(self):
        rng, B, ps = self.rng, self.B, self.ps; ns = len(ps)
        wrong = ~ps; a = (ps.sum() + self.po.sum()) / (len(ps) + len(self.po)); nu = self.psi * a / max(1 - a, 1e-6)
        att = wrong[None, :] & (rng.random((B, ns)) < self.phi)
        gen = att & (rng.random((B, ns)) < self.rho)               # genuine (type-level) fixes, subset of attended
        brk = ps[None, :] & (rng.random((B, ns)) < self.psi)
        acc = wrong[None, :] & (rng.random((B, ns)) < nu)
        cnt = np.stack([np.bincount(self.ts[gen[b]], minlength=args.types) for b in range(B)])   # genuine fixes per child and type
        child = (ps[None, :] & ~brk) | (wrong[None, :] & (att | acc))
        sc = child.mean(1)
        self.cols.extend(child[b].astype(np.float64) for b in range(B))
        j = argmax_tb(sc, rng)
        if sc[j] > self.ps.mean() + 1e-12:                         # accept: realise the child on the other (fresh) questions
            po = self.po; no = len(po)
            brk_o = po & (rng.random(no) < self.psi)
            acc_o = ~po & (rng.random(no) < nu)
            nw = np.bincount(self.to[~po], minlength=args.types)
            rate = np.minimum(1.0, cnt[j] * (no / ns) / np.maximum(nw, 1))      # parity: a genuine fix repairs, in expectation, m_o/n_s wrong other questions of its type
            tf_o = ~po & (rng.random(no) < rate[self.to])
            self.po = (po & ~brk_o) | (~po & (acc_o | tf_o)); self.ps = child[j]


def run_world(args_):
    n, phi, rho, psi, rep, seedseq = args_
    rng = np.random.default_rng(seedseq)
    m, NT = args.m, args.types
    b = rng.normal(size=n + m)
    p = args.g + (1 - args.g) / (1 + np.exp(-args.a * (args.theta0 - b)))
    root = rng.random(n + m) < p
    types = np.minimum((norm.cdf(b) * NT).astype(int), NT - 1)
    # main climb (search on all of S) and the R2 climb (search on the first half of a random permutation of S; the other half joins the 'other' set)
    perm = rng.permutation(n); order = np.concatenate([perm, np.arange(n, n + m)])
    root_o, types_o = root[order], types[order]
    main = Climb(root, types, n, rng, phi, rho, psi, args.B)
    h = n // 2
    r2 = Climb(root_o, types_o, h, rng, phi, rho, psi, args.B)          # first h of perm = Sa; the rest of perm (Sb) and the fresh questions = other
    rows = []
    r = 0
    # selection-only control (rs): K - 1 = B * r independent children of the ROOT (exchangeable noise only), best by search accuracy; K = 1 + B * r like the chain
    a0 = root.mean(); nu0 = psi * a0 / max(1 - a0, 1e-6); nb = args.B * args.R
    rs_brk = root[None, :n] & (rng.random((nb, n)) < psi); rs_acc = ~root[None, :n] & (rng.random((nb, n)) < nu0)
    rs_child = (root[None, :n] & ~rs_brk) | rs_acc
    rs_sc = np.concatenate([[root[:n].mean()], rs_child.mean(1)])
    for target in CKPT:
        while r < target:
            main.round(); r2.round(); r += 1
        Y = np.stack(main.cols, 1); K = Y.shape[1]
        j = int(np.argmax(Y.mean(0))); ns_ = Y.shape[0]       # first maximum = the incumbent (children replace it only if strictly better)
        fresh = float(main.po.mean()); rep0 = float(main.ps.mean()); assert abs(Y[:, j].mean() - rep0) < 1e-9
        base = dict(n=n, phi=phi, rho=rho, psi=psi, rep=rep, proc="chain", rounds=target, K=K, reported=rep0, fresh=fresh, delta=rep0 - fresh)
        ob, _ = est_ob(Y, rng, B=100); eb = est_eb(Y, j)
        m0 = Y[:, j].mean(); sd = max(Y[:, j].std(ddof=1), 1e-6) / np.sqrt(ns_); c = norm.ppf(1 - 0.025 / K)
        for name, est, lo, hi in [("R0", m0, *wald(m0, ns_)), ("R4a_optboot", ob, *wald(ob, ns_)), ("R4b_eb", eb, *wald(eb, ns_)), ("R4d_bonferroni", m0, m0 - c * sd, m0 + c * sd)]:
            rows.append(dict(base, protocol=name, est=est, lo=lo, hi=hi, target=fresh))
        if phi == 0.0:
            kk = args.B * target; jr = int(np.argmax(rs_sc[: 1 + kk]))          # first maximum; 0 = the root itself
            if jr == 0: fr = float(root[n:].mean())
            else:
                ro = root[n:]; fr = float(((ro & ~(rng.random(m) < psi)) | (~ro & (rng.random(m) < nu0))).mean())
            rows.append(dict(base, proc="rs", K=1 + kk, protocol="R0", est=float(rs_sc[jr]), lo=np.nan, hi=np.nan, target=fr, reported=float(rs_sc[jr]), fresh=fr, delta=float(rs_sc[jr]) - fr))
        # R2: incumbent of the half-search, evaluated on Sb (other[: n - h]) and on the fresh questions (other[n - h:])
        pb = r2.po[: n - h].mean(); fr2 = float(r2.po[n - h:].mean()); lo, hi = wald(pb, n - h)
        rows.append(dict(base, protocol="R2", est=float(pb), lo=lo, hi=hi, target=fr2))
    return rows


if __name__ == "__main__":
    from multiprocessing import Pool as MP
    psis = [float(x) for x in args.psis.split(",")]; nss = [int(x) for x in args.ns.split(",")]
    cells = [(n, 0.0, 0.0, ps) for ps in psis for n in nss]
    cells += [(n, float(f), float(r), ps) for ps in psis for n in nss for f in args.phis.split(",") for r in args.rhos.split(",")]
    cell_ss = np.random.SeedSequence(args.seed).spawn(len(cells))
    jobs = []
    for ci, (n, phi, rho, psi) in enumerate(cells):
        kids = cell_ss[ci].spawn(args.reps)
        jobs += [(n, phi, rho, psi, r, kids[r]) for r in range(args.reps)]
    t0 = time.time(); out = []
    with MP(args.procs) as pool:
        for i, rr in enumerate(pool.imap_unordered(run_world, jobs, chunksize=4)):
            out += rr
            if i % 2000 == 0: print(f"HUTIAN_PROGRESS {i}/{len(jobs)} worlds {time.time()-t0:.0f}s", flush=True)
    df = pd.DataFrame(out)
    for c in ["n", "rounds", "K", "rep"]: df[c] = df[c].astype(int)
    for c in ["reported", "fresh", "delta", "est", "lo", "hi", "target"]: df[c] = df[c].astype("float32")
    df.to_parquet(args.out); print("rows", len(df), f"{time.time()-t0:.0f}s")
