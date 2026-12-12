"""C4: single-run self-diagnostic (gap/SE) and sequential stopping rule, from the stored per-run vectors and SEs.
Reads results/raw/*; writes results/diagnostic_rows.csv, results/diagnostic_summary.csv, results/stopping.csv.
Features of a row come from ONE run r; the label q_loo is the top-k flip probability U-statistic of the OTHER R-1 runs of the same
(cell, instance, budget).  Mappings (isotonic) are fitted on all datasets except the evaluated one (leave-one-dataset-out), so
evaluation instances and models are held out."""
import sys, os, glob
import numpy as np, pandas as pd
from scipy.stats import rankdata, spearmanr
from sklearn.isotonic import IsotonicRegression
sys.path.insert(0, os.path.dirname(__file__))
rng = np.random.default_rng(1)
K_EVAL = 3; R_SUB = 6; NBOOT = 200

def topk_code(phi, k):
    idx = np.argsort(-np.abs(phi), axis=-1)[..., :k]
    return (1 << idx).astype(np.int64).sum(-1)

def loo_q(codes):
    R = len(codes); u, inv, c = np.unique(codes, return_inverse=True, return_counts=True)
    tot = (c * (c - 1)).sum()
    cm = c[inv]                                    # count of the run's own code
    # remove run r: counts of its code drop by one -> sum c(c-1) drops by 2(c_r - 1)
    return 1.0 - (tot - 2 * (cm - 1)) / ((R - 1) * (R - 2))

def run_feats(P, SE, k):
    """per-run gap_rel, se_rel, z for the top-k read-out (attributes ordered by the run's own |phi|)"""
    o = np.argsort(-np.abs(P), axis=1); a = np.take_along_axis(np.abs(P), o, 1); se = np.take_along_axis(SE, o, 1)
    gap = a[:, k - 1] - a[:, k]; sd = np.sqrt(se[:, k - 1] ** 2 + se[:, k] ** 2); mx = a[:, 0]
    return gap / mx, sd / mx, gap / np.maximum(sd, 1e-300)

def auc(score, y):
    """P(score of a positive > negative); score higher = more likely positive"""
    n1 = y.sum(); n0 = len(y) - n1
    if n1 == 0 or n0 == 0: return np.nan
    r = rankdata(score); return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)

def load():
    rows, stop = [], {}
    for c in sorted(glob.glob("results/raw/*_*")):
        ds, model = os.path.basename(c).rsplit("_", 1)
        if "_d" in ds and "_o" in ds: continue          # d-sweep cells are used for C2 only
        for f in sorted(glob.glob(c + "/inst*.npz")):
            r = dict(np.load(f)); bud = r["budgets"]; d = int(r["d"])
            if r["stratum"] != "pool": continue
            ref = r["ref_exact"] if not np.isnan(r["ref_exact"]).any() else 0.5 * (r["ref_e1_0"] + r["ref_e1_1"])
            o = np.argsort(-np.abs(ref)); ra = np.abs(ref)[o]
            for est in ("E1", "E2"):
                for bi in range(len(bud)):
                    P, SE = r[f"{est}_b{bi}_phi"], r[f"{est}_b{bi}_se"]; U = r[f"{est}_b{bi}_used"]
                    enum = bool(np.isnan(SE).all())    # fully enumerated: deterministic, SE undefined
                    gap, se_rel, z = run_feats(P, np.nan_to_num(SE, nan=0.0), K_EVAL)
                    codes = topk_code(P, K_EVAL); q = loo_q(codes)
                    ose = np.nanmean(SE, 0)[o] if not enum else np.zeros(d)
                    oz = (ra[K_EVAL - 1] - ra[K_EVAL]) / max(np.sqrt(ose[K_EVAL - 1] ** 2 + ose[K_EVAL] ** 2), 1e-300)
                    ogap = (ra[K_EVAL - 1] - ra[K_EVAL]) / ra[0]
                    sel = rng.choice(len(P), R_SUB, replace=False)
                    for j in sel:
                        rows.append((ds, model, d, est, bi, int(bud[bi]), int(r["test_idx"]), int(j), enum, q[j], z[j], gap[j], se_rel[j], oz, ogap))
                    stop.setdefault((ds, model, est), {}).setdefault(int(r["test_idx"]), []).append(dict(bi=bi, enum=enum, evals=float(U.mean() * 100), codes=codes, z=np.where(enum, np.inf, z)))
    cols = "dataset model d est bi n_coal test_idx run enum q_loo z gap_rel se_rel z_oracle gap_oracle".split()
    return pd.DataFrame(rows, columns=cols), stop

