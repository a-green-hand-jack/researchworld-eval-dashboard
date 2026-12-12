"""Solve the targeted-investment problem for many targets/rules on one board; write a long-format CSV.

python -I run_board.py --board helm|oll6|oll6off|oll37 --out results/x.csv [--targets all|grid|ranks:2,3,5]
        [--ordinal-targets all|grid|none] [--cap 100|colmax] [--gain add|prop|logit] [--workers 16]
        [--rules all|cardinal|...] [--time-limit 120]
Every output carries a sidecar <out>.meta.json (code hash, config, data sha256, board shape).
"""
import argparse, hashlib, json, os, sys, time
from multiprocessing import Pool
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lbgame.core import *   # noqa

ROOT = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(ROOT, "data")
OLL6 = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']
PARAMS = {"add": [2.0, 5.0, 10.0, 20.0, None], "prop": [0.1, 0.25, 0.5, 1.0], "logit": [0.25, 0.5, 1.0, 2.0]}
GRID = [2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 50, 75, 100, 150, 200, 300, 500, 750, 1000, 1500, 2000, 3000]


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def load_board(name):
    """returns (Board, native_rule, data_files)"""
    if name == "helm":
        f = os.path.join(DATA, "helm_mmlu_v1.13.0_scores.csv")
        df = pd.read_csv(f, index_col=0)
        return Board(df.values, df.index), "borda", [f]
    if name in ("oll6", "oll6off"):
        f = os.path.join(DATA, "oll_6task_scores.csv")
        df = pd.read_csv(f)
        if name == "oll6off":
            df = df[df["Official Providers"] == True].reset_index(drop=True)   # noqa: E712
        return Board(df[OLL6].values, df["fullname"]), "mean", [f]
    if name in ("oll37", "oll37off"):
        f = os.path.join(DATA, "oll_37task_scores.csv")
        df = pd.read_csv(f, index_col=0)
        if name == "oll37off":
            c = pd.read_csv(os.path.join(DATA, "oll_6task_scores.csv"))
            off = set(c.loc[c["Official Providers"] == True, "fullname"])   # noqa: E712
            df = df[df.index.isin(off)]
        return Board(df.values, df.index), "mean", [f]
    raise ValueError(name)


def allowance(model, param, s, cap):
    """max gain (points) per task under a gain-response model; None = unbounded (up to cap)."""
    if model == "add":
        return param
    h = np.maximum(cap - s, 0.0)
    if model == "prop":
        return param * h
    if model == "logit":
        x = np.clip(s / 100.0, 1e-4, 1 - 1e-4)
        new = 100.0 / (1.0 + np.exp(-(np.log(x / (1 - x)) + param)))
        return np.minimum(np.maximum(new - s, 0.0), h)
    raise ValueError(model)


def solve_rows(B, cap, t, nat_rank_t, rules, with_cost, gain, tl, ml):
    """All (rule, measure, param) solutions for one target on one board -> list of dict rows."""
    out = []
    for rule in rules:
        a = agg_scores(B.S, rule, B.zw)
        rk = int(1 + np.sum(a > a[t]))
        base = dict(target=B.names[t], tidx=t, native_rank=int(nat_rank_t), rule=rule, rank_rule=rk,
                    leader=B.names[int(np.argmax(a))], gap_to_best_other=float(np.max(np.delete(a, t)) - a[t]))
        jobs = []
        if with_cost:
            jobs.append(("cost", "cost", None, None))
            jobs.append(("cost2", "cost2", None, None))
        for p in PARAMS[gain]:
            jobs.append(("count", gain, p, allowance(gain, p, B.S[t], cap)))
        for mode, gm, p, gv in jobs:
            t0 = time.time()
            kw = dict(time_limit=tl, max_levels=ml) if (rule in ORDINAL and mode in ("cost", "cost2")) else (dict(time_limit=tl) if rule in ORDINAL else {})
            r = solve(B, t, rule, cap, mode, gv if mode == "count" else None, **kw)
            ok = True
            if not r["first0"] and r["value"] < INF:
                ok = verify_plan(B, t, rule, r["plan"])
            plan = r.get("plan", {})
            out.append(dict(base, measure=mode, gain=gm, param=("inf" if p is None else p) if mode == "count" else "",
                            value=r["value"], first0=r["first0"], status=r.get("status", "closed_form"),
                            gap=r.get("gap", 0.0), verified=ok, plan_k=len(plan),
                            plan_tasks=json.dumps(sorted(int(j) for j in plan)), secs=round(time.time() - t0, 3)))
    return out


