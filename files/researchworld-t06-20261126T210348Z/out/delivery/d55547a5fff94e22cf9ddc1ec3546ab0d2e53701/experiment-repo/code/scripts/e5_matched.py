"""E5: the controlled design pair.  MT-Bench expert (human) judgments vs GPT-4 judgments of the
*same* (question, turn, model pair) cells.

Matched sample: the 1814 cells that have >=1 human judgment; GPT-4's judgment on each cell; the human
side is one random rater per cell (n = 1814 on both sides, same cells, same 15 model pairs).  Each
replicate resamples questions (80 clusters, with replacement) and redraws the human rater, refits both
sides and attacks all 15 pair-order conclusions by deletion and flip (strategies g1, g01).  Also records
the full (unmatched) human set (3355 votes) once, for reference.
usage: e5_matched.py [--B 100]
"""
import argparse, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np, pandas as pd
import btlib as B, data, attacks

ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=100); args = ap.parse_args()
h = data.mtbench_human(); g = data.mtbench_gpt4()
canon = lambda k: (k[0], k[1]) + tuple(sorted([k[2], k[3]]))
cellid = lambda k: "|".join(map(str, canon(k)))      # stable key (no process-dependent hash)
hk = np.array([cellid(k) for k in h.meta["key"]]); gk = np.array([cellid(k) for k in g.meta["key"]])
common = np.intersect1d(hk, gk)
assert h.items == g.items
g_sel = np.where(np.isin(gk, common))[0]
h_by_cell = {c: np.where(hk == c)[0] for c in common}
gcell = {gk[i]: i for i in g_sel}
cells = list(common)
qid_of_cell = {c: g.cluster[gcell[c]] for c in cells}
questions = np.array(sorted(set(qid_of_cell.values())))
cells_by_q = {q: [c for c in cells if qid_of_cell[c] == q] for q in questions}


def build(rng, resample):
    qs = rng.choice(questions, len(questions)) if resample else questions
    hi, gi = [], []
    for q in qs:
        for c in cells_by_q[q]:
            hi.append(rng.choice(h_by_cell[c])); gi.append(gcell[c])
    def votes(src, idx):
        idx = np.asarray(idx)
        return data.Votes(src.i[idx], src.j[idx], src.y[idx], src.cluster[idx], src.items,
                          meta=dict(src.meta))
    return votes(h, hi), votes(g, gi)


def conclusions(v, tag, rep):
    P = v.problem(); b0 = P.fit(); iu, dl, se = P.all_deltas(b0); rows = []
    for s in range(len(dl)):
        a, b = (iu[0][s], iu[1][s]) if dl[s] > 0 else (iu[1][s], iu[0][s])
        r = dict(rep=rep, judge=tag, a=v.items[a], b=v.items[b], pair=s, z=abs(dl[s]) / se[s],
                 n_eff=4 / se[s] ** 2, N=P.N, tie_rate=float((v.y == 2).mean()), sign_a=v.items[a])
        for bud in ["delete", "flip"]:
            r[f"k_{bud}"] = attacks.best_attack(P, b0, a, b, bud, ("g1", "g01"), refine=True)["k"]
        rows.append(r)
    return rows


if __name__ == "__main__":
    t0 = time.time(); rows = []
    rng = np.random.default_rng(777)
    for rep in range(args.B + 1):
        hv, gv = build(rng, resample=(rep > 0))      # rep 0 = point estimate on the matched sample
        rows += conclusions(hv, "human_matched", rep) + conclusions(gv, "gpt4_matched", rep)
        if rep % 10 == 0: print(rep, "%.0fs" % (time.time() - t0), flush=True)
    rows += conclusions(h, "human_all", -1) + conclusions(g, "gpt4_all", -1)
    out = os.path.join(os.path.dirname(__file__), "..", "..", "results", "e5_matched.csv")
    pd.DataFrame(rows).to_csv(out, index=False); print("wrote", out)
