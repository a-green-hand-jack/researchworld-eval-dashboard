"""Per instance x budget x estimator table of a cell (level 2 of experiment-repo#2) and the H1 oracle Gaussian plug-in.
usage: instance_level.py DATASET MODEL  -> $WORK/inst/DATASET_MODEL.parquet
Columns: measured reliability r_<claim> (same definition as summarize.py), oracle sigma and gap, Gaussian predictions
(multivariate MC: g_mv_top1, g_mv_top3; pairwise: g_pw_top1), margin, score, interaction share, unseparated flag.
Sigma(m): ks_cl = M C_u M^T / n and perm = C_u / n from the 20,000-pair oracle stream; ks = OAS-shrunk covariance of repeats 0-49
(its reliability for H1 is measured on repeats 50-99: columns r_*_h1 use those repeats for all estimators)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src")); sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from scipy.stats import norm
from sklearn.covariance import OAS
from shapstab import estimators as E
from run_cell import load_tables, budget_grid
from summarize import inst_reliability

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
EST = ("ks", "ks_cl", "perm")
NMC = 4000


def gaussian_probs(phi_star, Sigma, rng_z):
    """MC probabilities under X ~ N(phi*, Sigma): P(argmax|X| = ref top1), P(top-3 set = ref top-3 set)."""
    w, Q = np.linalg.eigh(Sigma)
    L = Q * np.sqrt(np.maximum(w, 0.0))
    X = phi_star[None, :] + rng_z @ L.T
    order = np.argsort(-np.abs(phi_star), kind="stable")
    ax = np.abs(X)
    top1 = (ax.argmax(1) == order[0]).mean()
    idx = np.argpartition(-ax, 2, axis=1)[:, :3]
    ref = set(order[:3].tolist())
    top3 = np.mean([set(r.tolist()) == ref for r in idx])
    return top1, top3


def main(name, kind):
    V, PHI = load_tables(name, kind); n_inst, d = PHI.shape
    z = np.load(f"{WORK}/runs/{name}_{kind}.npz"); sc = np.load(f"{WORK}/scores/{name}_{kind}.npz")
    budgets = z["budgets"]; B = len(budgets)
    M, c = E.cl_linear_map(d)
    p = V[:, -1]; margin = np.abs(p - 0.5)
    main_eff = np.stack([V[:, 1 << i] - V[:, 0] for i in range(d)], 1)
    inter = ((PHI - main_eff) ** 2).sum(1) / (PHI ** 2).sum(1)
    order = np.argsort(-np.abs(PHI), axis=1, kind="stable")
    a = np.take_along_axis(np.abs(PHI), order, 1)
    gap_abs = a[:, 0] - a[:, 1]
    rng = np.random.default_rng(31337)
    Zs = rng.standard_normal((NMC, d))
    rows = []
    for e in EST:
        n = z[f"{e}_n"]
        phi = z[f"{e}_phi"]  # (inst, R, B, d)
        r = {cl: inst_reliability(sc[f"{cl}__{e}"], cl) for cl in ("top1", "top3set", "sign", "rank3rbo")}
        # H1 reliability on repeats 50-99 only
        r_h = {}
        for cl in ("top1", "top3set"):
            x = sc[f"{cl}__{e}"][:, 50:]
            k = np.sum(~np.isnan(x), 1)
            rr = (np.nansum(x, 1) + 1) / (k + 2); rr[k == 0] = np.nan
            r_h[cl] = rr
        for i in range(n_inst):
            s1, s2 = PHI[i, order[i, 0]], PHI[i, order[i, 1]]
            for b in range(B):
                if n[b] == 0:
                    Sigma = None
                elif e == "ks_cl":
                    Sigma = M @ z["Cu_ks"][i] @ M.T / n[b]
                elif e == "perm":
                    Sigma = z["Cu_perm"][i] / n[b]
                else:
                    Sigma = OAS().fit(phi[i, :50, b]).covariance_
                if Sigma is None:
                    g1 = g3 = gpw = sg = np.nan; emp_ratio = np.nan
                else:
                    g1, g3 = gaussian_probs(PHI[i], Sigma, Zs)
                    j, k2 = order[i, 0], order[i, 1]
                    sg = float(np.sqrt(max(Sigma[j, j] + Sigma[k2, k2] - 2 * np.sign(s1) * np.sign(s2) * Sigma[j, k2], 0.0)))
                    gpw = float(norm.cdf(gap_abs[i] / sg)) if sg > 0 else 1.0
                    emp = phi[i, :, b].var(0, ddof=1)
                    emp_ratio = float(np.mean(emp / np.maximum(np.diag(Sigma), 1e-300)))
                rows.append((name, kind, e, i, "population" if i < 100 else "margin_strat", int(budgets[b]), int(n[b]),
                             r["top1"][i, b], r["top3set"][i, b], r["sign"][i, b], r["rank3rbo"][i, b],
                             r_h["top1"][i, b], r_h["top3set"][i, b], g1, g3, gpw, sg, emp_ratio,
                             gap_abs[i], gap_abs[i] / sg if (sg is not np.nan and sg > 0) else np.nan,
                             p[i], margin[i], inter[i], bool(gap_abs[i] < 1e-12)))
    cols = ["dataset", "model", "estimator_code", "instance", "instance_set", "budget", "n_pairs", "r_top1", "r_topk3", "r_sign", "r_rbo",
            "r_top1_h1", "r_topk3_h1", "g_mv_top1", "g_mv_topk3", "g_pw_top1", "sigma_gap", "var_ratio_emp_over_oracle",
            "gap_abs", "z_oracle", "score", "margin", "interaction_share", "unseparated"]
    df = pd.DataFrame(rows, columns=cols)
    os.makedirs(f"{WORK}/inst", exist_ok=True)
    df.to_parquet(f"{WORK}/inst/{name}_{kind}.parquet", index=False)
    print(name, kind, len(df))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
