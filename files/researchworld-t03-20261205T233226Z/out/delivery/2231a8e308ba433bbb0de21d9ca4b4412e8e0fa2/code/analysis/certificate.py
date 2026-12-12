"""H5: in-run certificate for the top-1 claim (protocol fixed in DESIGN.md §5).
usage: certificate.py [ks|ks_cl|perm ...]  -> $WORK/cert/part_{est}.csv, predictions_{est}.parquet;  certificate.py merge -> results/cert_auc_ece.csv, $WORK/cert/predictions.parquet
Run-level unit = (population instance, repeat, budget with >=2 pairs) of a cell and estimator. Only in-run information enters a score:
z_gap (in-run gap / sigma_gap) either raw (`certificate_raw_z`, as planned in DESIGN 5) or as log1p (`certificate_log1p_z`, post hoc, RULE_CHANGES 1), split agreement of top-1 and top-3 between the two halves of the run's own pairs, log m.
Fit on instances disjoint from evaluation: LODO (fit on the other datasets, all models) primary; within-dataset 2-fold by instance parity secondary.
Intervals are instance-clustered bootstrap over the *test* instances with the fitted scorers held fixed (conditional on the fit)."""
import os, sys, glob
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from scipy.stats import norm
from summarize import inst_reliability

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.path.join(os.path.dirname(__file__), "..", "results")
EST = ("ks", "ks_cl", "perm")
NBOOT = 500
NBOOT_BUDGET = 200
BUDGET_SCORERS = ("certificate_raw_z", "certificate_log1p_z", "gaussian_z", "margin_only")  # per-budget table (DESIGN 7.4)
REFS = ("certificate_raw_z", "certificate_log1p_z")
NPOP = 100


def top2(phi):
    a = np.abs(phi); o = np.argsort(-a, axis=-1)[..., :3]
    a1 = np.take_along_axis(a, o[..., :1], -1)[..., 0]; a2 = np.take_along_axis(a, o[..., 1:2], -1)[..., 0]
    return o, a1 - a2


def features(z, e):
    """returns dict of (I,R,B) arrays for the population instances."""
    phi = z[f"{e}_phi"][:NPOP].astype(np.float64); h1 = z[f"{e}_h1"][:NPOP].astype(np.float64); h2 = z[f"{e}_h2"][:NPOP].astype(np.float64)
    o, gap = top2(phi)
    o1, g1 = top2(h1); o2, g2 = top2(h2)
    # split-based sigma of the gap: |(g1-g2)|/2 for the averaged estimate (1 df; used for ks, and as a secondary feature elsewhere)
    sig_split = np.maximum(np.abs(g1 - g2) / 2.0, 1e-12)
    if e == "ks":
        sig = sig_split
    else:
        se = z[f"{e}_se"][:NPOP].astype(np.float64)
        s1 = np.take_along_axis(se, o[..., :1], -1)[..., 0]; s2 = np.take_along_axis(se, o[..., 1:2], -1)[..., 0]
        sig = np.maximum(np.sqrt(s1 ** 2 + s2 ** 2), 1e-12)
    agree1 = (o1[..., 0] == o2[..., 0]).astype(float)
    agree3 = (np.sort(o1, -1) == np.sort(o2, -1)).all(-1).astype(float)
    n = z[f"{e}_n"]
    B = len(n)
    logm = np.log2(z["budgets"].astype(float))[None, None, :] * np.ones_like(gap)
    valid = (n >= 2)[None, None, :] & ~np.isnan(gap) & ~np.isnan(g1) & ~np.isnan(g2)
    return dict(z_gap=gap / sig, lz=np.log1p(gap / sig), agree1=agree1, agree3=agree3, logm=logm, valid=valid)


def build(cell, e):
    ds, kind = cell.split("_")
    z = np.load(f"{WORK}/runs/{cell}.npz"); sc = np.load(f"{WORK}/scores/{cell}.npz")
    f = features(z, e)
    y = sc[f"top1__{e}"][:NPOP]
    mg = np.abs(z["v0"] + z["dv"] - 0.5)[:NPOP]   # model-score margin |p(x)-0.5| (V[full] = f(x))
    margin = mg[:, None, None] * np.ones_like(y)
    I, R, B = y.shape
    iid = np.arange(I)[:, None, None] * np.ones_like(y, dtype=int)
    rep = np.arange(R)[None, :, None] * np.ones_like(y, dtype=int); bud = np.arange(B)[None, None, :] * np.ones_like(y, dtype=int)
    v = f["valid"] & ~np.isnan(y)
    d = dict(dataset=np.full(v.sum(), ds), model=np.full(v.sum(), kind), instance=iid[v], repeat=rep[v], b_idx=bud[v], y=y[v].astype(float),
             z_gap=f["z_gap"][v], lz=f["lz"][v], agree1=f["agree1"][v], agree3=f["agree3"][v], logm=f["logm"][v], margin=margin[v])
    return pd.DataFrame(d)


