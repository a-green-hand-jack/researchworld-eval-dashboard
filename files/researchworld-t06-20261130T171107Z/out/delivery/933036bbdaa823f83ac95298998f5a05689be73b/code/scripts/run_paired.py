"""H3: same battles, different labeller.  usage: run_paired.py {mt|arena} [ncpu]
mt: human (one random vote per key) vs GPT-4 on identical (question, turn, pair) keys, question bootstrap.
arena: human vs LLM-judge labels on identical single-turn battles: full data, prompt bootstrap, equal-n random subsets."""
import os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/hutian/repo")
import numpy as np, pandas as pd
from multiprocessing import Pool
from lbstab import data, analysis, replicates as R

OUT = "/hutian/repo/results"
SEED0 = 20261201
JUDGES = ["Meta-Llama-3-70B-Instruct", "Qwen2-72B-Instruct", "Athene-70B", "Mixtral-8x7B-Instruct-v0.1", "Mistral-7B-Instruct-v0.2", "Meta-Llama-3-8B"]


def summarize(ds, seed, tag):
    rows, _, board = analysis.analyze(ds, seed, n_boot=0, n_rand=0, n_rig=0, ls=False)
    out = dict(tag, **{k: v for k, v in board.items()})
    for arm in ("RM", "FL", "INS"):
        c = [r for r in rows if r["arm"] == arm and r["k_greedy"] == r["k_greedy"]]
        if c:
            r = min(c, key=lambda r: r["k_greedy"])
            out.update({f"k_{arm}": r["k_greedy"], f"c_{arm}": r["c_const"], f"z_{arm}": r["z"], f"I_{arm}": r["I"], f"rank_{arm}": r["rank"]})
    return out


# ---------- MT-Bench ----------
MT = {}


def mt_init():
    H, G, items = data.mtbench_keyed()
    common = sorted(set(H.key) & set(G.key))
    H = H[H.key.isin(common)]; G = G[G.key.isin(common)].drop_duplicates("key").set_index("key")
    MT.update(H=H, G=G, items=items, common=common, byq={q: g for q, g in H.groupby("q")})
    MT["Gq"] = {q: G[G.q == q] for q in sorted(set(H.q))}


def mt_task(task):
    rep, boot = task
    rng = np.random.default_rng(SEED0 + rep)
    qs = sorted(MT["byq"])
    draw = rng.choice(qs, len(qs), replace=True) if boot else np.array(qs)
    a, b, yh, yg, cl = [], [], [], [], []
    for j, q in enumerate(draw):
        g = MT["byq"][q]
        pick = g.sample(frac=1.0, random_state=int(rng.integers(1 << 30))).drop_duplicates("key")
        yg_ = MT["G"].loc[pick.key.values, "y"].values
        a += list(pick.lo.values); b += list(pick.hi.values); yh += list(pick.y.values); yg += list(yg_); cl += [j] * len(pick)
    a, b, yh, yg, cl = map(np.array, (a, b, yh, yg, cl))
    tag = dict(rep=rep, boot=boot)
    dh = data.build("mt-human", a, b, yh, cl, items_all=MT["items"]); dg = data.build("mt-gpt4", a, b, yg, cl, items_all=MT["items"])
    return [summarize(dh, SEED0 + rep, dict(tag, label="human")), summarize(dg, SEED0 + rep, dict(tag, label="gpt4"))]


# ---------- Arena single-turn with judges ----------
AR = {}


def ar_init():
    pass


def load_judge(j):
    if j not in AR:
        _, _, raw = data.arena_judge(j)
        AR[j] = raw
    return AR[j]


def ar_boards(raw, idx, cl):
    a, b, yh, yj, _, items = raw
    return (data.build("arena-sub-human", a[idx], b[idx], yh[idx], cl, items_all=items),
            data.build("arena-sub-judge", a[idx], b[idx], yj[idx], cl, items_all=items))


def ar_task(task):
    judge, kind, rep, m, n = task
    raw = load_judge(judge)
    a, b, yh, yj, cl0, items = raw
    seed = SEED0 + 7 * rep + 100000 * (m + 1000 * n) % 99991
    rng = np.random.default_rng(seed)
    N = len(a)
    if kind == "full":
        idx, cl = np.arange(N), cl0
    elif kind == "boot":
        G = cl0.max() + 1
        draw = rng.integers(0, G, G)
        order = np.argsort(cl0, kind="stable"); starts = np.searchsorted(cl0[order], np.arange(G + 1))
        idx = np.concatenate([order[starts[g]:starts[g + 1]] for g in draw])
        cl = np.concatenate([np.full(starts[g + 1] - starts[g], j) for j, g in enumerate(draw)])
    else:  # grid: model subset of the 30 most-battled, n random battles (identical for both labellers)
        tot = np.bincount(np.concatenate([a, b]), minlength=len(items))
        pool = np.argsort(-tot)[:30]
        for _ in range(500):
            models = pool if m >= 30 else rng.choice(pool, m, replace=False)
            inm = np.zeros(len(items), bool); inm[models] = True
            cand = np.where(inm[a] & inm[b])[0]
            if len(cand) >= n:
                idx = rng.choice(cand, n, replace=False); cl = cl0[idx]
                if len(set(a[idx]) | set(b[idx])) == m:
                    break
        else:
            return []
    dh, dj = ar_boards(raw, idx, cl)
    tag = dict(judge=judge, kind=kind, rep=rep, m=m, n=len(idx))
    out = [summarize(dh, seed, dict(tag, label="human")), summarize(dj, seed, dict(tag, label="judge"))]
    # agreement of top-1 and label agreement on these battles
    out[1]["label_agree"] = float((yh[idx] == yj[idx]).mean()); out[0]["label_agree"] = out[1]["label_agree"]
    return out


if __name__ == "__main__":
    which = sys.argv[1]; ncpu = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    t0 = time.time()
    if which == "mt":
        T = [(0, False)] + [(r, True) for r in range(1, 201)]
        init, fn = mt_init, mt_task
    else:
        T = []
        for j in JUDGES:
            T.append((j, "full", 0, 0, 0))
            T += [(j, "boot", r, 0, 0) for r in range(1, 51)]
        pj = JUDGES[0]
        for (m, n) in [(12, 2400), (30, 6000)]:
            T += [(pj, "grid", r, m, n) for r in range(1, 41)]
        init, fn = ar_init, ar_task
    res = []
    with Pool(ncpu, initializer=init) as pool:
        for i, r in enumerate(pool.imap_unordered(fn, T)):
            res += r
            if i % 20 == 0:
                print(which, i + 1, len(T), f"{time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(res).to_csv(f"{OUT}/raw/paired_{which}.csv.gz", index=False)
    print("done", which, time.time() - t0, flush=True)
