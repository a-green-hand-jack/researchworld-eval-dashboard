"""R2 intervals: cluster bootstrap (resampling target families) of the largest share of targets on which one rule has the lowest depth.
usage: r2_ci.py TABLES_DIR   reads TABLES_DIR/price.csv; writes TABLES_DIR/r2_ci.csv.
Statistic as in verdicts.py: per board and (incumbent mode, B) cell the share of targets at which a rule attains the lowest depth (ties count for every tied rule), then the maximum over rules and over the cells
(incumbent in {own, common}, B in the grid). The bootstrap recomputes the whole maximum in every resample (so the selection of the cell is inside the interval); `cell_*` columns give the interval of the share in the cell
that attains the maximum in the data. Target sets: top-30 (the main analysis) and, on HELM, all models. Clusters: the target's developer family (the incumbent is common to all targets in the common-incumbent cells and
specific to the rule in the own-incumbent cells, so it is not a second clustering scheme here)."""
import sys, numpy as np, pandas as pd
T = sys.argv[1]; NB = 2000
p = pd.read_csv(f"{T}/price.csv"); p = p[p.unit == "points"]


def cells(sub):
    out = {}
    for (inc, B), g in sub.groupby(["incumbent", "B"]):
        W = g.pivot_table(index="target", columns="rule", values="depth_star", aggfunc="first").replace(np.nan, np.inf)
        W = W[(W > 0).any(axis=1)]; mn = W.min(axis=1)
        hit = ((W.le(mn + 1e-9, axis=0)) & (W < np.inf))
        fam = g.drop_duplicates("target").set_index("target").family.reindex(W.index)
        out[(inc, B)] = (hit, fam)
    return out


rows = []
rng = np.random.default_rng(21)
for board, sub0 in p.groupby("board"):
    for lab, sub in (("top30", sub0[sub0.init_rank <= 30]), ("all", sub0)):
        if lab == "all" and board != "helm_mmlu": continue
        C = cells(sub); fams = pd.Series(sorted(set(sub.family.dropna())))
        fam_idx = {k: {f: np.flatnonzero(fm.values == f) for f in fams} for k, (h, fm) in C.items()}
        def best(pick):
            res = {}
            for k, (h, fm) in C.items():
                ix = np.concatenate([fam_idx[k][f] for f in pick]) if len(pick) else np.array([], int)
                res[k] = h.values[ix].mean(axis=0) if len(ix) else np.full(h.shape[1], np.nan)
            return res
        est = best(list(fams)); cols = {k: list(C[k][0].columns) for k in C}
        kmax, rmax = max(((k, j) for k in est for j in range(len(est[k]))), key=lambda t: est[t[0]][t[1]])
        bs, bc = [], []
        for _ in range(NB):
            r = best(list(fams.iloc[rng.integers(0, len(fams), len(fams))])); bs.append(np.nanmax([v.max() for v in r.values()])); bc.append(r[kmax][rmax])
        rows.append(dict(board=board, targets=lab, n_targets=int(sub.target.nunique()), n_clusters=len(fams), top_rule=cols[kmax][rmax], cell=f"{kmax[0]}, B={kmax[1]:g}", top_share=est[kmax][rmax],
                         max_lo=np.percentile(bs, 2.5), max_hi=np.percentile(bs, 97.5), cell_lo=np.percentile(bc, 2.5), cell_hi=np.percentile(bc, 97.5), p_ge_0p9=float(np.mean(np.array(bs) >= 0.9))))
pd.DataFrame(rows).to_csv(f"{T}/r2_ci.csv", index=False); print(pd.DataFrame(rows).round(3).to_string())
