"""Davidson tie-model robustness. usage: run_davidson.py DATASET OUT.csv
DATASET: mt_human | mt_gpt4 | arena_top8 (the 8 top-ranked Arena models by BT score, adjacent pairs).
Same claims as the BT runs (adjacent pairs ranked by the Davidson score and all pairs for MT-Bench), families remove / flip_pooled, vote unit,
exact-refit-verified sequential greedy (davidson.DavAttacker). `k_bt_*` = BT (ties as half-wins) k_best on the same votes (the Arena top-8 subset, N = 4726, is NOT the full Arena table)."""
import sys, time
import numpy as np, pandas as pd
from lbstab import data, bt, attacks as A, davidson as D

name, out = sys.argv[1], sys.argv[2]
if name == "mt_human": V = data.mtbench("human")
elif name == "mt_gpt4": V = data.mtbench("gpt4")
elif name == "arena_top8":
    full = data.arena55k(); top = [full.names[k] for k in np.argsort(-bt.fit(full)[:full.P])[:8]]
    V = data.arena55k(models=top)
else: raise SystemExit(name)
at = D.DavAttacker(V); par = at.par_hat
atb = A.Attacker(V); bb = atb.beta_hat
o = np.argsort(-par[:V.P]); ob = np.argsort(-bb[:V.P])
pairs = [(r, s) for r in range(V.P) for s in range(r + 1, V.P)] if name.startswith("mt") else [(r, r + 1) for r in range(V.P - 1)]
rows = []
for r, s in pairs:
    a = np.zeros(V.P + 2); a[o[r]] = 1; a[o[s]] -= 1
    row = dict(dataset=name, i=V.names[o[r]], j=V.names[o[s]], rank_i=r + 1, rank_j=s + 1, N=V.N, gap_dav=float(a @ par),
               rank_bt_i=int(np.where(ob == o[r])[0][0]) + 1, rank_bt_j=int(np.where(ob == o[s])[0][0]) + 1, nu=float(np.exp(par[V.P + 1])))
    for f in ("remove", "flip_pooled"):
        t = time.time(); row["k_dav_" + f] = at.greedy(a, f, V.N // 3); row["secs_" + f] = round(time.time() - t, 1)
    # the BT (ties as half-wins) k on the SAME data and the same pair, so that the ratio compares tie models, not data subsets
    stb, ab, _ = A.claim_stats(V, bb, o[r], o[s]); row["z_bt_vote"] = stb["z_vote"]; row["gap_bt"] = float(ab @ bb)
    for f in ("remove", "flip_pooled"):
        kl, _ = atb.linear(ab, f); ko = atb.oneshot(ab, f, V.N // 3, kl); kg, _ = atb.greedy(ab, f, V.N // 3)
        c = [k for k in (ko, kg) if k is not None]; row["k_bt_" + f] = min(c) if c else None
    rows.append(row); pd.DataFrame(rows).to_csv(out, index=False); print(row, flush=True)
