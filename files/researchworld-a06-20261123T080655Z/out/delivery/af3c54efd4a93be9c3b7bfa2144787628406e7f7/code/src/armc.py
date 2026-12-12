"""Arm C: live end-to-end search with an adaptive proposer on the real LLM (Qwen3-0.6B-Base, MMLU-Pro), scored on the
oracle pool. One replication = one search set D (n_s search + m report questions, drawn from the working pool W) and
one search of T candidate configs, each scored live on D; the proposer sees only the per-question outcomes on the n_s
search questions. The selected config (best search score) is scored on the first N_ORACLE questions of O.

Proposers
  blind : instruction, 3 demonstrations from the disjoint source Z and format drawn at random (outcome-blind)
  fb    : per-example feedback, no leakage. Demonstrations from Z that are most similar (TF-IDF) to questions the
          incumbent answers wrongly on the search questions; instruction / format inherited from the incumbent with
          prob 0.5 / 0.8.
  leak  : per-example feedback with bootstrapped demonstrations: the incumbent's wrongly answered *search* questions
          (with gold answers) are used as demonstrations (as in bootstrap few-shot optimisers); format as `fb`.
The report questions are never shown to a proposer, never used as demonstrations.
  python armc.py --proposer fb --reps 0:10 --out DIR [--T 12 --ns 100 --m 50]"""
import argparse, os, sys, time, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scorer import Scorer, fmt_demo
from rwe.menu import build_pools, INSTR
from sklearn.feature_extraction.text import TfidfVectorizer

N_ORACLE = 1000


def prefix_of(df, instr, demos, fmt):
    return INSTR[instr] + "".join(fmt_demo(df.question[i], list(df.options[i]), int(df.answer_index[i]), fmt) for i in demos)


def propose(kind, df, pools, sim, rng, step, inc, inc_wrong, used):
    """inc: incumbent config dict, inc_wrong: indices (into df) of search questions the incumbent got wrong."""
    Z = pools["Z"]
    if kind == "blind" or inc is None:
        return dict(instr=int(rng.integers(8)), fmt="AB"[int(rng.integers(2))], demos=[int(i) for i in rng.choice(Z, 3, replace=False)])
    instr = inc["instr"] if rng.random() < 0.5 else int(rng.integers(8))
    fmt = inc["fmt"] if rng.random() < 0.8 else "AB"[int(rng.integers(2))]
    if len(inc_wrong) == 0:
        wrong = list(rng.choice(pools["W"], 3, replace=False))
    else:
        wrong = [int(w) for w in rng.choice(inc_wrong, min(3, len(inc_wrong)), replace=False)]
    if kind == "leak":
        demos = list(wrong)
        while len(demos) < 3:
            demos.append(int(rng.choice(Z)))
    else:   # fb: nearest unused Z items to the wrong questions
        demos = []
        for w in wrong:
            s = sim(w)
            for j in np.argsort(-s):
                if int(Z[j]) not in demos and int(Z[j]) not in used:
                    demos.append(int(Z[j])); break
        while len(demos) < 3:
            demos.append(int(rng.choice(Z)))
    return dict(instr=instr, fmt=fmt, demos=demos)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--proposer", required=True); ap.add_argument("--reps", default="0:10"); ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="/hutian/work/models/Qwen3-0.6B-Base")
    ap.add_argument("--parquet", default="/hutian/work/data/mmlu-pro/data/test-00000-of-00001.parquet")
    ap.add_argument("--lengths", default="/hutian/work/pool_lengths.csv")
    ap.add_argument("--T", type=int, default=12); ap.add_argument("--ns", type=int, default=100); ap.add_argument("--m", type=int, default=50)
    ap.add_argument("--maxsec", type=float, default=3.4 * 3600); ap.add_argument("--reverse", action="store_true"); ap.add_argument("--noracle", type=int, default=N_ORACLE)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    df, pools = build_pools(a.parquet, a.lengths)
    W, O = pools["W"], pools["O"][:a.noracle]
    texts = [df.question[i] + " " + " ".join(df.options[i]) for i in range(len(df))]
    vec = TfidfVectorizer(max_features=20000, stop_words="english").fit([texts[i] for i in np.concatenate([pools["Z"], W])])
    XZ = vec.transform([texts[i] for i in pools["Z"]])
    sim = lambda w: (XZ @ vec.transform([texts[w]]).T).toarray().ravel()
    S = Scorer(a.model, quant="w8", chat=False)
    lo, hi = map(int, a.reps.split(":"))
    reps = list(range(lo, hi))[::-1] if a.reverse else list(range(lo, hi))
    t0 = time.time()
    items = lambda idx: [(df.question[i], list(df.options[i])) for i in idx]
    ans = lambda idx: df.answer_index.values[idx]
    for r in reps:
        f = f"{a.out}/{a.proposer}_r{r:03d}.npz"
        if os.path.exists(f):
            continue
        if time.time() - t0 > a.maxsec:
            print("time limit", flush=True); return
        rg = np.random.default_rng(1000 + r)               # same D for every proposer at a given r
        D = rg.choice(W, a.ns + a.m, replace=False)
        sidx, ridx = D[:a.ns], D[a.ns:]
        prg = np.random.default_rng([2000 + r, {"blind": 0, "fb": 1, "leak": 2}[a.proposer]])
        cfgs, Y = [dict(instr=1, fmt="A", demos=[])], []     # step 0: default c0 (generic instruction, no demonstrations)
        used = set(); inc, inc_wrong, best = None, [], -1
        t1 = time.time()
        for step in range(a.T):
            c = cfgs[step] if step == 0 else propose(a.proposer, df, pools, sim, prg, step, inc, inc_wrong, used)
            if step > 0: cfgs.append(c)
            used |= set(c["demos"])
            pre = prefix_of(df, c["instr"], c["demos"], c["fmt"])
            lg = S.score(pre, items(D), bs=24, pc=S.prefix_cache(pre), fmt=c["fmt"])
            y = (lg.argmax(1) == ans(D)).astype(np.int8)
            Y.append(y)
            s = y[:a.ns].mean()
            if s > best:
                best, inc = s, c
                inc_wrong = [int(i) for i, yy in zip(sidx, y[:a.ns]) if yy == 0]
        Y = np.stack(Y, 1)
        sc = Y[:a.ns].mean(0)
        ties = np.flatnonzero(sc >= sc.max() - 1e-12); sel = int(prg.choice(ties))
        c = cfgs[sel]
        pre = prefix_of(df, c["instr"], c["demos"], c["fmt"])
        lgo = S.score(pre, items(O), bs=24, pc=S.prefix_cache(pre), fmt=c["fmt"])
        yo = (lgo.argmax(1) == ans(O)).astype(np.int8)
        np.savez(f + ".tmp.npz", Y=Y, sel=sel, yo=yo, D=D, ns=a.ns, cfgs=json.dumps(cfgs), proposer=a.proposer)
        os.replace(f + ".tmp.npz", f)
        print(f"rep {r} {a.proposer} sel={sel} S={sc[sel]:.3f} c0={sc[0]:.3f} theta={yo.mean():.3f} {time.time() - t1:.0f}s", flush=True)


if __name__ == "__main__":
    main()
