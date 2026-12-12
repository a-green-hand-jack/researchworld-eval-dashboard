"""C6 beside C2 (Review 5, item 4): leakage inflation vs. selection gap, same n, same configurations.
The five leakage configurations I0-F0-{none,D1,A3,B5,E8} (k = 0,1,3,5,8 demos) are searched on n items drawn from items 400-999 (the part of
the pool on which all five are scored; random search, K = 5; honest truth = the remaining 600 - n items), the gap being G = reported - fresh accuracy.
Leakage: if the k demos of a configuration are among the n search items, its search score is raised by (k/n) Delta
(Delta = effect of an item being its own demonstration, results/leakage.csv, correct metric, self_vs_other_item, CI from items).
  gap_honest   G of the selected configuration with honest search scores
  gap_leaked   G when search scores carry the leak term (the selection can then pick a leaked configuration)
  leak_term    (k/n) Delta of each configuration, and of the one with the most demos (E8), with CI from Delta's CI
All gaps and leak terms in accuracy points (percentage points); the CI of a gap is the Monte-Carlo CI of its mean over the draws of the search set,
that of a leak term comes from the CI of Delta over the 300 leakage items.
usage: run_leak_vs_gap.py MATRIX.npz LEAKAGE.csv OUT.csv [REPS]"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/hutian/repo/code")
from configs import config_list, N_DEV_ITEMS
from data import N_DEV_ROWS

mat, lk, out = sys.argv[1], sys.argv[2], sys.argv[3]
reps = int(sys.argv[4]) if len(sys.argv) > 4 else 4000
names = ["I0-F0-none", "I0-F0-D1", "I0-F0-A3", "I0-F0-B5", "I0-F0-E8"]
gid = [[c["name"] for c in config_list()].index(n) for n in names]
Y = np.load(mat)["correct"][N_DEV_ITEMS:N_DEV_ROWS][:, gid]               # (600, 5): I0-F0-A3 is a development configuration, scored on items 0-999 only
assert (Y != 255).all()
Y = Y.astype(float)
L = pd.read_csv(lk)
L = L[(L.metric == "correct") & (L.contrast == "self_vs_other_item")].drop_duplicates("config").set_index("config").loc[names]
k = L.n_demos.values.astype(float)
D = {q: L[c].values for q, c in (("est", "delta_item"), ("lo", "delta_item_lo"), ("hi", "delta_item_hi"))}
P = Y.shape[0]
rows = []
for n in [30, 50, 100, 200, 300]:
    rng = np.random.default_rng([2026, n])
    G = {q: [] for q in ("honest", "leak_est", "leak_lo", "leak_hi")}
    pick, pick0 = [], []
    for _ in range(reps):
        perm = rng.permutation(P)
        s, t = Y[perm[:n]].mean(0), Y[perm[n:]].mean(0)
        for q in G:
            adj = s if q == "honest" else s + k / n * D[q.split("_")[1]]
            tie = np.flatnonzero(adj == adj.max()); c = rng.choice(tie)
            G[q].append(adj[c] - t[c])
            if q == "leak_est": pick.append(c)
            if q == "honest": pick0.append(c)
    for q, v in G.items():
        v = np.array(v); se = v.std(ddof=1) / np.sqrt(reps)
        rows.append(dict(n=n, quantity={"honest": "selection_gap", "leak_est": "gap_with_leak", "leak_lo": "gap_with_leak_Delta_lo", "leak_hi": "gap_with_leak_Delta_hi"}[q],
                         config="selected of 5", est=100 * v.mean(), lo=100 * (v.mean() - 1.96 * se), hi=100 * (v.mean() + 1.96 * se), reps=reps))
    for i, nm in enumerate(names):
        rows.append(dict(n=n, quantity="leak_term_(k/n)Delta", config=nm, est=100 * k[i] / n * D["est"][i], lo=100 * k[i] / n * D["lo"][i], hi=100 * k[i] / n * D["hi"][i], reps=0))
    for i, nm in enumerate(names):
        rows.append(dict(n=n, quantity="share_selected_honest", config=nm, est=float(np.mean(np.array(pick0) == i)), lo=np.nan, hi=np.nan, reps=reps))
        rows.append(dict(n=n, quantity="share_selected_with_leak", config=nm, est=float(np.mean(np.array(pick) == i)), lo=np.nan, hi=np.nan, reps=reps))
pd.DataFrame(rows).to_csv(out, index=False)
print(pd.DataFrame(rows).round(4).to_string())
