"""Q5 (tier 2): flip budgets under other aggregators on the same votes.  usage: q5_aggregators.py {arena|mtbench} {davidson|winrate} [B]
Conclusions = pairs (r, r+1), r <= 10, of the aggregator's OWN full-sample ranking; removal and flip; k* = refit-verified greedy witness (upper bound);
z from B naive resamples; first-order budget, N_eff, tau as in the BT analysis.  Output results/q5_<dataset>_<agg>.csv"""
import sys, zlib, time
sys.path.insert(0, "code")
import numpy as np, pandas as pd
import data, bt, analysis, aggregators as ag

ds, which = sys.argv[1], sys.argv[2]
B = int(sys.argv[3]) if len(sys.argv) > 3 else 200
if ds == "arena":
    bd = data.arena_board(); dname = "Arena55k"
else:
    h = data.mtbench("human"); names = sorted(set(h.model_a) | set(h.model_b)); bd = data.mtbench_board(h, names, "mtbench_human"); dname = "MT-Bench"
rng = np.random.default_rng(zlib.crc32(f"q5/{ds}/{which}".encode()))
agg = ag.Davidson(bd) if which == "davidson" else ag.WinRate(bd)
th_bt = bt.fit(bd)
t0 = time.time()


def ranking(n, phi=None):
    return np.argsort(-(phi[:bd.M] if which == "davidson" else agg.score(n)))


phi0 = agg.fit(bd.n) if which == "davidson" else None
order = ranking(bd.n, phi0)
score0 = phi0[:bd.M] if which == "davidson" else agg.score(bd.n)
# naive bootstrap of the item scores
S = np.empty((B, bd.M))
cur = phi0
for i in range(B):
    nb = analysis.resample_counts(bd, rng, "naive")
    if which == "davidson":
        cur = agg.fit(nb, cur, tol=1e-8); S[i] = cur[:bd.M]
    else:
        S[i] = agg.score(nb)
print("bootstrap", round(time.time() - t0), "s", flush=True)
o_bt = np.argsort(-th_bt[:bd.M])
rows = []
for r in range(min(bd.M - 1, 10)):
    a, b = int(order[r]), int(order[r + 1])
    gap = float(score0[a] - score0[b])
    sd = float((S[:, a] - S[:, b]).std(ddof=1))
    row = dict(dataset=dname, aggregator=which, r=r + 1, a=bd.names[a], b=bd.names[b], gap=gap, sd_naive=sd, z_naive=gap / sd, N=bd.N,
               same_pair_as_bt=bool({a, b} == {int(o_bt[r]), int(o_bt[r + 1])}),
               reversal_freq_naive=float(((S[:, a] - S[:, b]) < 0).mean()))
    for mode, pm in (("rem", "remove"), ("flip", "flip")):
        if which == "davidson":
            rr_, rf_ = ag.reductions(agg, phi0, bd.n, a, b)
            rv = rr_ if mode == "rem" else rf_
            g = ag.greedy_davidson(agg, bd, bd.n, a, b, pm)
        else:
            rv = agg.first_order_r(bd.n, a, b, pm)
            g = agg.greedy(bd.n, a, b, pm)
        k_int, k_frac, _ = bt.first_order_k(rv, bd.n, gap)
        neff, sd_ij = bt.n_eff_sd(rv, bd.n)
        row.update({f"k1_{mode}": k_int, f"kfrac_{mode}": k_frac, f"neff_{mode}": neff, f"k_s2_{mode}": g["k"],
                    f"tau_naive_{mode}": k_frac / (row["z_naive"] * np.sqrt(neff)), f"tau_refit_{mode}": g["k"] / (row["z_naive"] * np.sqrt(neff))})
    rows.append(row)
    print(which, ds, r + 1, row["k_s2_rem"], row["k_s2_flip"], round(time.time() - t0), "s", flush=True)
    pd.DataFrame(rows).to_csv(f"results/q5_{ds}_{which}.csv", index=False)
