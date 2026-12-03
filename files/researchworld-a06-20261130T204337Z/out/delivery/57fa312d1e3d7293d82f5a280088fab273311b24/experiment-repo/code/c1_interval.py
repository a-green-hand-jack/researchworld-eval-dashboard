"""Review 6 item 3: uncertainty of the C1 comparison (count K_eff formula vs the trivial formula) over the confirmation cells.
The cells of results/gap.csv share one set of confirmation configurations, so the RMSE difference is bootstrapped over *configurations* and over *pools*:
  configs: draw the configurations with replacement (B draws), a cell gets the weight mean multiplicity of its member configurations (0 if none is drawn);
  pools:   cluster bootstrap over the distinct pools (cells of one pool share its configurations).
Statistic: RMSE(G_pred - G_mean) - RMSE(G_triv - G_mean) in points, per search, over the confirmation cells (and K = 20 cells only); negative = K_eff closer.
usage: c1_interval.py GAP.csv OUT.csv [B]"""
import sys, numpy as np, pandas as pd
g = pd.read_csv(sys.argv[1]); B = int(sys.argv[3]) if len(sys.argv) > 3 else 5000
g = g[(g.split == "confirm") & (g.synthetic == 0)].reset_index(drop=True)
rng = np.random.default_rng(1)
cfgs = sorted({int(x) for s in g.cfg_idx for x in str(s).split()})
cix = {c: i for i, c in enumerate(cfgs)}
M = np.zeros((len(g), len(cfgs)))
for r, s in enumerate(g.cfg_idx):
    for x in str(s).split():
        M[r, cix[int(x)]] = 1
M /= M.sum(1, keepdims=True)
pools = g.pool.astype(str) + "|" + g.cfg_idx.astype(str)
pid = pd.factorize(pools)[0]
rows = []
for search, sub in g.groupby("search"):
    for scope, sel in (("all cells", np.ones(len(sub), bool)), ("K=20", (sub.K == 20).values)):
        s = sub[sel]; idx = s.index.values
        e_k = ((s.G_pred - s.G_mean) * 100) ** 2
        for cmp_, col in (("triv", "G_triv"), ("triv_shr", "G_triv_shr"), ("pr", "G_pred_pr")):
            e_c = ((s[col] - s.G_mean) * 100) ** 2
            stat = lambda w: np.sqrt((w * e_k.values).sum() / w.sum()) - np.sqrt((w * e_c.values).sum() / w.sum())
            est = stat(np.ones(len(s)))
            wc = [M[idx] @ rng.multinomial(len(cfgs), np.ones(len(cfgs)) / len(cfgs)) for _ in range(B)]
            bc = [stat(w) for w in wc if w.sum() > 0]
            up = np.unique(pid[idx])
            bp = []
            for _ in range(B):
                d = rng.choice(up, len(up))
                cnt = np.bincount(d, minlength=pid.max() + 1)
                bp.append(stat(cnt[pid[idx]].astype(float)))
            rows.append(dict(search=search, scope=scope, comparator=cmp_, n_cells=len(s), n_pools=len(up), n_configs=len(cfgs),
                             rmse_Keff=float(np.sqrt(e_k.mean())), rmse_comparator=float(np.sqrt(e_c.mean())), diff_pt=float(est),
                             lo_configs=float(np.percentile(bc, 2.5)), hi_configs=float(np.percentile(bc, 97.5)),
                             lo_pools=float(np.percentile(bp, 2.5)), hi_pools=float(np.percentile(bp, 97.5)), B=B))
r = pd.DataFrame(rows); r.to_csv(sys.argv[2], index=False); print(r.round(3).to_string())
