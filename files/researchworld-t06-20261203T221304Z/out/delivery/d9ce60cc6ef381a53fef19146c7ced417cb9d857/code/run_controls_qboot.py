"""Question-level bootstrap of the MT-Bench label-source and size contrasts (answers experiment-repo#10).
usage: run_controls_qboot.py OUT.csv B [SEED_OFFSET]
Each replicate resamples the 80 MT-Bench QUESTIONS with replacement (every vote of a sampled question is taken, as many times as the question is drawn,
in both label sources), redraws one random human vote per item, redraws the N=1367 human subsample, refits and recomputes the removal budget of all
15 pair claims in every arm (same pipeline as run_controls.py, exact-verified), and records per arm, claim (matched by rank pair within the arm) log kappa_m.
One row per replicate x arm x claim; controls_qboot.py turns it into the intervals."""
import sys
import numpy as np, pandas as pd
from lbstab import data, attacks as A
import run_claims as rc

out, B = sys.argv[1], int(sys.argv[2]); off = int(sys.argv[3]) if len(sys.argv) > 3 else 0
H, G = data.mtbench("human"), data.mtbench("gpt4")
hk, gk = data.mtbench_items("human"), data.mtbench_items("gpt4")
hq, gq = np.asarray(H.meta.question_id), np.asarray(G.meta.question_id)
hset = set(hk); gset = set(gk)
g_on_h = np.array([k in hset for k in gk])
byitem = {}
for n, k in enumerate(hk): byitem.setdefault(k, []).append(n)
questions = np.unique(np.concatenate([hq, gq]))


def table(V, label):
    at = A.Attacker(V); rc.G.update(name=label, V=V, at=at, Bv=None, Bc=None)
    rows = []
    for ci, cl in enumerate(rc.claim_list(V, at.beta_hat, "all")):
        for r in rc.one((ci, cl, ["remove"], 0, ["vote"], 0)):
            rows.append({k: r[k] for k in ("rank_i", "rank_j", "k_best", "z_vote", "se_model", "N")})
    return rows


rows = []
for b in range(B):
    rng = np.random.default_rng(rc.SEED + 9000 + off + b)
    draw = rng.choice(len(questions), len(questions))
    m = np.bincount(draw, minlength=len(questions)); mult_of = dict(zip(questions, m))
    mo = lambda q: np.array([mult_of[x] for x in q])
    def rp(q, idx): idx = np.asarray(idx); return np.repeat(idx, mo(q[idx]))
    one_per = np.array([rng.choice(v) for v in byitem.values()])
    arms = {
        "gpt4_on_human_items": G.subset(rp(gq, np.where(g_on_h)[0])),
        "human_one_per_item": H.subset(rp(hq, one_per)),
        "gpt4_all": G.subset(rp(gq, np.arange(G.N))),
        "human_all": H.subset(rp(hq, np.arange(H.N))),
    }
    hall = rp(hq, np.arange(H.N))
    arms["human_N1367"] = H.subset(rng.choice(hall, 1367, replace=False))
    for name, V in arms.items():
        for r in table(V, name): r.update(rep=b, arm=name, n_q_distinct=int((m > 0).sum())); rows.append(r)
    print("rep", b, flush=True)
    pd.DataFrame(rows).to_csv(out, index=False)
