"""Cost of selection (seconds) per selector on one history (the headline temporal split's history of each board), single thread.
'history refit' = what every history-based selector needs first: transform, cross-validated rank, factor-model EM fit, completed history and its covariance.
Each selector then orders kmax = min(30, N-2) benchmarks (k-medoids is run once per k on the grid).  Median of 3 repeats.   Output results/tables/selection_cost.csv
python3 src/time_selectors.py
"""
import os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards, protocol as P
from bsp import *

BOARDS = {"mteb_eng": lambda: boards.mteb_board("eng"), "mteb_wide": lambda: boards.mteb_board("wide"),
          "olb_head6": lambda: boards.olb_board("head6"), "olb_all62": lambda: boards.olb_board("all62")}


def timeit(f, rep=3):
    ts = []
    for _ in range(rep):
        t = time.perf_counter(); out = f(); ts.append(time.perf_counter() - t)
    return float(np.median(ts)), out


rows = []
for name, mk in BOARDS.items():
    B = mk()
    N = B.N
    (test, hist), = P.make_splits(B, "temporal", max_test=300)
    if len(hist) > 2000:
        hist = np.sort(np.random.default_rng(0).choice(hist, 2000, replace=False))
    Xh = B.X[hist]
    kmax = min(30, N - 2)
    ks = [k for k in [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 25, 30] if k <= N - 2]
    rng = np.random.default_rng(0)
    t_tf, tf = timeit(lambda: Transform("z").fit(Xh), 1)
    Zh = tf.forward(Xh)
    sub = Zh if len(Zh) <= 1500 else Zh[rng.choice(len(Zh), 1500, replace=False)]
    t_rank, (r, _) = timeit(lambda: choose_rank(sub, kappa=1.0, seed=0, reps=1), 1)
    t_fa, fa = timeit(lambda: FA(r, kappa=1.0, seed=0).fit(Zh), 1)
    def prep():
        Zc = complete_history(Zh, fa); return Zc, np.cov(Zc.T), np.corrcoef(Zc.T)
    t_prep, (Zc, Sigma, Corr) = timeit(prep, 1)
    cand = list(range(N))
    cov = (~np.isnan(Xh)).sum(0)
    nat_sd = tf.nat_sd
    base = dict(board=name, N=N, M=len(hist), kmax=kmax, rank=r)
    rows.append(dict(base, step="history_refit", seconds=t_tf + t_rank + t_fa + t_prep, note="transform + CV rank + EM fit + completion/covariance"))
    rows.append(dict(base, step="  of which CV rank", seconds=t_rank, note=""))
    rows.append(dict(base, step="  of which EM fit", seconds=t_fa, note=""))
    sel = {
        "random": lambda: list(rng.permutation(cand)[:kmax]),
        "most_observed": lambda: sel_most_observed(cov, cand, kmax, rng),
        "high_var": lambda: sel_high_variance(nat_sd, cand, kmax),
        "kmedoids": lambda: [sel_kmedoids(Corr, cand, k, rng) for k in ks],
        "pivqr": lambda: sel_pivqr(Zc, cand, kmax),
        "leverage": lambda: sel_leverage(Zc, cand, kmax, r),
        "greedy_reg": lambda: sel_greedy_regression(Sigma, cand, kmax),
        "D": lambda: greedy_D(fa, cand, kmax),
        "A": lambda: greedy_A(fa, cand, kmax),
        "Aout": lambda: greedy_Aout(fa, cand, kmax),
        "wrapK": lambda: greedy_wrap(Zc, cand, kmax, seed=0),
    }
    for nm, f in sel.items():
        t, _ = timeit(f, 3 if nm != "wrapK" else 1)
        rows.append(dict(base, step=nm, seconds=t, note="selection given the refit history" + (" (k-medoids: one run per k)" if nm == "kmedoids" else "")))
    print(name, "done", flush=True)
pd.DataFrame(rows).to_csv("results/tables/selection_cost.csv", index=False)
print(pd.DataFrame(rows).pivot(index="step", columns="board", values="seconds").round(3))