def fit_pred(train, test, col, inc):
    ir = IsotonicRegression(increasing=inc, out_of_bounds="clip", y_min=0, y_max=1).fit(train[col], train.q_loo)
    return ir.predict(test[col])

SCORERS = {"gap_se": ("z", False), "gap_only": ("gap_rel", False), "se_only": ("se_rel", True), "oracle_gap_se": ("z_oracle", False)}

def diagnostic(D):
    D = D[~D.enum].copy()
    D["z"] = D.z.clip(upper=1e3); D["z_oracle"] = D.z_oracle.clip(upper=1e3)
    for name in SCORERS: D["p_" + name] = np.nan
    D["p_prior"] = np.nan
    for ds in D.dataset.unique():
        tr, te = D[D.dataset != ds], D[D.dataset == ds]
        if tr.empty: continue
        for name, (col, inc) in SCORERS.items(): D.loc[te.index, "p_" + name] = fit_pred(tr, te, col, inc)
        D.loc[te.index, "p_prior"] = tr.q_loo.mean()
    D["y_bin"] = (D.q_loo > 0.10).astype(int)
    return D

def metrics(D):
    out = {}
    names = ["prior"] + list(SCORERS)
    for n in names:
        p = D["p_" + n].values; q = D.q_loo.values
        out[n] = dict(brier=np.mean((p - q) ** 2), auc=auc(p, D.y_bin.values) if n != "prior" else 0.5,
                      spearman=spearmanr(p, q)[0] if n != "prior" else 0.0)
    return out

def summarize(D):
    rows = []
    D = D.dropna(subset=["p_gap_se"]); 
    units = D.groupby(["dataset", "test_idx"]).indices   # cluster = (dataset, instance), pooled over models/budgets/runs
    keys = list(units); base = metrics(D)
    bs = {n: {m: [] for m in ("brier", "auc", "spearman")} for n in base}; dlt = {m: [] for m in ("brier", "auc", "spearman")}
    for _ in range(NBOOT):
        pick = rng.integers(0, len(keys), len(keys))
        idx = np.concatenate([units[keys[i]] for i in pick]); m = metrics(D.iloc[idx])
        for n in base:
            for k in bs[n]: bs[n][k].append(m[n][k])
        for k in dlt:
            best = (min if k == "brier" else max)(m[n][k] for n in ("prior", "gap_only", "se_only"))
            dlt[k].append(m["gap_se"][k] - best)
    for n in base:
        for k in ("brier", "auc", "spearman"):
            rows.append(dict(scorer=n, metric=k, value=base[n][k], lo=np.percentile(bs[n][k], 2.5), hi=np.percentile(bs[n][k], 97.5), n_rows=len(D), n_clusters=len(keys)))
    b = {n: base[n] for n in base}
    for k in dlt:
        best = (min if k == "brier" else max)(b[n][k] for n in ("prior", "gap_only", "se_only"))
        rows.append(dict(scorer="gap_se_minus_best_comparator", metric=k, value=base["gap_se"][k] - best, lo=np.percentile(dlt[k], 2.5), hi=np.percentile(dlt[k], 97.5), n_rows=len(D), n_clusters=len(keys)))
    return pd.DataFrame(rows)

