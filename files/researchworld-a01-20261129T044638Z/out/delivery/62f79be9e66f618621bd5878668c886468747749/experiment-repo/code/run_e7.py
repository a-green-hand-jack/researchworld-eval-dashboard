"""E7 cap types: frontier caps instead of per-task point caps.  Usage: run_e7.py BOARD OUTDIR   (BOARD in olb_norm, olb_sub)
C1 = raise task j at most to the best score any other model has on j;   C2 = size-matched: at most to the best score among models with #Params <= the target's
(never below the target's own score, never above 1).  K and depth per rule, own and common mode.  Targets: official ranks 1..30 of the main slice plus
every 10th rank 40..300 (size variety: C2 only differs from C1 for targets that are not among the largest models).  Seed-free (deterministic)."""
import sys, os, math, time
import numpy as np, pandas as pd
import multiprocessing as mp
from multiprocessing.pool import ThreadPool
import boards, prices, invest as iv

board_name, outdir = sys.argv[1], sys.argv[2]; os.makedirs(outdir, exist_ok=True)
RULES = ["mean", "zmean", "geo", "median", "min", "plural", "borda", "copeland"]
Bd = boards.olb(True) if board_name == "olb_norm" else boards.olb_sub()
if board_name == "olb_norm": Bd = boards.restrict(Bd, Bd["eligible"])
S = Bd["S"]; meta = Bd["meta"]; par = meta["#Params (B)"].values.astype(float)
order = np.argsort(-Bd["official"], kind="stable"); rank = np.empty(len(order), int); rank[order] = np.arange(1, len(order) + 1)
targets = [int(i) for i in order[:30]] + [int(order[r - 1]) for r in range(40, 301, 10)]
INC = order[:30]

def caps(t, kind):
    others = np.ones(len(S), bool); others[t] = False
    if kind == "C2" and par[t] > 0: others &= (par <= par[t]) & (par > 0)      # unknown size (#Params <= 0): falls back to C1; flagged by params_B <= 0
    f = S[others].max(0) if others.any() else S[t]
    return np.minimum(1.0, np.maximum(f, S[t]))

def one(a):
    rule_name, t, mode, kind = a
    rule, w = prices.rule_spec(rule_name, S); cap = caps(t, kind)
    if mode == "common": idx = np.r_[[i for i in INC if i != t], t].astype(int); Sx, tx = S[idx], len(idx) - 1
    else: Sx, tx = S, t
    u = np.maximum(cap, Sx[tx])
    t0 = time.time(); k, st = iv.invest(Sx, tx, u, rule, "K", w, 120)
    d = np.nan
    if math.isfinite(k): d = 100 * iv.invest(Sx, tx, u, rule, "B", w, 120)[0]
    return dict(board=board_name, mode=mode, rule=rule_name, cap=kind, target=Bd["models"][t], official_rank=int(rank[t]), params_B=par[t],
                headroom_total=float(100 * (u - Sx[tx]).sum()), n_peers=int(((par <= par[t]) & (par > 0)).sum()) - 1, K=k, depth=d, status=st, secs=time.time() - t0)

def _child(a, q): q.put(one(a))
LIMIT = float(os.environ.get("JOB_LIMIT", 2400))
def guarded(a):
    """Run one job in its own process with a hard wall-clock limit (HiGHS can overrun its own time_limit in presolve); a job over the limit is recorded as status 'timeout'."""
    rule_name, t, mode, kind = a; q = mp.Queue(); p = mp.Process(target=_child, args=(a, q)); t0 = time.time(); p.start()
    try: r = q.get(timeout=LIMIT)
    except Exception:
        p.kill(); r = dict(board=board_name, mode=mode, rule=rule_name, cap=kind, target=Bd["models"][t], official_rank=int(rank[t]), params_B=par[t], headroom_total=np.nan,
                           n_peers=int(((par <= par[t]) & (par > 0)).sum()) - 1, K=np.nan, depth=np.nan, status="timeout", secs=time.time() - t0)
    p.join(); return r

if __name__ == "__main__":
    jobs = [(r, t, m, k) for m in ("own", "common") for k in ("C1", "C2") for r in RULES for t in targets]
    print(board_name, len(jobs), "jobs", flush=True)
    rows = []; t0 = time.time(); part = f"{outdir}/e7_caps_{board_name}.partial.csv"
    if os.path.exists(part):                       # resume: keep finished jobs
        rows = pd.read_csv(part).to_dict("records"); done = {(r["mode"], r["rule"], r["cap"], r["target"]) for r in rows}
        jobs = [j for j in jobs if (j[2], j[0], j[3], Bd["models"][j[1]]) not in done]; print(len(rows), "done, resuming", len(jobs), flush=True)
    import threading
    def beat():
        while True: time.sleep(60); print(f"alive {time.time() - t0:.0f}s", flush=True)     # long MILP solves finish rarely; the world ends silent jobs as idle
    threading.Thread(target=beat, daemon=True).start()
    with ThreadPool(int(os.environ.get("NPROC", 2))) as p:
        for i, r in enumerate(p.imap_unordered(guarded, jobs, chunksize=1), 1):
            rows.append(r)
            pd.DataFrame(rows).to_csv(part, index=False); print(f"{i}/{len(jobs)} {time.time() - t0:.0f}s", flush=True)   # heartbeat on every finished job: keeps the world from ending the job as idle
    pd.DataFrame(rows).sort_values(["mode", "cap", "rule", "official_rank"]).to_csv(f"{outdir}/e7_caps_{board_name}.csv", index=False); print("done")
