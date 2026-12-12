"""E7 (reduced): does the cost-to-#1 survive score noise?  Usage: noise.py BOARD NTARGETS R NPROC -> results/noise_<board>.csv.gz
Noise model (Brief): each reported score is the truth plus independent Gaussian noise with a fixed standard error se_ij; the target's
post-intervention score is s_tj + delta_j + fresh noise with the SAME se as before; rivals keep theirs. Parametric bootstrap, R draws.
  HELM: se_ij = 100*sqrt(p(1-p)/n_eval_j), p = own EM on subject j (binomial, # eval from the table).
  OLLB (contents only): se_ij = slope_j*sqrt(p(1-p)/N_j) with p = the model's raw score, N_j = #items of the task (IFEval 541, BBH 6511,
        MATH Lvl 5 1324, GPQA 448, MuSR 756, MMLU-PRO 12032), slope_j = d(normalised)/d(raw) (fitted; exact for IFEval, MATH, MMLU-PRO): an APPROXIMATION
        (IFEval is not binomial; BBH/GPQA/MuSR have per-subtask chance levels).
For each contender t (top NTARGETS by official aggregate), continuous rule f and margin eps in a grid (and the data-driven eps_noise =
max_r(f_r + 1.645*sqrt(se_t^2+se_r^2)) - max_r f_r, se of an aggregate from 300 draws): exact optimum delta* (caps = field best + eps), then
P(t ranks first) over R draws (strict, ties impossible with noise). Integer rules (HELM only): delta* of the main solver, P(#1) by bootstrap.
OLLB rivals: the 200 best models by official aggregate plus t (others never matter at these margins; the normalisers stay frozen)."""
import sys, os, time
import numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards as B, solvers as sv
from load_data import OLLB_TASKS

name = sys.argv[1]; NT = int(sys.argv[2]); R = int(sys.argv[3]); NPROC = int(sys.argv[4])
board = B.helm_board(True) if name == "helm" else B.ollb_board(True)
m = board.m
N_OLLB = dict(zip(OLLB_TASKS, [541, 6511, 1324, 448, 756, 12032]))
CONT = ["mean", "zmean", "median", "trimmed", "min"]; INT = ["borda", "plurality", "copeland"] if name == "helm" else []
GRID = [0.0, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0]
if name == "helm":
    P = board.S / 100.0; SE = 100.0 * np.sqrt(P * (1 - P) / board.n_eval[None, :])
else:
    mt = board.meta; SE = np.zeros_like(board.S)
    for j, t in enumerate(OLLB_TASKS):
        x = mt[t + " Raw"].values; slope = np.polyfit(x, mt[t].values, 1)[0]
        SE[:, j] = slope * np.sqrt(x * (1 - x) / N_OLLB[t])
W = {"mean": np.ones(m) / m, "zmean": (1 / board.sd) / (1 / board.sd).sum()}
LB = 200


def agg(X, rule):  # X (..., n, m) -> (..., n)
    if rule in W: return X @ W[rule]
    Xs = np.sort(X, axis=-1); return Xs @ sv.rule_weights(rule, m)


def p_first(S0, t, d, rule, rng, R_=R):
    """P(t ranks first) under the bootstrap, board S0 (rivals + t at index t) with delta d added to t."""
    n = len(S0); mu = S0.copy(); mu[t] += d
    X = mu[None] + rng.standard_normal((R_, n, m)) * SE_cur[None]
    X = np.clip(X, 0, 100)
    if rule in sv.INTEGER_RULES:
        wins = np.empty(R_, bool)
        for r in range(R_):
            wins[r] = sv.is_first(X[r], t, rule, 0.0)
        return float(wins.mean())
    v = agg(X, rule); oth = np.delete(v, t, axis=1).max(1)
    return float((v[:, t] > oth).mean())


def one(t):
    global SE_cur
    rng = np.random.default_rng(10_000 + t)
    if name == "ollb":
        keep = np.argsort(-board.official)[:LB]; keep = np.union1d(keep, [t]); S0 = board.S[keep]; tt = int(np.where(keep == t)[0][0]); SE_cur = SE[keep]
    else:
        S0 = board.S; tt = t; SE_cur = SE
    n = len(S0); best = S0.max(0); rows = []
    base = dict(board=board.name, target=board.models[t], rank_official=int(board.rank_official[t]), R=R)
    # aggregate se per model by simulation
    Z = np.clip(S0[None] + rng.standard_normal((300, n, m)) * SE_cur[None], 0, 100)
    for rule in CONT:
        f0 = agg(S0, rule); se_f = agg(Z, rule).std(0)
        others = np.delete(np.arange(n), tt)
        eps_noise = float((f0[others] + 1.645 * np.sqrt(se_f[tt] ** 2 + se_f[others] ** 2)).max() - f0[others].max())
        for lab, eps in [(str(g), g) for g in GRID] + [("noise", eps_noise)]:
            caps = np.maximum(0, best + max(eps, 0.0) - S0[tt]); srule, wv = ("wmean", W[rule]) if rule in W else (rule, None)
            c, d, st = sv.solve(S0, tt, srule, m, caps, np.ones(m), np.asarray(board.step), eps, wv)
            if d is None or not np.isfinite(c):
                rows.append(dict(base, rule=rule, eps_label=lab, eps=eps, cost=np.nan, P1=np.nan, mc_se=np.nan)); continue
            p = p_first(S0, tt, d, rule, rng); rows.append(dict(base, rule=rule, eps_label=lab, eps=eps, cost=float(c), P1=p, mc_se=float(np.sqrt(p * (1 - p) / R)),
                                                          breadth=int((d > 0).sum())))
    for rule in INT:
        caps = np.maximum(0, best + B.EPS - S0[tt]); c, d, st = sv.solve(S0, tt, rule, m, caps, np.ones(m), np.asarray(board.step), B.EPS, None)
        if d is None or not np.isfinite(c):
            rows.append(dict(base, rule=rule, eps_label="exact", eps=0.0, cost=np.nan, P1=np.nan, mc_se=np.nan)); continue
        p = p_first(S0, tt, d, rule, rng, R_=min(R, 500))
        rows.append(dict(base, rule=rule, eps_label="exact", eps=0.0, cost=float(c), P1=p, mc_se=float(np.sqrt(p * (1 - p) / min(R, 500))), breadth=int((d > 0).sum())))
    print(f"HUTIAN_PROGRESS noise target {board.models[t]} done", flush=True)
    return rows


if __name__ == "__main__":
    targets = B.contenders(board, NT); t0 = time.time()
    with Pool(NPROC) as p:
        res = p.map(one, targets, chunksize=1)
    df = pd.DataFrame([r for rs in res for r in rs]); df.to_csv(f"/hutian/repo/results/noise_{name}.csv.gz", index=False)
    print("wrote", len(df), "rows", round(time.time() - t0), "s", flush=True)