ZSTAR = (1, 2, 3, 5, 8)
def stopping(stop):
    """Stopping rule vs fixed budget at equal mean evaluations. Procedure output = run drawn from a half of the R runs at each stage;
    stop at the first stage whose z (from that single run) exceeds z*; spend = cumulative evaluations of the stages visited.
    q = P(output of procedure A != output of independent procedure B) (A draws from runs 0-14, B from runs 15-29), per instance."""
    rows = []; M = 200
    for (ds, model, est), insts in stop.items():
        inst_ids = sorted(insts); curves = {}
        for zs in (np.inf,) + ZSTAR:
            qi, ei = [], []
            for t in inst_ids:
                st = sorted(insts[t], key=lambda s: s["bi"]); ns = len(st); R = len(st[0]["codes"]); h = R // 2
                outs = []
                for half in (slice(0, h), slice(h, R)):
                    ridx = rng.integers(0, h, (M, ns)) + (0 if half.start == 0 else h)
                    code = np.zeros(M, dtype=np.int64); ev = np.zeros(M); done = np.zeros(M, bool); cum = np.zeros(M)
                    for s_i, s in enumerate(st):
                        cum = cum + np.where(done, 0, s["evals"])
                        stop_here = (~done) & ((s["z"][ridx[:, s_i]] > zs) | (s_i == ns - 1))
                        code = np.where(stop_here, s["codes"][ridx[:, s_i]], code); ev = np.where(stop_here, cum, ev); done |= stop_here
                    outs.append((code, ev))
                qi.append((outs[0][0] != outs[1][0]).mean()); ei.append(0.5 * (outs[0][1] + outs[1][1]).mean())
            curves[zs] = (np.array(qi), np.array(ei))
        # fixed-budget curve: each stage alone (z* = inf and start at stage b only)
        fixed = []
        for s_i in range(len(next(iter(insts.values())))):
            qi = []
            for t in inst_ids:
                st = sorted(insts[t], key=lambda s: s["bi"])[s_i]; R = len(st["codes"]); h = R // 2
                a = st["codes"][rng.integers(0, h, M)]; b = st["codes"][h + rng.integers(0, h, M)]; qi.append((a != b).mean())
            ev = np.mean([sorted(insts[t], key=lambda s: s["bi"])[s_i]["evals"] for t in inst_ids])
            fixed.append((ev, np.array(qi)))
        fe = np.array([f[0] for f in fixed]); fq = np.array([f[1].mean() for f in fixed])
        for zs, (qi, ei) in curves.items():
            if np.isinf(zs): continue
            me = ei.mean(); mq = qi.mean()
            qfix = np.interp(np.log(me), np.log(fe), fq) if fe.min() <= me <= fe.max() else np.nan   # fixed budget at equal mean evaluations
            bs = [(lambda ix: (qi[ix].mean(), ei[ix].mean()))(rng.integers(0, len(qi), len(qi))) for _ in range(200)]
            rows.append(dict(dataset=ds, model=model, est=est, z_star=zs, n_inst=len(qi), mean_evals=me, q3_stop=mq, q3_stop_lo=np.percentile([b[0] for b in bs], 2.5), q3_stop_hi=np.percentile([b[0] for b in bs], 97.5),
                             q3_fixed_equal_evals=qfix, frac_inst_q_gt10_stop=(qi > 0.1).mean(), p90_evals=np.nan,
                             evals_p10=np.percentile(ei, 10), evals_p50=np.percentile(ei, 50), evals_p90=np.percentile(ei, 90)))
    return pd.DataFrame(rows)

if __name__ == "__main__":
    D, stop = load()
    D = diagnostic(D); D.drop(columns=[]).to_csv("results/diagnostic_rows.csv", index=False)
    S = summarize(D); S.to_csv("results/diagnostic_summary.csv", index=False); print(S.round(4).to_string())
    T = stopping(stop); T.to_csv("results/stopping.csv", index=False); print(T.round(3).to_string())
