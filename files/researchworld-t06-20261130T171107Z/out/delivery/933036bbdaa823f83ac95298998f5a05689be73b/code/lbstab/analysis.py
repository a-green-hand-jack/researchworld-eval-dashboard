"""Per-leaderboard analysis: worst-case k* arms, noise arms, controls.  One call = one leaderboard (a replicate)."""
import time
import numpy as np
from scipy.special import ndtr
from . import bt, search


def boot_betas(ds, B, level, rng, beta0):
    """B bootstrap refits; level 'vote' or 'cluster' (resample clusters, i.e. prompts/questions, with replacement)."""
    out = np.empty((B, ds.design.p))
    if level == "vote":
        for i in range(B):
            w = rng.multinomial(ds.n, np.full(ds.n, 1.0 / ds.n)).astype(float)
            out[i] = bt.fit(ds.design, ds.counts(w), beta0)[0]
    else:
        G = int(ds.cluster.max()) + 1
        for i in range(B):
            wc = rng.multinomial(G, np.full(G, 1.0 / G)).astype(float)
            out[i] = bt.fit(ds.design, ds.counts(wc[ds.cluster]), beta0)[0]
    return out


def random_removal_flip(ds, t, k, rng, ndraw=100, beta0=None):
    """Fraction of draws, removing k votes uniformly at random, in which the top-1 identity changes."""
    flips = 0
    for _ in range(ndraw):
        keep = np.ones(ds.n)
        keep[rng.choice(ds.n, size=min(k, ds.n - 1), replace=False)] = 0
        b = bt.fit(ds.design, ds.counts(keep), beta0)[0]
        flips += int(np.argmax(b[:ds.design.m]) != t)
    return flips / ndraw


def rigging(ds, cnt, t, c, rng, kmax=None):
    """Rigging-style baseline: insert votes in which c beats opponents drawn like the existing battles of c
    (target-only).  Returns the smallest prefix length that makes c overtake t (bisection on prefix)."""
    d = ds.design
    cells = np.where(np.abs(d.X[:, c]) > 0)[0]
    w = cnt[cells].sum(1).astype(float)
    if w.sum() == 0:
        return None
    win_idx = np.where(d.X[cells, c] > 0, 2, 0)
    kmax = kmax or int(cnt.sum())
    seq = rng.choice(len(cells), size=kmax, p=w / w.sum())
    b0, _ = bt.fit(d, cnt)

    def flipped(L):
        cc = cnt.copy()
        np.add.at(cc, (cells[seq[:L]], win_idx[seq[:L]]), 1)
        b = bt.fit(d, cc, b0)[0]
        return b[c] > b[t] + search.EPS
    if not flipped(kmax):
        return None
    lo, hi = 0, kmax
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if flipped(mid):
            hi = mid
        else:
            lo = mid
    return hi


def split_half(ds, seed, S=100):
    """Split-half calibration free of the winner's curse.  Clusters are split at random into halves A and B; the
    pair (top-1, top-2 of half A) is selected on A and the question 'is the order reversed on B' is asked on the
    independent half B.  With a flat prior on the true gap, Delta_B ~ N(Delta_A, 1/I_A + 1/I_B), so the predicted
    flip probability is Phi(-z_pred), z_pred = Delta_A / sqrt(1/I_A + 1/I_B)  (model-based SEs).  One row per split."""
    rng = np.random.default_rng(seed + 7)
    d = ds.design
    G = int(ds.cluster.max()) + 1
    rows = []
    for s_ in range(S):
        half = rng.integers(0, 2, G)
        wA = (half == 0)[ds.cluster].astype(float)
        wB = 1.0 - wA
        bA, HA = bt.fit(d, ds.counts(wA))
        o = np.argsort(-bA[:d.m])
        i, j = o[0], o[1]
        dA, vA, IA, zA = bt.delta_info(d, bA, HA, i, j)
        bB, HB = bt.fit(d, ds.counts(wB))
        dB, vB, IB, zB = bt.delta_info(d, bB, HB, i, j)
        rows.append(dict(split=s_, delta_A=dA, I_A=IA, I_B=IB, z_A=zA, z_pred=dA / np.sqrt(1 / IA + 1 / IB),
                         flip_B=int(dB < 0), top_A=ds.items[i], second_A=ds.items[j]))
    return rows


ARMS = ("RM", "RM_C", "FL", "FL_C", "INS")


