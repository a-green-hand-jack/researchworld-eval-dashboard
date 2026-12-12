"""H5 utility: escalate-vs-uniform at equal total evaluations (DESIGN 5 and 7.3). usage: escalate.py -> results/cert_escalation.csv
Input: $WORK/cert/predictions.parquet (held-out certificate probabilities per run, written by certificate.py), scores $WORK/scores/*.npz.
Rule: a run (population instance, repeat r, budget index b with b+2 on the grid) whose certificate probability is < theta is replaced by
  (fresh)    the top-1 outcome of a different, independent repeat r' = (r+50) mod R at budget index b+2 (4x the budget; extra cost 4m)   [PRIMARY]
  (continue) the top-1 outcome of the same repeat at budget index b+2 (the 4m prefix of the same stream; extra cost 3m)
f = share of runs escalated at that (scheme, estimator, scorer, budget, theta). Total evaluations per run: m(1+4f) (fresh) or m(1+3f) (continue).
Comparator 'uniform': the mean top-1 reliability of all runs at the total budget m(1+4f) [resp. m(1+3f)], by linear interpolation in log2(budget) between the
two bracketing grid budgets of the instance-level mean reliabilities (never extrapolated beyond the grid). Exact comparator ('fine'): the same repeat streams re-evaluated at a grid of steps of 2^(1/4) ($WORK/fine/*.npz, scripts/fine_grid.py; identical to the main grid at its 11 budgets);
the uniform reliability at the matched total is read from that curve (linear interpolation in log2 between its neighbouring points, i.e. a 4x finer bracket; the two neighbouring fine
points give the sensitivity columns diff_fine_vs_low / diff_fine_vs_high). Intervals: bootstrap over (dataset, model, instance) clusters,
500 resamples, held-out fits held fixed. Scorers: certificate, gaussian_z, budget_only, margin_only (the last two have no run information beyond m / margin)."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from shapstab.estimators import pairs_for_budget

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.path.join(os.path.dirname(__file__), "..", "results")
THETAS = (0.5, 0.7, 0.8, 0.9, 0.95, 0.99)
SCORERS = ("certificate_raw_z", "certificate_log1p_z", "gaussian_z", "budget_only", "margin_only")
NB = 500
NF = 43     # fine budgets: j = -6 .. 4.5 in steps of 1/4


def main():
    P = pd.read_parquet(f"{WORK}/cert/predictions.parquet")
    rows = []
    cache = {}
    for (e, scheme), g in P.groupby(["estimator", "scheme"]):
        g = g.reset_index(drop=True)
        # outcome arrays
        ya_f = np.full(len(g), np.nan); ya_c = np.full(len(g), np.nan)
        for (ds, mo), idx in g.groupby(["dataset", "model"]).groups.items():
            key = (ds, mo, e)
            if key not in cache:
                cache[key] = np.load(f"{WORK}/scores/{ds}_{mo}.npz")[f"top1__{e}"][:100].astype(np.float64)   # (100, R, B)
            Y = cache[key]; R, B = Y.shape[1], Y.shape[2]
            sub = g.loc[idx]; i, r, b = sub.instance.values, sub.repeat.values, sub.b_idx.values
            ok = b + 2 < B
            bb = np.where(ok, b + 2, 0)
            ya_f[idx] = np.where(ok, Y[i, (r + R // 2) % R, bb], np.nan); ya_c[idx] = np.where(ok, Y[i, r, bb], np.nan)
        g["y_fresh"] = ya_f; g["y_cont"] = ya_c
        g["cluster"] = g.dataset + "_" + g.model + "_" + g.instance.astype(str)
        _, g["cl"] = np.unique(g.cluster.values, return_inverse=True); ncl = g.cl.max() + 1
        # bootstrap weights over clusters, shared by every cell of this (estimator, scheme): resample b uses default_rng(b)
        W = np.stack([np.bincount(np.random.default_rng(s).integers(0, ncl, ncl), minlength=ncl).astype(float) for s in range(NB)])   # (NB, ncl)
        W = np.vstack([np.ones((1, ncl)), W])                                   # row 0: the point estimate
        # fine-grid sums per cluster: F[cluster, k] = number of successes among the R runs of that (dataset, model, instance) at fine budget k
        F = np.zeros((ncl, NF)); NRk = np.zeros((ncl, NF))     # successes and valid runs per (cluster, fine budget)
        cmap = g[["dataset", "model", "instance", "cl"]].drop_duplicates()
        for (ds, mo), sub in cmap.groupby(["dataset", "model"]):
            zz = np.load(f"{WORK}/fine/{ds}_{mo}.npz")
            Z = zz[f"top1__{e}"].astype(np.float64)                                          # (instances, R, NF)
            # a budget too small for one pair/permutation has no estimate (NaN in the main grid); fine_grid.py stores it as 0, so it is masked here
            feas = np.array([pairs_for_budget("perm" if e == "perm" else "ks", int(m_), int(zz["d"])) > 0 for m_ in zz["budgets"]])
            F[sub.cl.values] = Z[sub.instance.values].sum(1) * feas; NRk[sub.cl.values] = Z.shape[1] * feas
        cl = g.cl.values; bi = g.b_idx.values; yv = g.y.values
        N_b = {b: np.bincount(cl[bi == b], minlength=ncl).astype(float) for b in np.unique(bi)}
        S_b = {b: np.bincount(cl[bi == b], weights=yv[bi == b], minlength=ncl) for b in np.unique(bi)}
        # Population of a cell at budget b: the clusters that have a run at b (a cluster with no estimate at b, e.g. German perm at the smallest budgets,
        # is out of the escalated runs, so it is also out of every comparator curve of that cell).
        Wb = {b: W * (N_b[b] > 0) for b in N_b}
        for b in sorted(N_b):        # the fine curve must reproduce the stored main-grid curve at its own budgets, on the cell's population
            for k in (0, 1, 2):
                if (b + k) in N_b:
                    assert np.all(N_b[b + k][N_b[b] > 0] > 0), (e, scheme, b, k)
            if (4 * b) < NF:
                assert np.abs((Wb[b][0] @ S_b[b]) / (Wb[b][0] @ N_b[b]) - (Wb[b][0] @ F[:, 4 * b]) / (Wb[b][0] @ NRk[:, 4 * b])) < 1e-9, (e, scheme, b)
        for b in sorted(N_b):
            if (b + 2) not in N_b:
                continue
            m = bi == b
            Wm = Wb[b]                                                            # bootstrap weights restricted to the cell's population
            FW = (Wm @ F) / (Wm @ NRk)                                            # (NB+1, NF): fine uniform curve per bootstrap row (NaN where no cluster is feasible)
            clb, yb = cl[m], yv[m]
            for sc in SCORERS:
                sv = g[sc].values[m]
                for th in THETAS:
                    esc = sv < th
                    Nb = N_b[b]; Sesc = np.bincount(clb, weights=esc.astype(float), minlength=ncl)
                    den = Wm @ Nb; f = (Wm @ Sesc) / den
                    for mode, col, cost in (("fresh", "y_fresh", 4.0), ("continue", "y_cont", 3.0)):
                        yy = np.where(esc, g[col].values[m], yb); ok = ~np.isnan(yy)
                        num = Wm @ np.bincount(clb[ok], weights=yy[ok], minlength=ncl); dn = Wm @ np.bincount(clb[ok], minlength=ncl).astype(float)
                        rel = num / dn
                        ys = [(Wm @ S_b[b + k]) / (Wm @ N_b[b + k]) for k in (0, 1, 2)]    # uniform comparator at grid b, b+1, b+2 (each (NB+1,))
                        t = np.log2(1 + cost * f); tt = np.minimum(t, 2.0)
                        uni = np.where(tt <= 1, ys[0] + (ys[1] - ys[0]) * tt, ys[1] + (ys[2] - ys[1]) * (tt - 1))
                        lo_b = np.where(tt >= 2, ys[2], np.where(tt >= 1, ys[1], ys[0]))   # grid budget at floor(tt)
                        hi_b = np.where(tt > 1, ys[2], np.where(tt > 0, ys[1], ys[0]))                                                    # grid budget at ceil(tt)
                        p = np.clip(4.0 * b + 4.0 * t, 0, NF - 1)                  # position on the fine grid (4 per doubling; index 4b is the grid budget b)
                        k0 = np.minimum(np.floor(p).astype(int), NF - 2); wk = p - k0; ar = np.arange(NB + 1)
                        fin = FW[ar, k0] * (1 - wk) + FW[ar, k0 + 1] * wk
                        fl, fh = FW[ar, np.floor(p).astype(int)], FW[ar, np.minimum(np.ceil(p).astype(int), NF - 1)]
                        df_, dfl, dfh = (rel - fin)[1:], (rel - fl)[1:], (rel - fh)[1:]
                        d, dl, dh = (rel - uni)[1:], (rel - lo_b)[1:], (rel - hi_b)[1:]
                        rows.append(dict(scheme=scheme, estimator=e, scorer=sc, b_idx=int(b), budget_index_note="b+2 = 4x", theta=th, mode=mode,
                                         frac_escalated=float(f[0]), total_over_m=float(2 ** t[0]), rel_escalate=float(rel[0]), rel_uniform_matched=float(uni[0]),
                                         diff=float(rel[0] - uni[0]), diff_lo=float(np.percentile(d, 2.5)), diff_hi=float(np.percentile(d, 97.5)),
                                         rel_uniform_low_bracket=float(lo_b[0]), rel_uniform_high_bracket=float(hi_b[0]),
                                         diff_vs_low=float(rel[0] - lo_b[0]), diff_vs_low_lo=float(np.percentile(dl, 2.5)), diff_vs_low_hi=float(np.percentile(dl, 97.5)),
                                         diff_vs_high=float(rel[0] - hi_b[0]), diff_vs_high_lo=float(np.percentile(dh, 2.5)), diff_vs_high_hi=float(np.percentile(dh, 97.5)),
                                         rel_uniform_fine=float(fin[0]), diff_fine=float(rel[0] - fin[0]), diff_fine_lo=float(np.percentile(df_, 2.5)), diff_fine_hi=float(np.percentile(df_, 97.5)),
                                         diff_fine_vs_low=float(rel[0] - fl[0]), diff_fine_vs_low_lo=float(np.percentile(dfl, 2.5)), diff_fine_vs_low_hi=float(np.percentile(dfl, 97.5)),
                                         diff_fine_vs_high=float(rel[0] - fh[0]), diff_fine_vs_high_lo=float(np.percentile(dfh, 2.5)), diff_fine_vs_high_hi=float(np.percentile(dfh, 97.5)),
                                         rel_base=float(yb.mean()), n_runs=int(m.sum()), n_clusters=int(ncl), uniform_extrapolated=bool(t[0] > 2.0)))
    pd.DataFrame(rows).to_csv(f"{OUT}/cert_escalation.csv", index=False)


if __name__ == "__main__":
    main()