G = {}


def work(args):
    t, rules, with_cost, gain, tl, ml = args
    return solve_rows(G["board"], G["cap"], t, G["nat_rank"][t], rules, with_cost, gain, tl, ml)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--targets", default="all")             # for cardinal rules
    ap.add_argument("--ordinal-targets", default="all")     # for ordinal rules: all | grid | none | ranks:...
    ap.add_argument("--cap", default="100")
    ap.add_argument("--gain", default="add")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--time-limit", type=float, default=120.0)
    ap.add_argument("--no-cost", action="store_true")
    ap.add_argument("--rules", default="all")
    ap.add_argument("--max-levels", type=int, default=None)   # thin candidate levels of ordinal cost MILP (upper bound)
    a = ap.parse_args()

    B, native, files = load_board(a.board)
    G["board"] = B
    G["cap"] = 100.0 if a.cap == "100" else B.S.max(0)
    nat = agg_scores(B.S, native, B.zw)
    order = np.argsort(-nat, kind="stable")
    nat_rank = np.empty(B.n, int)
    nat_rank[order] = np.arange(1, B.n + 1)
    G["nat_rank"] = nat_rank

    def pick(spec):
        if spec == "none":
            return []
        if spec == "all":
            return [int(i) for i in order]
        if spec == "grid":
            return [int(order[r - 1]) for r in GRID if r <= B.n]
        if spec == "grid300":
            return [int(order[r - 1]) for r in GRID if r <= min(300, B.n)]
        if spec.startswith("ranks:"):
            return [int(order[int(r) - 1]) for r in spec[6:].split(",") if int(r) <= B.n]
        raise ValueError(spec)

    rules = ALL_RULES if a.rules == "all" else (CARDINAL if a.rules == "cardinal" else (ORDINAL if a.rules == "ordinal" else a.rules.split(",")))
    jobs = []
    tc = pick(a.targets)
    to = pick(a.ordinal_targets)
    card = [r for r in rules if r in CARDINAL]
    ordi = [r for r in rules if r in ORDINAL]
    for t in tc:
        if card:
            jobs.append((t, card, not a.no_cost, a.gain, a.time_limit, None))
    for t in to:
        if ordi:
            jobs.append((t, ordi, not a.no_cost, a.gain, a.time_limit, a.max_levels))
    # longest first: ordinal jobs on low-ranked targets are heaviest
    jobs.sort(key=lambda j: (0 if j[1][0] in ORDINAL else 1, -int(G["nat_rank"][j[0]])))
    print("board", a.board, B.S.shape, "jobs", len(jobs), flush=True)
    t0 = time.time()
    rows = []
    with Pool(a.workers) as pool:
        for k, r in enumerate(pool.imap_unordered(work, jobs, chunksize=1)):
            rows += r
            if k % 20 == 0:
                print(f"  {k+1}/{len(jobs)} jobs  {time.time()-t0:.0f}s", flush=True)
    df = pd.DataFrame(rows)
    rev = hashlib.sha256((open(os.path.join(HERE, "lbgame/core.py")).read() + open(__file__).read()).encode()).hexdigest()[:12]
    df["board"] = a.board
    df["cap_mode"] = a.cap
    df["rev"] = rev
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    df.to_csv(a.out, index=False)
    meta = dict(args=vars(a), rev=rev, n=B.n, m=B.m, native_rule=native, data={os.path.basename(f): sha(f) for f in files},
                wallclock_s=time.time() - t0, workers=a.workers, rows=len(df), eps=EPS, seeds="none (deterministic)")
    json.dump(meta, open(a.out + ".meta.json", "w"), indent=1)
    print("done", len(df), "rows", f"{time.time()-t0:.0f}s; unverified:", int((~df.verified).sum()), flush=True)


if __name__ == "__main__":
    main()