def fit_predict(train, test):
    P = {}
    P["always_trust"] = np.full(len(test), train.y.mean())
    sets = {"budget_only": ["logm"], "margin_only": ["logm", "margin"],
            "certificate_raw_z": ["z_gap", "agree1", "agree3", "logm"], "certificate_log1p_z": ["lz", "agree1", "agree3", "logm"],
            "certificate_raw_z_margin": ["z_gap", "agree1", "agree3", "logm", "margin"], "certificate_log1p_z_margin": ["lz", "agree1", "agree3", "logm", "margin"]}
    for k, cols in sets.items():
        sc = StandardScaler().fit(train[cols]); lr = LogisticRegression(C=1.0, max_iter=500).fit(sc.transform(train[cols]), train.y)
        P[k] = lr.predict_proba(sc.transform(test[cols]))[:, 1]
    P["gaussian_z"] = norm.cdf(test.z_gap.values)  # plug-in: P(top-1 correct) ~ Phi(z) (one-sided)
    return P


def wauc(group_inv, ng, y, w):
    P = np.bincount(group_inv, weights=w * y, minlength=ng); N = np.bincount(group_inv, weights=w * (1 - y), minlength=ng)
    cumN = np.cumsum(N) - N
    tot = P.sum() * N.sum()
    return np.nan if tot == 0 else float((P * (cumN + 0.5 * N)).sum() / tot)


def wece(bin_idx, nb, p, y, w):
    W = np.bincount(bin_idx, weights=w, minlength=nb)
    sp = np.bincount(bin_idx, weights=w * p, minlength=nb); sy = np.bincount(bin_idx, weights=w * y, minlength=nb)
    m = W > 0
    return float((np.abs(sp[m] / W[m] - sy[m] / W[m]) * W[m]).sum() / W.sum())


def evaluate(test, P, tag, rng, scorers=None, nboot=NBOOT, extra=None):
    """AUC/ECE of each scorer with clustered bootstrap over (dataset, model, instance); paired delta-AUC of each certificate variant vs every scorer."""
    scorers = list(scorers or P.keys())
    key = (test.dataset + "_" + test.model + "_" + test.instance.astype(str)).values
    uk, inv = np.unique(key, return_inverse=True)
    y = test.y.values
    grp = {}
    for k in set(scorers) | set(REFS):
        p = P[k]
        u, gi = np.unique(np.round(p, 12), return_inverse=True)
        edges = np.quantile(p, np.linspace(0, 1, 16)[1:-1]) if np.ptp(p) > 0 else np.array([])
        grp[k] = (gi, len(u), np.searchsorted(edges, p, side="right"), len(edges) + 1)
    def stat(wi):
        w = wi[inv]
        out = {}
        for k in grp:
            gi, ng, bi, nb = grp[k]
            out[k] = (wauc(gi, ng, y, w), wece(bi, nb, P[k], y, w))
        return out
    pt = stat(np.ones(len(uk)))
    boots = [stat(np.bincount(rng.integers(0, len(uk), len(uk)), minlength=len(uk)).astype(float)) for _ in range(nboot)]
    rows = []
    for k in scorers:
        a = np.array([b[k][0] for b in boots]); c = np.array([b[k][1] for b in boots])
        r = dict(scheme=tag, scorer=k, auc=pt[k][0], auc_lo=np.nanpercentile(a, 2.5), auc_hi=np.nanpercentile(a, 97.5),
                 ece=pt[k][1], ece_lo=np.nanpercentile(c, 2.5), ece_hi=np.nanpercentile(c, 97.5))
        for ref in REFS:
            da = np.array([b[ref][0] - b[k][0] for b in boots])
            r[f"dauc_{ref}_minus_scorer"] = pt[ref][0] - pt[k][0]; r[f"dauc_{ref}_lo"] = np.nanpercentile(da, 2.5); r[f"dauc_{ref}_hi"] = np.nanpercentile(da, 97.5)
        r.update(base_rate=float(y.mean()), n_runs=len(y), n_instances=len(uk), **(extra or {}))
        rows.append(r)
    return rows