def analyze(ds, seed, n_boot=200, ranks=6, extra_pred=3, ls_fits=600, n_rig=5, n_rand=100, arms=ARMS, ls=True, unit_arm=False):
    """Returns (rows_search, rows_pairs, row_board)."""
    rng = np.random.default_rng(seed)
    d = ds.design
    m = d.m
    cnt = ds.counts()
    beta, H = bt.fit(d, cnt)
    order = np.argsort(-beta[:m])
    t = order[0]
    rank_of = np.empty(m, int); rank_of[order] = np.arange(1, m + 1)
    Hinv = np.linalg.inv(H)
    sd_cl = None
    t0 = time.time()
    # ---- challengers: ranks 2..ranks plus the extra_pred smallest first-order predictions elsewhere
    pred = {}
    ops_rm = search.Ops(d, cnt, "RM")
    for c in order[1:]:
        pred[c] = search.predicted_k(d, cnt, t, c, "RM", beta, H, ops_rm)
    chal = list(order[1:ranks])
    rest = sorted((c for c in order[ranks:]), key=lambda c: pred[c])[:extra_pred]
    chal += rest
    rows = []
    best, best_c = {}, {}
    for c in chal:
        delta, var, I, z = bt.delta_info(d, beta, H, t, c)
        for arm in arms:
            ops = ops_rm if arm == "RM" else search.Ops(d, cnt, arm, c, t)
            g = search.greedy(d, cnt, t, c, arm, ops=ops, beta0=beta)
            rows.append(dict(arm=arm, challenger=ds.items[c], rank=int(rank_of[c]), delta=delta, I=I, z=z,
                             k_greedy=g.k if g else np.nan, k_ls=np.nan, pred=pred.get(c, np.nan), _g=g, _c=c))
    # local search on the argmin challenger per arm
    for arm in (arms if ls else ()):
        cand = [r for r in rows if r["arm"] == arm and not np.isnan(r["k_greedy"])]
        if not cand:
            continue
        r = min(cand, key=lambda r: r["k_greedy"])
        ops = ops_rm if arm == "RM" else search.Ops(d, cnt, arm, r["_c"], t)
        l = search.local_search(d, cnt, t, r["_c"], arm, r["_g"], ops=ops, max_fits=ls_fits)
        r["k_ls"] = l.k
        best[arm] = r
        best_c[arm] = r["_c"]
    for arm in arms:
        if arm not in best:
            cand = [r for r in rows if r["arm"] == arm and not np.isnan(r["k_greedy"])]
            if cand:
                r = min(cand, key=lambda r: r["k_greedy"]); best[arm] = r; best_c[arm] = r["_c"]
    # cluster-level removal (unit = prompt / question) for the vote-level F1-min challenger and the rank-2 challenger
    ucl = int(ds.cluster.max()) + 1
    if unit_arm and "RM" in best:
        cu = {best["RM"]["_c"], order[1]}
        urows = []
        for c in cu:
            res = search.greedy_units(ds, t, c, beta0=beta)
            delta, var, I, z = bt.delta_info(d, beta, H, t, c)
            kk = res[0] if res else np.nan
            urows.append(dict(arm="RMU", challenger=ds.items[c], rank=int(rank_of[c]), delta=delta, I=I, z=z, k_greedy=kk, k_ls=np.nan,
                              votes_removed=res[1] if res else np.nan, pred=np.nan, _g=None, _c=c))
        okr = [r for r in urows if not np.isnan(r["k_greedy"])]
        if okr:
            best["RMU"] = min(okr, key=lambda r: r["k_greedy"]); best_c["RMU"] = best["RMU"]["_c"]
        rows += urows
    n = ds.n
    for r in rows:
        r["k_best"] = np.nanmin([r["k_greedy"], r["k_ls"]]) if not (np.isnan(r["k_greedy"]) and np.isnan(r["k_ls"])) else np.nan
        r["c_const"] = r["k_best"] / (r["z"] * np.sqrt(r["I"])) if r["z"] > 0 else np.nan
        r["is_f1_min"] = (r["arm"] in best and best[r["arm"]] is r)
        r["n"] = n
        del r["_g"], r["_c"]
    # ---- noise arms on pairs among the top `ranks` items
    top = order[:ranks]
    prow = []
    bv = bc = None
    if n_boot > 0:
        bv = boot_betas(ds, n_boot, "vote", rng, beta)
        same = int(ds.cluster.max()) + 1 == ds.n
        bc = bv if same else boot_betas(ds, n_boot, "cluster", rng, beta)
        for ii in range(len(top)):
            for jj in range(ii + 1, len(top)):
                i, j = top[ii], top[jj]
                delta, var, I, z = bt.delta_info(d, beta, H, i, j)
                dv = bv[:, i] - bv[:, j]; dc = bc[:, i] - bc[:, j]
                prow.append(dict(rank_hi=ii + 1, rank_lo=jj + 1, delta=delta, I=I, z_model=z,
                                 se_model=1 / np.sqrt(I), se_vote=float(dv.std(ddof=1)), se_cluster=float(dc.std(ddof=1)),
                                 p_flip_vote=float((dv < 0).mean()), p_flip_cluster=float((dc < 0).mean()),
                                 p_model=float(ndtr(-z)), n=n))
    # ---- board-level: top-1 stability, CI baseline, random-removal control, rigging baseline
    board = dict(m=m, n=n, n_clusters=int(len(np.unique(ds.cluster))), top=ds.items[t])
    for r_ in range(1, min(ranks, m)):
        board[f"zgap{r_}"] = bt.delta_info(d, beta, H, order[r_ - 1], order[r_])[3]
    if bv is not None:
        lo = np.percentile(bv[:, :m], 2.5, axis=0); hi = np.percentile(bv[:, :m], 97.5, axis=0)
        board.update(top1_change_vote=float((np.argmax(bv[:, :m], 1) != t).mean()), top1_change_cluster=float((np.argmax(bc[:, :m], 1) != t).mean()),
                     ci_tie_with_rank2=bool(hi[order[1]] >= lo[t]), ci_overlap_count=int(sum(hi[c] >= lo[t] for c in order[1:])))
    if n_rand > 0 and "RM" in best and not np.isnan(best["RM"]["k_best"]):
        kr = int(best["RM"]["k_best"])
        board["rand_rm_flip_at_k"] = random_removal_flip(ds, t, kr, rng, n_rand, beta)
        board["rand_rm_flip_at_10k"] = random_removal_flip(ds, t, 10 * kr, rng, n_rand, beta) if 10 * kr < n // 2 else np.nan
    if n_rig > 0 and "INS" in best:
        ks = [rigging(ds, cnt, t, best_c["INS"], rng) for _ in range(n_rig)]
        ks = [k for k in ks if k is not None]
        board["k_rigging_mean"] = float(np.mean(ks)) if ks else np.nan
        board["k_ins_best"] = best["INS"]["k_best"]
    board["seconds"] = time.time() - t0
    return rows, prow, board


