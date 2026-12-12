"""Replication harness: draw search sets S from the search universe U, run a search procedure, apply reporting protocols,
compare with truth theta = accuracy of the selected config on the held-out truth items T (never touched by search/report)."""
import numpy as np, pandas as pd
from scipy import integrate, stats as st
import searches as sr, protocols as pr

def _emax_exact(K):
    f = lambda x: x * K * st.norm.pdf(x) * st.norm.cdf(x) ** (K - 1)
    return integrate.quad(f, -8, 8, limit=200)[0]

_GRID = np.exp(np.linspace(0, np.log(400), 300)); _TAB = np.array([_emax_exact(k) for k in _GRID])

def exp_max_normal(K):
    """E[max of K iid N(0,1)], continuous in K >= 1 (interpolated on a table of the exact integral)."""
    return float(np.interp(max(float(K), 1.0), _GRID, _TAB))

def trace_diag(tr):
    """trace-only diagnostics: SE of the winner, tau (EB spread of true quality), K_eff (participation ratio of the error correlation), E."""
    m, se, res, cnt = pr.stats(tr)
    E = len(m)
    out = dict(E=E, se_sel=se[tr.sel], mean_se=float(se.mean()))
    if E < 3 or tr.obs.sum() != tr.obs.size:
        out.update(tau=np.nan, Keff=float(E), Keff_ic=float(E), se_idio_sel=float(se[tr.sel])); return out
    n = cnt.max()
    C = (res @ res.T) / (n * (n - 1.0))
    d = np.sqrt(np.diag(C)); z = d < 1e-12            # configs with zero item variance on S (all right / all wrong): treated as uncorrelated with the rest
    d = np.where(z, 1.0, d); Cr = C / np.outer(d, d); Cr[z, :] = 0; Cr[:, z] = 0; Cr[z, z] = 1.0
    ev = np.clip(np.linalg.eigvalsh(Cr), 0, None)
    Keff = ev.sum() ** 2 / (ev ** 2).sum()
    noise = (np.trace(C) - C.sum() / E) / (E - 1)
    tau2 = max(np.var(m, ddof=1) - noise, 0.0)
    # post hoc (DESIGN 16): item-centred quantities.  Keff_ic = participation ratio of the correlation of the double-centred residuals (item mean over the evaluated configs removed);
    # se_idio_sel = SE of the selected config without the error component shared by all configs (s_c^2 = mean off-diagonal of C)
    ri = res - res.mean(0, keepdims=True)
    Ci = (ri @ ri.T) / (n * (n - 1.0))
    di = np.sqrt(np.diag(Ci)); zi = di < 1e-12
    di = np.where(zi, 1.0, di); Cri = Ci / np.outer(di, di); Cri[zi, :] = 0; Cri[:, zi] = 0; Cri[zi, zi] = 1.0
    evi = np.clip(np.linalg.eigvalsh(Cri), 0, None)
    sc2 = (C.sum() - np.trace(C)) / (E * (E - 1.0))
    out.update(tau=float(np.sqrt(tau2)), Keff=float(Keff), Keff_ic=float(evi.sum() ** 2 / (evi ** 2).sum()), se_idio_sel=float(np.sqrt(max(C[tr.sel, tr.sel] - sc2, 1e-12))))
    return out

def predictors(tr, diag):
    """predicted optimism (reported - truth) of the winner from the trace; three predictors."""
    s = diag["se_sel"]; E = diag["E"]
    p_iid = s * exp_max_normal(E)                                       # iid Gaussian extreme value, no spread
    ke = max(diag["Keff"], 1.0) if np.isfinite(diag["Keff"]) else float(E)
    tau = diag["tau"] if np.isfinite(diag["tau"]) else 0.0
    p_keff = s * exp_max_normal(ke) / np.sqrt(1 + (tau / s) ** 2)          # K_eff law
    p_kspread = s * exp_max_normal(E) / np.sqrt(1 + (tau / s) ** 2)       # same spread factor, K instead of K_eff
    return p_iid, p_keff, p_kspread

def predictors_ic(tr, diag):
    """post hoc (DESIGN 16): the K_eff law with the item-centred K_eff (same SE), and with item-centred K_eff and idiosyncratic SE."""
    s, si, E = diag["se_sel"], diag["se_idio_sel"], diag["E"]
    ke = max(diag["Keff_ic"], 1.0) if np.isfinite(diag["Keff_ic"]) else float(E)
    tau = diag["tau"] if np.isfinite(diag["tau"]) else 0.0
    return s * exp_max_normal(ke) / np.sqrt(1 + (tau / s) ** 2), si * exp_max_normal(ke) / np.sqrt(1 + (tau / si) ** 2)

def cv_protocols(rng, R, S, K, search, alpha, folds=5, **kw):
    """cross-fitting: search on k-1 folds, score the winner on the left-out fold; estimate = mean held-out score;
    Tibshirani-Tibshirani bias-corrected naive: only for full-matrix random search (uses configs evaluated on all folds)."""
    S = rng.permutation(S); parts = np.array_split(S, folds)
    held = []
    for k in range(folds):
        tr_idx = np.concatenate([parts[q] for q in range(folds) if q != k])
        tr = search(rng, R, tr_idx, K, **kw)
        held.append(R[tr.E[tr.sel], parts[k]].mean())
    held = np.array(held)
    est = held.mean(); se = held.std(ddof=1) / np.sqrt(folds)
    return est, se

