"""E2/E3/E6: cost-to-#1 frontiers for the contender set. Usage: run_main.py BOARD VARIANT [K] [NPROC]
BOARD in {helm, ollb, ollbraw}; VARIANT in {dedup, nodedup}. Writes results/raw/<board>_<variant>_K<K>.csv.gz
One row per (target, rule, currency, cap family, k)."""
import sys, os, time, itertools
import numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards as B, solvers as sv

board_name, variant = sys.argv[1], sys.argv[2]
K = int(sys.argv[3]) if len(sys.argv) > 3 else 20
NPROC = int(sys.argv[4]) if len(sys.argv) > 4 else 4
dedup = variant == "dedup"
board = B.helm_board(dedup) if board_name == "helm" else B.ollb_board(dedup, raw=(board_name == "ollbraw"))
m = board.m
RULES = ["mean", "zmean", "median", "trimmed", "min", "borda", "plurality", "copeland"] + (["micro"] if board_name == "helm" else [])
WEIGHTS = {"mean": np.ones(m) / m, "zmean": (1 / board.sd) / (1 / board.sd).sum()}
if board_name == "helm":
    WEIGHTS["micro"] = board.n_eval / board.n_eval.sum()
GAINQ = None if board_name == "helm" else B.ollb_gain_quantile(0.9)[0]
CAPS = ["A", "B", "Bp"] + ([] if board_name == "helm" else ["C", "D"])
KGRID = list(range(1, m + 1)) if m <= 10 else [1, 2, 3, 5, 8, 12, 20, 30, 45, 57]
CURR = {"raw": np.ones(m), "sd": 1.0 / board.sd}
if os.environ.get("LITE"):  # sensitivity runs: headline setting only (cap B, raw points, k=m)
    CAPS = ["B"]; KGRID = [m]; CURR = {"raw": CURR["raw"]}


def one(t):
    rows = []
    for fam in CAPS:
        caps = B.caps_for(board, t, fam, GAINQ)
        ks = KGRID if (fam in ("B", "A") or m <= 10) else [m]
        for rule, cur in itertools.product(RULES, CURR):
            a = CURR[cur]
            srule, wv = ("wmean", WEIGHTS[rule]) if rule in WEIGHTS else (rule, None)
            for k in ks:
                t0 = time.time()
                cost, d, st = sv.solve(board.S, t, srule, k, caps, a, board.step, B.EPS, wv)
                ver = None
                if d is not None:
                    S2 = board.S.copy(); S2[t] += d
                    ver = bool(sv.is_first(S2, t, srule, B.EPS, wv))
                rows.append(dict(board=board.name, variant=variant, target=board.models[t], rank_official=int(board.rank_official[t]),
                                 rule=rule, currency=cur, cap=fam, k=k, cost_obj=cost if np.isfinite(cost) else np.nan,
                                 points=float(d.sum()) if d is not None else np.nan, sdcost=float((d / board.sd).sum()) if d is not None else np.nan,
                                 maxdelta=float(d.max()) if d is not None else np.nan, breadth=int((d > 0).sum()) if d is not None else -1,
                                 status=st, verified=ver, secs=time.time() - t0))
    print(f"HUTIAN_PROGRESS target {board.models[t]} done", flush=True)
    return rows


if __name__ == "__main__":
    targets = B.contenders(board, K)
    print(board.name, variant, "n", board.n, "m", m, "targets", len(targets), flush=True)
    t0 = time.time()
    with Pool(NPROC) as p:
        res = p.map(one, targets, chunksize=1)
    df = pd.DataFrame([r for rs in res for r in rs])
    os.makedirs("/hutian/repo/results/raw", exist_ok=True)
    tag = ("" if B.EPS == 0.1 else f"_eps{B.EPS:g}") + ("_lite" if os.environ.get("LITE") else "")
    out = f"/hutian/repo/results/raw/{board_name}_{variant}_K{K}{tag}.csv.gz"
    df.to_csv(out, index=False)
    print("wrote", out, len(df), "rows", "unverified", int((df.verified == False).sum()), "time", round(time.time() - t0), flush=True)