def evaluate_ranges(te, P, tag, rng):
    """DESIGN 7.4 item 1: pooled (all budgets), within each budget, pooled restricted to budgets with held-out base rate of y in [0.1, 0.9]."""
    rows = [dict(r, range="pooled_all", b_idx=-1, n_budgets=te.b_idx.nunique()) for r in evaluate(te, P, tag, rng)]
    br = te.groupby("b_idx").y.mean()
    keep = br[(br >= 0.1) & (br <= 0.9)].index.values
    for b in sorted(te.b_idx.unique()):
        m = (te.b_idx == b).values
        sub = te[m].reset_index(drop=True)
        rows += [dict(r, range="within_budget", b_idx=int(b), n_budgets=1) for r in
                 evaluate(sub, {k: P[k][m] for k in P}, tag, rng, BUDGET_SCORERS, NBOOT_BUDGET)]
    if len(keep):
        m = te.b_idx.isin(keep).values
        sub = te[m].reset_index(drop=True)
        rows += [dict(r, range="pooled_restricted_base_0.1_0.9", b_idx=-1, n_budgets=len(keep)) for r in evaluate(sub, {k: P[k][m] for k in P}, tag, rng)]
    return rows


def main(ests):
    cells = sorted(os.path.basename(f)[:-4] for f in glob.glob(f"{WORK}/scores/*.npz"))
    cells = [c for c in cells if c.split("_")[0] in ("pima", "acs", "german")]
    rng = np.random.default_rng(99)
    rows = []; preds = []
    for e in ests:
        df = pd.concat([build(c, e) for c in cells], ignore_index=True)
        dsets = sorted(df.dataset.unique())
        # LODO
        if len(dsets) >= 2:
            tests = []
            for D in dsets:
                te = df[df.dataset == D].reset_index(drop=True); P = fit_predict(df[df.dataset != D], te)
                rows += [dict(estimator=e, heldout=D, **r) for r in evaluate_ranges(te, P, "LODO", rng)]
                tests.append(pd.DataFrame({k: v for k, v in P.items()}).assign(dataset=D, model=te.model, instance=te.instance, repeat=te.repeat, b_idx=te.b_idx, y=te.y))
            preds.append(pd.concat(tests).assign(estimator=e, scheme="LODO"))
        # leave-one-model-class-out (fit on the other three classes, all datasets)
        mods = sorted(df.model.unique())
        if len(mods) >= 2:
            tests = []
            for M_ in mods:
                te = df[df.model == M_].reset_index(drop=True); P = fit_predict(df[df.model != M_], te)
                rows += [dict(estimator=e, heldout=M_, **r) for r in evaluate_ranges(te, P, "LOMO", rng)]
                tests.append(pd.DataFrame({k: v for k, v in P.items()}).assign(dataset=te.dataset, model=te.model, instance=te.instance, repeat=te.repeat, b_idx=te.b_idx, y=te.y))
            preds.append(pd.concat(tests).assign(estimator=e, scheme="LOMO"))
        # within-dataset 2-fold by instance parity
        for D in dsets:
            sub = df[df.dataset == D]; fold = (sub.instance % 2).values
            Ps = []; tes = []
            for f in (0, 1):
                tr, te = sub[fold != f], sub[fold == f].reset_index(drop=True)
                Ps.append(fit_predict(tr, te)); tes.append(te)
            te = pd.concat(tes, ignore_index=True); P = {k: np.concatenate([p[k] for p in Ps]) for k in Ps[0]}
            rows += [dict(estimator=e, heldout=D, **r) for r in evaluate_ranges(te, P, "within_dataset_2fold", rng)]
            preds.append(pd.DataFrame(P).assign(dataset=te.dataset, model=te.model, instance=te.instance, repeat=te.repeat, b_idx=te.b_idx, y=te.y, estimator=e, scheme="within_dataset_2fold"))
    os.makedirs(f"{WORK}/cert", exist_ok=True)
    for e in ests:
        pd.DataFrame([r for r in rows if r["estimator"] == e]).to_csv(f"{WORK}/cert/part_{e}.csv", index=False)
        pd.concat([p_ for p_ in preds if (p_.estimator == e).all()]).to_parquet(f"{WORK}/cert/predictions_{e}.parquet", index=False)


def merge():
    R_ = pd.concat([pd.read_csv(f"{WORK}/cert/part_{e}.csv") for e in EST], ignore_index=True)
    R_.to_csv(f"{OUT}/cert_auc_ece.csv", index=False)
    pd.concat([pd.read_parquet(f"{WORK}/cert/predictions_{e}.parquet") for e in EST], ignore_index=True).to_parquet(f"{WORK}/cert/predictions.parquet", index=False)
    pd.set_option("display.width", 250)
    print(R_.query("scheme=='LODO' and range=='pooled_all'")[["estimator", "heldout", "scorer", "auc", "auc_lo", "auc_hi", "ece", "base_rate"]].round(3).to_string())


if __name__ == "__main__":
    if sys.argv[1:] == ["merge"]:
        merge()
    else:
        main(sys.argv[1:] or list(EST))