def extra_facts(ds, seed, n_boot=100, arms=("RM", "FL", "INS"), ranks=6):
    """F2 (top-5 membership), F3 for adjacent pairs at ranks (r, r+1), r = 2..5, and F4 (rank agreement with the full-data
    ranking) on one leaderboard.  Search rows: greedy + exact refit only (upper bounds).  F2 row per arm = min over the
    9 (insider, outsider) pairs insider in ranks 3..5, outsider in ranks 6..8 (the set of the top 5 changes iff some outsider
    overtakes some insider; the other pairs are not searched).  Board row: Kendall tau between the full-data ranking and the ranking
    of each vote-bootstrap / cluster-bootstrap refit, and the probability that the top-5 set changes."""
    from scipy.stats import kendalltau
    rng = np.random.default_rng(seed + 5)
    d = ds.design; m = d.m
    cnt = ds.counts()
    beta, H = bt.fit(d, cnt)
    order = np.argsort(-beta[:m])
    rows = []

    def one(t, c, arm):
        delta, var, I, z = bt.delta_info(d, beta, H, t, c)
        g = search.greedy(d, cnt, t, c, arm, beta0=beta)
        return dict(arm=arm, top_item=ds.items[t], challenger=ds.items[c], rank_t=int(np.where(order == t)[0][0]) + 1, rank_c=int(np.where(order == c)[0][0]) + 1,
                    delta=delta, I=I, z=z, k_greedy=g.k if g else np.nan, n=ds.n)
    for r in range(2, ranks):
        t, c = order[r - 1], order[r]
        for arm in arms:
            rows.append(dict(fact="F3", pair_mode="adjacent", pair_rank=r, **one(t, c, arm)))
    ins = order[2:5]; out = order[5:8]
    for arm in (arms if m >= 10 else ()):   # top-5 of fewer than 10 items is not a boundary question
        cand = [one(t, c, arm) for t in ins for c in out if t != c]
        ok = [x for x in cand if x["k_greedy"] == x["k_greedy"]]
        if ok:
            rows.append(dict(fact="F2", pair_mode="min_over_boundary_pairs(top5)", pair_rank=5, **min(ok, key=lambda x: x["k_greedy"])))
    board = dict(m=m, n=ds.n)
    for lvl in ("vote", "cluster"):
        bs = boot_betas(ds, n_boot, lvl, rng, beta)[:, :m]
        taus = np.array([kendalltau(beta[:m], b)[0] for b in bs])
        top5 = set(order[:5].tolist())
        ch = np.mean([set(np.argsort(-b)[:5].tolist()) != top5 for b in bs])
        board.update({f"tau_mean_{lvl}": float(taus.mean()), f"tau_q05_{lvl}": float(np.percentile(taus, 5)), f"top5_set_change_{lvl}": float(ch)})
    return rows, board
