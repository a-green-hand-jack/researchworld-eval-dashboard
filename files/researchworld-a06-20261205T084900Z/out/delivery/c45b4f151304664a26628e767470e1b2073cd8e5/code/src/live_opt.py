"""E9: a live greedy instruction+demo optimizer (own implementation, MIPRO-spirit: LLM-proposed instructions and
demonstration sets drawn from the search questions), scored by the same model on the real pool. No replay is used:
every proposal is scored live on the search set S; the selected config is then scored on a truth block TB that is
disjoint from S. Per run it records the full trace (n x K correctness), reported scores, fresh accuracy and leakage.
Usage: live_opt.py MODEL POOL OUTDIR n seed [K=10] [rounds=3] [threads=4]"""
import sys, os, json, time, re, hashlib, numpy as np, pandas as pd, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llmscore import Scorer

mdir, pool_p, outdir, n, seed = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
K = int(sys.argv[6]) if len(sys.argv) > 6 else 10
rounds = int(sys.argv[7]) if len(sys.argv) > 7 else 3
thr = int(sys.argv[8]) if len(sys.argv) > 8 else 4
NTB = int(os.environ.get("LIVE_NTB", 300))
BASE = "Answer the multiple-choice question with the letter of the correct option only."
os.makedirs(outdir, exist_ok=True)
tag = f"live_n{n}_seed{seed}"
if os.path.exists(f"{outdir}/{tag}.json"): sys.exit(0)
pool = pd.read_parquet(pool_p)
rng = np.random.default_rng(10_000 + seed)
# truth block: fixed 300 non-reservoir questions (seeded by 0, same for all runs); S drawn from the rest
nonR = np.flatnonzero(~pool.is_reservoir.values)
TB = np.random.default_rng(0).choice(nonR, NTB, replace=False)
rest = np.setdiff1d(nonR, TB)
S = rng.choice(rest, n, replace=False)
qs = [(r.question, list(r.options)) for r in pool.itertuples()]
ans = pool.answer_index.values
sc = Scorer(mdir, threads=thr, low_memory=False)   # fp32 model: generation (paraphrase proposals) is much faster than with bf16-stored weights
tok, model = sc.tok, sc.model
torch.manual_seed(seed)


def correct(cfg, idx, batch=16):
    """Correctness of config `cfg` on questions `idx`; cached on disk (outdir/cache), so a run killed at the job time limit resumes
    without rescoring (scoring is deterministic; the cache key is the config and the question set)."""
    key = hashlib.sha1(json.dumps([cfg, [int(i) for i in idx]], sort_keys=True).encode()).hexdigest()[:16]
    cf = f"{outdir}/cache/{tag}_{key}.npy"
    if os.path.exists(cf): return np.load(cf)
    out = _correct(cfg, idx, batch); os.makedirs(f"{outdir}/cache", exist_ok=True)
    np.save(cf + ".tmp.npy", out); os.replace(cf + ".tmp.npy", cf)
    return out


def _correct(cfg, idx, batch=16):
    c = dict(cfg); c["demos"] = [(qs[j][0], qs[j][1], int(ans[j])) for j in cfg["demos"]]
    R = sc.score(c, [qs[j] for j in idx], batch=batch)
    return np.array([np.nanargmax(R[i]) == ans[idx[i]] for i in range(len(idx))], dtype=float)


def paraphrase(text):
    msgs = [{"role": "user", "content": "Rewrite the following instruction in different words, keeping its meaning exactly. Output only the rewritten instruction, one or two sentences.\nInstruction: " + text}]
    ids = tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt", return_dict=True)
    for _ in range(5):
        with torch.no_grad():
            g = model.generate(**ids, do_sample=True, temperature=1.0, top_p=0.95, max_new_tokens=60)
        t = re.sub(r"\s+", " ", tok.decode(g[0, ids["input_ids"].shape[1]:], skip_special_tokens=True)).strip().strip('"')
        if 6 <= len(t.split()) <= 40 and re.search(r"letter|option|choice", t, re.I): return t
    return text


t0 = time.time()
base = dict(system=BASE, style="dot", ans="the_answer_is", demos=[])
evald = [base]; Ys = [correct(base, S)]
best = 0; B = int(np.ceil((K - 1) / rounds))
log = []
for r in range(rounds):
    for b in range(B):
        if len(evald) >= K: break
        kind = ["instr", "demo", "both"][(r * B + b) % 3]
        cur = evald[best]; new = dict(cur)
        if kind in ("instr", "both"): new["system"] = paraphrase(cur["system"])
        if kind in ("demo", "both"): new["demos"] = [int(x) for x in rng.choice(S, 3, replace=False)]
        evald.append(new); Ys.append(correct(new, S)); log.append(kind)
    means = [y.mean() for y in Ys]
    m = max(means); cand = [i for i, v in enumerate(means) if v >= m - 1e-12]
    best = int(rng.choice(cand))
    print(f"HUTIAN_PROGRESS round {r} best={best} rep={Ys[best].mean():.3f} {time.time()-t0:.0f}s", flush=True)
Y = np.stack(Ys, 1)
sel = evald[best]
inS = [q for q in sel["demos"]]
r0 = float(Y[:, best].mean())
mask = ~np.isin(S, sel["demos"])
r1 = float(Y[mask, best].mean())
fresh = float(correct(sel, TB).mean())
# leakage: effect of showing the answer on the demo questions themselves (same instruction, no demos)
leak = 0.0
if sel["demos"]:
    nod = dict(sel); nod["demos"] = []
    ynod = correct(nod, np.array(sel["demos"]))
    yd = Y[np.isin(S, sel["demos"]), best]
    leak = float((yd.sum() - ynod.sum()) / n)
rec = dict(n=n, seed=seed, K=len(evald), rounds=rounds, sel=best, reported_R0=r0, reported_R1=r1, fresh=fresh, leak=leak,
           delta=r0 - fresh, delta_R1=r1 - fresh, base_reported=float(Y[:, 0].mean()), secs=time.time() - t0,
           proposals=log, system=sel["system"], demos=sel["demos"], S=[int(x) for x in S])
np.savez(f"{outdir}/{tag}_trace.npz", Y=Y, S=S, TB=TB, cfgs=json.dumps(evald))
json.dump(rec, open(f"{outdir}/{tag}.json", "w"))
print("DONE", json.dumps({k: rec[k] for k in ["n", "seed", "reported_R0", "reported_R1", "fresh", "delta", "leak"]}), flush=True)
