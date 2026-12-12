"""One cell = one graph instance x one design x a list of outcome models x a list of estimators, R paired repetitions
(same assignment and the same standard-normal noise vector for every estimator and outcome form in the cell)."""
import hashlib, subprocess
import numpy as np, pandas as pd
from .designs import Exposure, corners
from . import estimators as E
from .diagnostics import cv_scores

def stable_int(*parts):
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:8], "little") >> 1

def code_rev():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=__file__.rsplit("/", 2)[0]).decode().strip()
    except Exception:
        return "unknown"

LINEAR = set(E.FEATURES)

def run_cell(inst, design, outcomes, estimators, R, key, ci_for=(), B=200, ci_labels=None, ci_want=("hc", "cl", "bi", "bb"),
             gbm_factory=None, diag=()):
    """key: any tuple identifying the cell for seeding (graph instance, design, p, n, ...) -- NOT the outcome form, so
    forms/noise levels are paired within a cell. ci_for: linear estimators that also get standard errors, with
    `ci_labels` the cluster labels for cluster-robust / block-bootstrap (None: hc and iid bootstrap only)."""
    h = stable_int(*key)
    need2 = any(o.form == "twohop" for o in outcomes) or any(e in E.NEEDS2 for e in estimators)
    hu_corn = E.hu_corner_feats(inst) if "hu" in estimators else None
    corn = corners(inst, need2)
    gate = {o.label: o.gate(inst, corn) for o in outcomes}
    alpha = {o.label: o.baseline(inst) for o in outcomes}
    cbar = {(e, o.label): E.cbar_of(e, inst, corn, o) for e in estimators if e in LINEAR for o in outcomes}
    haj = {}
    for e in estimators:
        if e.startswith("hajek"): haj[e] = E.Hajek(inst, design, theta=float(e.split("_")[1]) if "_" in e else 1.0)
    rows = []
    for r in range(R):
        z = design.draw(inst.n, np.random.default_rng(np.random.SeedSequence([h, r, 0])))
        eps0 = np.random.default_rng(np.random.SeedSequence([h, r, 1])).standard_normal(inst.n)
        rngb = np.random.default_rng(np.random.SeedSequence([h, r, 2]))
        ex = Exposure(inst, z, need2)
        phis = {}
        for o in outcomes:
            y = o.mean(inst, ex, alpha[o.label]) + o.sigma * eps0
            for e in estimators:
                rec = {"rep": r, "outcome": o.label, "estimator": e, "gate": gate[o.label]}
                if e == "dim":
                    rec["est"] = E.dim(y, z)
                elif e in LINEAR:
                    pk = (e, o.label if e.startswith("oracle") else None)
                    if pk not in phis: phis[pk] = E.design_matrix(e, inst, ex, o)
                    Phi = phis[pk]; cb = cbar[(e, o.label)]
                    rec["L"] = E.leverage(Phi, cb)
                    if e in diag:   # C5a: extrapolation-CV / in-distribution CV score of this model class (stream 5)
                        rec["cv_ex"], rec["cv_in"] = cv_scores(Phi, y, ex.x, np.random.default_rng(np.random.SeedSequence([h, r, 5, sum(map(ord, e))])))
                    if e in ci_for:
                        rec.update(E.fit_linear(Phi, y, cb, labels=ci_labels, B=B, rng=rngb, want=ci_want))
                    else:
                        rec["est"] = E.fit_linear(Phi, y, cb, want=())["est"]
                elif e in haj:
                    rec["est"], rec["share_T"], rec["share_C"] = haj[e](y, ex)
                elif e == "hu":
                    rec["est"], rec["n_sel"] = E.hu_fit(inst, z, y, hu_corn, seed=int(h % 2**31) + r)
                elif e in ("yu", "yu_pilot"):
                    # Yu et al. (2022), baseline-corrected estimator (1/p)(mean y - mean baseline); equal marginals p assumed.
                    # 'yu': exact population-average baseline; 'yu_pilot': baseline mean from a pre-period sample of 200 units
                    # observed with the same noise level (fresh noise, stream 3).
                    base = float(np.mean(o.mean(inst, corn[0], alpha[o.label])))
                    if e == "yu_pilot":
                        rp = np.random.default_rng(np.random.SeedSequence([h, r, 3])); idx = rp.choice(inst.n, 200, replace=False)
                        base = float(np.mean(alpha[o.label][idx] + o.sigma * rp.standard_normal(200)))
                    rec["est"] = (float(np.mean(y)) - base) / design.p
                elif gbm_factory is not None and e.startswith(("gbm", "tree", "gcn")):   # E2 learners (stream 4)
                    rec["est"] = gbm_factory(e, int(stable_int(h, r, 4, o.label, e) % 2**31))(inst, ex, y, corn)
                else:
                    raise ValueError(e)
                rows.append(rec)
    df = pd.DataFrame(rows)
    df["err"] = df["est"] - df["gate"]
    return df

def summarize(df, by=("outcome", "estimator")):
    """bias, SD, RMSE with MC standard errors (delta method for RMSE), coverage where se columns exist."""
    out = []
    for k, g in df.groupby(list(by)):
        e = g["err"].dropna().values; R = len(e)
        if R < 2: continue
        rmse = np.sqrt(np.mean(e ** 2))
        rec = dict(zip(by, k if isinstance(k, tuple) else (k,)))
        rec.update(R=R, n_nan=len(g) - R, bias=e.mean(), bias_se=e.std(ddof=1) / np.sqrt(R), sd=e.std(ddof=1), rmse=rmse,
                   rmse_se=np.sqrt(np.var(e ** 2, ddof=1) / R) / (2 * rmse) if rmse > 0 else np.nan, gate=g["gate"].iloc[0])
        for s in [c for c in g.columns if c.startswith("se_")]:
            cov = (np.abs(g["err"]) <= 1.96 * g[s]).mean()
            rec["cov_" + s[3:]] = cov; rec["width_" + s[3:]] = 2 * 1.96 * g[s].mean()
        if "L" in g: rec["L_mean"] = g["L"].mean()
        out.append(rec)
    return pd.DataFrame(out)
