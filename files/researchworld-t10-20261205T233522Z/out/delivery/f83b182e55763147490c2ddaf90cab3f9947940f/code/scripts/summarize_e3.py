"""Summarise raw E3 arrays (results/raw/e3/*.npz) -> results/e3_cell_summary.csv and results/e3_headline.csv.
Per (dataset, n, N, method, layer): coverage + Wilson 95% interval, mean width, paired width ratio to PPI++ (mean over
repetitions of w_method / w_ppipp; SE over repetitions: the repetition is the unit), validity flag
(lower Wilson bound >= 0.94).  Both arms must be valid for a width claim ('width_claim_ok').
Usage: python3 -I scripts/summarize_e3.py"""
import glob, os, csv, sys
import numpy as np
from scipy import stats

Z99 = stats.norm.ppf(0.995)


def wilson(k, R, z=1.959964):
    p = k / R; d = 1 + z * z / R
    c = (p + z * z / (2 * R)) / d; h = z * np.sqrt(p * (1 - p) / R + z * z / (4 * R * R)) / d
    return c - h, c + h


def main():
    rows, seen = [], {}
    cells = {(r["dataset"], int(r["n"]), int(r["N"]), r["learners"]): r for r in csv.DictReader(open("results/e3_cells.csv"))}
    for fn in sorted(glob.glob("results/raw/e3/*.npz"), key=lambda f: (f.endswith("_gbm.npz"), f)):  # full-R files first
        z = np.load(fn, allow_pickle=False)
        names = list(z["names"]); n, N = int(z["n"]), int(z["N"]); truth = float(z["truth"])
        ds = os.path.basename(fn).split("_" + str(n) + "_" + str(N) + "_")[0]
        R = z["theta"].shape[0]
        lk = os.path.basename(fn)[:-4].split("_" + str(n) + "_" + str(N) + "_")[1].replace("-", ";")
        assert (ds, n, N, lk) in cells and int(cells[(ds, n, N, lk)]["R"]) == R, (fn, R)
        hl = int(cells[(ds, n, N, lk)]["headline"])
        for layer in ("z", "t"):
            lo, hi = z["lo_" + layer], z["hi_" + layer]
            w = hi - lo
            cov = ((lo <= truth) & (truth <= hi))
            ip = names.index("ppipp"); ifr = names.index("ppipp_free")
            for j, m in enumerate(names):
                if m == "stratppi" and lk != "strat":  # RC6: the stratppi column of the full-list files is the superseded known-weights variance
                    continue
                k = cov[:, j].sum(); cl, ch = wilson(k, R)
                key = (ds, n, N, m, layer)
                if key in seen:  # baselines repeated in the gbm file (R=2000): same draws, so its reps are a prefix of the others
                    m_ = min(len(seen[key]), R); assert np.allclose(seen[key][:m_], w[:m_, j]), key
                    continue
                seen[key] = w[:, j].copy()
                # one inclusion rule for the paired ratios: repetitions whose PPI++ interval has zero width (all labeled Y equal,
                # a degenerate draw; alphafold/forest n=50, 1 of 10000 reps) are left out of the ratio; coverage counts all R reps.
                mp, mf = w[:, ip] > 0, w[:, ifr] > 0
                ratio = w[mp, j] / w[mp, ip]; ratio_fr = w[mf, j] / w[mf, ifr]
                Rr, Rf = len(ratio), len(ratio_fr)
                rows.append(dict(dataset=ds, n=n, N=N, R=R, headline=hl, file=os.path.basename(fn), method=m, layer=layer,
                                 coverage=k / R, cov_lo=cl, cov_hi=ch, valid=int(cl >= 0.94),
                                 mean_width=w[:, j].mean(), width_ratio_vs_ppipp=ratio.mean(),
                                 n_zero_width_ppipp=int((~mp).sum()), ratio_se=ratio.std(ddof=1) / np.sqrt(Rr),
                                 ratio_ci99_lo=ratio.mean() - Z99 * ratio.std(ddof=1) / np.sqrt(Rr),
                                 ratio_ci99_hi=ratio.mean() + Z99 * ratio.std(ddof=1) / np.sqrt(Rr),
                                 width_ratio_vs_ppipp_free=ratio_fr.mean(), ratio_free_se=ratio_fr.std(ddof=1) / np.sqrt(Rf),
                                 ratio_free_ci99_lo=ratio_fr.mean() - Z99 * ratio_fr.std(ddof=1) / np.sqrt(Rf),
                                 ratio_free_ci99_hi=ratio_fr.mean() + Z99 * ratio_fr.std(ddof=1) / np.sqrt(Rf),
                                 valid_ppipp=int(wilson(cov[:, ip].sum(), R)[0] >= 0.94),
                                 valid_ppipp_free=int(wilson(cov[:, ifr].sum(), R)[0] >= 0.94),
                                 mean_lam=float(np.nanmean(z["lam"][:, j])) if not np.all(np.isnan(z["lam"][:, j])) else np.nan))
    # tier: "judged" = the headline cell of the dataset (DESIGN s2; the C2b verdict rests only on these), "descriptive" = all others
    for r in rows:
        r["width_claim_ok"] = int(r["valid"] and r["valid_ppipp"])
        r["tier"] = "judged" if r["headline"] else "descriptive"
    keys = [(r["dataset"], r["n"], r["N"], r["method"], r["layer"]) for r in rows]
    assert len(keys) == len(set(keys)), "duplicate (dataset, n, N, method, layer) rows"
    with open("results/e3_cell_summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(len(rows), "rows")


if __name__ == "__main__":
    main()
