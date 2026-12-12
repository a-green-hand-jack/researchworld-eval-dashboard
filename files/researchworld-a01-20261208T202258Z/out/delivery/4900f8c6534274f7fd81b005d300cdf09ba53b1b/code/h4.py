"""E4 (Brief rev. 4): H4a target-level and H4b sub-board-level predictors of cost / cross-rule disagreement.
Usage:  h4.py a BOARD NTARGETS NPROC     -> results/h4a_<board>.csv.gz (per target) + results/h4a_<board>.json
        h4.py b BOARD NDRAW NPROC        -> results/h4b_<board>.csv.gz (per sub-board) + results/h4b_<board>.json
BOARD in {helm, ollb}. Setting everywhere: dedup board, cap B (field best + eps), eps = 0.1, raw points, breadth unrestricted,
the eight main rules. Outcomes: log(cost+0.1) per rule and D_t = log((max+0.1)/(min+0.1)) over the rules (targets feasible under all rules only)."""
import sys, os, json, time, re
import numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards as B, solvers as sv

RULES = ["mean", "zmean", "median", "trimmed", "min", "borda", "plurality", "copeland"]
FLOOR = 0.1
sv.TL = 15.0  # per-MILP limit here (the headline cap-B solves take < 4 s)


class Sub:  # minimal board
    pass


def mk(S, step, official=None):
    b = Sub(); b.S = S; b.n, b.m = S.shape; b.sd = S.std(0); b.best = S.max(0); b.step = step
    b.official = S.mean(1) if official is None else official
    return b


def rule_costs(b, t):
    caps = np.maximum(0, b.best + B.EPS - b.S[t]); a = np.ones(b.m); out = {}
    W = {"mean": np.ones(b.m) / b.m, "zmean": (1 / b.sd) / (1 / b.sd).sum()}
    for r in RULES:
        srule, wv = ("wmean", W[r]) if r in W else (r, None)
        c, d, st = sv.solve(b.S, t, srule, b.m, caps, a, b.step, B.EPS, wv)
        out[r] = c if (np.isfinite(c) and st in (0,)) else np.nan
    return out


def factor_model(S):
    z = (S - S.mean(0)) / S.std(0)
    u, s, vt = np.linalg.svd(z, full_matrices=False)
    v = vt[0]; f = z @ v
    if np.corrcoef(f, S.mean(1))[0, 1] < 0:
        v, f = -v, -f
    resid = z - np.outer(f, v)
    return float(s[0] ** 2 / (s ** 2).sum()), f / f.std(), np.linalg.norm(resid, axis=1)


def density(S, sd, t, w):
    return float(np.mean([(np.abs(S[:, j] - S[t, j]) <= w * sd[j]).sum() - 1 for j in range(S.shape[1])]) / (len(S) - 1))


def group_of(name, board):
    if board == "ollb":
        return name.split("/")[0] if "/" in name else name
    return re.sub(r"[^a-z]", "", name.split()[0].lower())


# ----------------------------------------------------------------- H4a
def get_board(name):
    return B.helm_board(True) if name == "helm" else B.ollb_board(True)


def one_a(args):
    name, t = args
    b = get_board.cache
    row = dict(target=b.models[t], rank_official=int(b.rank_official[t]), group=group_of(b.models[t], name))
    for r, c in rule_costs(b, t).items():
        row["cost_" + r] = c
    row["gap"] = float(b.official.max() - b.official[t])
    row["fgap"] = float(get_board.F[b.official.argmax()] - get_board.F[t]); row["resid"] = float(get_board.R[t])
    row["dens25"] = density(b.S, b.sd, t, 0.25); row["dens50"] = density(b.S, b.sd, t, 0.5)
    return row


def init_a(name):
    b = get_board(name); get_board.cache = b
    get_board.rho1, get_board.F, get_board.R = factor_model(b.S)


def run_a(name, NT, NPROC):
    init_a(name); b = get_board.cache
    rng = np.random.default_rng(0)
    cand = np.arange(b.n)[b.rank_official > 0]  # the leader (gap 0) has no log-gap
    if name == "ollb":  # exact Borda/Copeland at n=2561 cost 10-25 s per solve and time out beyond ~rank 300: sample the 150 best only
        cand = cand[b.rank_official[cand] <= 150]
    idx = cand if len(cand) <= NT else np.sort(rng.choice(cand, NT, replace=False))
    t0 = time.time()
    with Pool(NPROC, initializer=init_a, initargs=(name,)) as p:
        rows = p.map(one_a, [(name, int(t)) for t in idx], chunksize=4)
    df = pd.DataFrame(rows); df["board"] = b.name; df["rho1_board"] = get_board.rho1
    df.to_csv(f"/hutian/repo/results/h4a_{name}.csv.gz", index=False)
    print("h4a", name, len(df), "targets", round(time.time() - t0), "s", flush=True)


# ----------------------------------------------------------------- H4b
def one_b(args):
    name, seed, mp, npr, pool = args
    b = get_board.cache; rng = np.random.default_rng(seed)
    tasks = rng.choice(pool, mp, replace=False) if mp is not None else np.arange(b.m)
    models = np.sort(rng.choice(b.n, npr, replace=False))
    S = b.S[np.ix_(models, tasks)]; step = np.asarray(b.step)[tasks]
    sb = mk(S, step); rho1, F, R = factor_model(S)
    order = np.argsort(-sb.official, kind="stable"); cont = order[:20]
    Ds = []; dens = []
    for t in cont[1:]:  # contenders except the sub-board's leader
        c = rule_costs(sb, t); v = np.array([c[r] for r in RULES])
        if np.isnan(v).any():
            continue
        Ds.append(np.log((v.max() + FLOOR) / (v.min() + FLOOR))); dens.append(density(S, sb.sd, t, 0.25))
    return dict(seed=seed, m_sub=len(tasks), n_sub=npr, pool=-1 if pool is None else int(pool[0] < 0), rho1=rho1,
                D=float(np.median(Ds)) if Ds else np.nan, n_ok=len(Ds), dens=float(np.mean(dens)) if dens else np.nan,
                tasks=",".join(map(str, tasks)))


def run_b(name, ND, NPROC):
    init_a(name); b = get_board.cache; rng = np.random.default_rng(1)
    jobs = []
    if name == "helm":  # two disjoint task pools (held-out task sets for blocked CV); m' in {6,12,24}; n' in {30,50}
        perm = rng.permutation(b.m); pools = [np.sort(perm[: b.m // 2]), np.sort(perm[b.m // 2:])]
        for i in range(ND):
            pl = i % 2; mp = [6, 12, 24][(i // 2) % 3]; npr = [30, 50][(i // 6) % 2]
            jobs.append((name, 1000 + i, mp, npr, pools[pl] if pl == 0 else pools[pl]))
        blocks = [i % 2 for i in range(ND)]
    else:  # OLLB has m = 6 columns only (OLLB-fine not built): random model subsets, all six tasks
        for i in range(ND):
            jobs.append((name, 1000 + i, None, [100, 200, 400, 800][i % 4], None))
        blocks = [0] * ND
    t0 = time.time()
    with Pool(NPROC, initializer=init_a, initargs=(name,)) as p:
        rows = p.map(one_b, jobs, chunksize=1)
    df = pd.DataFrame(rows); df["block"] = blocks; df["board"] = b.name
    df.to_csv(f"/hutian/repo/results/h4b_{name}.csv.gz", index=False)
    print("h4b", name, len(df), "sub-boards", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    mode, name, N, NP = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    (run_a if mode == "a" else run_b)(name, N, NP)