def run_cell(R, T, rng, n, K, procedure, nrep, alphas=(0.1,), protos=("naive", "bonferroni", "maxt", "akm_cond", "akm_hybrid", "eb", "holdout", "crossfit", "tt", "ladder"),
             F=None, holdout_frac=0.3, folds=5, B=500, extra=None):
    """R: [Kp, N_U] search universe 0/1, T: [Kp, N_T] truth items.  Returns a DataFrame of one row per (replicate, protocol)."""
    theta = T.mean(1)
    search = dict(random=sr.random_search, sh=sr.successive_halving, adaptive=lambda rng, R, S, K: sr.adaptive_proposal(rng, R, S, K, F))[procedure]
    rows = []
    NU = R.shape[1]
    for rep in range(nrep):
        S = rng.choice(NU, size=n, replace=False)
        tr = search(rng, R, S, K)
        c = tr.E[tr.sel]; th = theta[c]
        diag = trace_diag(tr); pred = predictors(tr, diag); pred_ic = predictors_ic(tr, diag)
        tt = pr.tt_bias(tr, rng) if not tr.adaptive or procedure == "adaptive" else np.nan
        if procedure == "sh": tt = np.nan
        base = dict(rep=rep, pred_tt=tt, n=n, K=K, proc=procedure, theta=th, gap_naive=pr.stats(tr)[0][tr.sel] - th, Keff=diag["Keff"], tau=diag["tau"],
                    se_sel=diag["se_sel"], pred_iid=pred[0], pred_keff=pred[1], pred_kspread=pred[2],
                    Keff_ic=diag["Keff_ic"], se_idio_sel=diag["se_idio_sel"], pred_keff_ic=pred_ic[0], pred_keff_ic_idio=pred_ic[1],
                    spread_true=float(theta[tr.E].std()), best_theta=float(theta[tr.E].max()))
        for a in alphas:
            for p in protos:
                if p == "naive": o = pr.naive(tr, a)
                elif p == "bonferroni": o = pr.bonferroni(tr, a)
                elif p == "maxt": o = pr.maxt(tr, a, rng, B)
                elif p in ("akm_cond", "akm_hybrid", "eb") and not tr.obs.all(): continue   # partial traces (successive halving): not defined
                elif p == "akm_cond": o = pr.akm(tr, a, rng, False, B)
                elif p == "akm_hybrid": o = pr.akm(tr, a, rng, True, B)
                elif p == "eb": o = pr.eb_shrink(tr, a)
                elif p == "tt":
                    if np.isnan(tt): continue
                    pt = pr.stats(tr)[0][tr.sel] - tt; o = dict(point=pt, lo2=np.nan, hi2=np.nan, lo1=np.nan)
                elif p == "ladder":
                    if procedure != "random": continue
                    pt, j = pr.ladder(tr, n); o = dict(point=pt, lo2=np.nan, hi2=np.nan, lo1=np.nan)
                    rows.append(dict(base, alpha=a, protocol=p, deployed_theta=theta[tr.E[j]], deployed_cfg=int(tr.E[j]), **o)); continue
                elif p == "holdout":
                    nh = int(round(holdout_frac * n)); perm = rng.permutation(S); Sh, Ss = perm[:nh], perm[nh:]
                    t2 = search(rng, R, Ss, K); c2 = t2.E[t2.sel]; x = R[c2, Sh].astype(float)
                    m = x.mean(); se = max(x.std(ddof=1) / np.sqrt(nh), 1e-6); z2, z1 = st.norm.ppf(1 - a / 2), st.norm.ppf(1 - a)
                    o = dict(point=m, lo2=m - z2 * se, hi2=m + z2 * se, lo1=m - z1 * se)
                    rows.append(dict(base, alpha=a, protocol=p, deployed_theta=theta[c2], deployed_cfg=int(c2), **o)); continue
                elif p == "crossfit":
                    est, se = cv_protocols(rng, R, S, K, search, a, folds)
                    z2, z1 = st.norm.ppf(1 - a / 2), st.norm.ppf(1 - a)
                    o = dict(point=est, lo2=est - z2 * se, hi2=est + z2 * se, lo1=est - z1 * se)
                rows.append(dict(base, alpha=a, protocol=p, deployed_theta=th, deployed_cfg=int(c), **o))
    df = pd.DataFrame(rows)
    df["err"] = df.point - df.deployed_theta
    df["cover2"] = ((df.lo2 <= df.deployed_theta) & (df.deployed_theta <= df.hi2)).astype(float).where(df.lo2.notna())
    df["cover1"] = (df.lo1 <= df.deployed_theta).astype(float).where(df.lo1.notna())
    df["width2"] = df.hi2 - df.lo2
    return df
