"""Setting-level verdicts (DESIGN.md §2). usage: summarize.py [cell ...]  (default: all scored cells)
-> results/verdicts.csv (one row per dataset, model, estimator, claim, budget, instance set, tau)
   results/operating_points.csv"""
import os, sys, glob
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from metrics import BINARY, VERDICT_CLAIMS

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.environ.get("SHAPSTAB_OUT", os.path.join(os.path.dirname(__file__), "..", "results"))
EST = ("ks", "ks_cl", "perm", "lib")
CLAIMS = ["top1", "top3set", "top5set", "rank3rbo", "rank3exact", "sign", "signall", "l2ok10", "agree2_top1", "agree2_top3set",
          "top3kappa", "top3ov", "relL2"]  # last three: descriptive means, no verdict
TAUS = (0.8, 0.9, 0.95)
DESCR = ("top3kappa", "top3ov", "relL2")
NB = 2000


def inst_reliability(x, claim):
    """x (inst, R, B) scores -> per-instance reliability (inst, B)."""
    n = np.sum(~np.isnan(x), axis=1)
    s = np.nansum(x, axis=1)
    if claim in BINARY or claim.startswith("agree2"):
        r = (s + 1) / (n + 2)
    else:
        r = s / np.maximum(n, 1)
    r[n == 0] = np.nan
    return r


def boot_idx(n, rng):
    return rng.integers(0, n, size=(NB, n))


def main(cells):
    rows = []; ops = []
    for cell in cells:
        ds, model = cell.split("_")
        z = np.load(f"{WORK}/scores/{cell}.npz")
        budgets = z["budgets"]
        rng = np.random.default_rng(12345)
        for e in EST:
            if f"n__{e}" not in z.files:
                continue
            nreal = z[f"n__{e}"]
            for claim in CLAIMS:
                key = f"{claim}__{e}"
                if key not in z.files:
                    continue
                r_all = inst_reliability(z[key], claim)  # (200, B)
                for sname, sl in (("pop", slice(0, 100)), ("strat", slice(100, 200))):
                    r = r_all[sl]
                    if r.shape[0] == 0:   # d-axis cells have the 100 population instances only
                        continue
                    bi = boot_idx(r.shape[0], np.random.default_rng(777))
                    mean_b = r[bi].mean(axis=1)  # (NB, B)
                    for tau in (TAUS if claim not in DESCR else (np.nan,)):
                        share = (r >= tau).mean(0)
                        share_b = (r[bi] >= tau).mean(axis=1)
                        mean = r.mean(0)
                        lo = np.nanpercentile(mean_b, 2.5, axis=0); hi = np.nanpercentile(mean_b, 97.5, axis=0)
                        slo = np.nanpercentile(share_b, 2.5, axis=0); shi = np.nanpercentile(share_b, 97.5, axis=0)
                        for b in range(len(budgets)):
                            ci = lo[b] >= tau; cii = share[b] >= 0.90
                            if claim in DESCR:
                                ci = cii = False
                            lab = "descriptive" if claim in DESCR else "adequate" if (ci and cii) else ("adequate_on_average_not_on_subset" if ci else "not_adequate")
                            rows.append((ds, model, e, claim, b, int(budgets[b]), int(nreal[b]), sname, tau, mean[b], lo[b], hi[b],
                                         share[b], slo[b], shi[b], float((r[:, b] >= 0.8).mean()), bool(ci), bool(cii), lab))
    cols = ["dataset", "model", "est", "claim", "b_idx", "m_nominal", "n_units", "set", "tau", "mean", "mean_lo", "mean_hi",
            "share", "share_lo", "share_hi", "share_ge_0.8", "cond_i", "cond_ii", "label"]
    df = pd.DataFrame(rows, columns=cols)
    os.makedirs(OUT, exist_ok=True)
    df.to_csv(f"{OUT}/verdicts.csv", index=False)
    # operating points
    for (ds, model, e, claim, sname, tau), g in df.groupby(["dataset", "model", "est", "claim", "set", "tau"]):
        g = g.sort_values("b_idx")
        ok_ii = g["cond_ii"].values & ~np.isnan(g["mean"].values); adq = (g["label"] == "adequate").values
        # n_pairs == 0 rows have NaN mean: not eligible
        op_ii = int(g["m_nominal"].values[np.argmax(ok_ii)]) if ok_ii.any() else -1
        stable = -1
        for b in range(len(g)):
            if adq[b:].all():
                stable = int(g["m_nominal"].values[b]); break
        ops.append((ds, model, e, claim, sname, tau, op_ii, stable))
    pd.DataFrame(ops, columns=["dataset", "model", "est", "claim", "set", "tau", "op_ii_m", "op_stable_m"]).to_csv(
        f"{OUT}/operating_points.csv", index=False)


if __name__ == "__main__":
    cells = sys.argv[1:] or sorted(os.path.basename(f)[:-4] for f in glob.glob(f"{WORK}/scores/*.npz"))
    main(cells)
