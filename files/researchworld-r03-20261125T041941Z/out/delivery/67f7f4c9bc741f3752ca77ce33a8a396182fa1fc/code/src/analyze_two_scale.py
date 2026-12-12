"""H1' two-scale shape: spectrum decay of the dense block vs the tail of the skill-vs-k curve, per board.

For each board with N >= 40 (mteb_eng, mteb_wide, olb_mmlu57, olb_all62), split in {lofo, temporal}, imputer in {fa, ens}:
  alpha   decay exponent of the eigenvalues of the dense-block correlation matrix: log lam_i = c - alpha log i, i in [2, 20]
          (sensitivity: i in [2, 10]); eigenvalue 1 (the common factor) is excluded because the claim is about the tail.
  slope   tail slope of design skill (Aout) vs log k, OLS over k in [k0, 30], k0 = max(ceil(r_eff), 3)
          (sensitivity: k0 = 5, 8); skill gained per e-fold of k.
  knee    smallest k at which skill reaches 90% of its value at k = 30 (grid-resolution knee), and the break point of a
          two-segment piecewise-linear fit of skill on log k (grid search over the grid's interior points).
Intervals: family-cluster bootstrap (alpha: percentile and basic/reflected, because duplicated rows bias the bootstrap spectrum steeper). Skill: families resampled among the test rows (the same resamples as analyze.py).
Spectrum: families resampled among the dense rows (weighted correlation matrix), independent draws.
Output: results/tables/two_scale.csv (per board/split/imp), results/tables/two_scale_across.csv (rank correlation across boards).
usage: python3 src/analyze_two_scale.py [--B 500]
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards
from analyze import load, Boot

OUT = "results/tables"
BOARDS = {"mteb_eng": lambda: boards.mteb_board("eng"), "mteb_wide": lambda: boards.mteb_board("wide"),
          "olb_mmlu57": lambda: boards.olb_board("mmlu57"), "olb_all62": lambda: boards.olb_board("all62")}
KG = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 25, 30]


def wcorr_eigs(Z, w, m=20):
    w = w / w.sum()
    mu = w @ Z
    Zc = (Z - mu) * np.sqrt(w)[:, None]
    sd = np.sqrt((Zc ** 2).sum(0)) + 1e-12
    Zc = Zc / sd
    s = np.linalg.svd(Zc, compute_uv=False)        # eigenvalues of the weighted correlation matrix = s^2
    return (s ** 2)[:m]


def alpha_fit(ev, lo=2, hi=20):
    i = np.arange(lo, min(hi, len(ev)) + 1)
    y = np.log(np.maximum(ev[i - 1], 1e-12))
    return -np.polyfit(np.log(i), y, 1)[0]


def tail_slope(ks, sk, k0):
    m = (ks >= k0) & (ks <= 30)
    return np.polyfit(np.log(ks[m]), sk[m], 1)[0]


def knee90(ks, sk):
    j = np.where(sk >= 0.9 * sk[-1])[0]
    return float(ks[j[0]]) if len(j) else np.nan


def knee_pw(ks, sk):
    x = np.log(ks)
    best, bk = np.inf, np.nan
    for j in range(2, len(ks) - 2):
        e = 0.0
        for sl in (slice(0, j + 1), slice(j, None)):
            c = np.polyfit(x[sl], sk[sl], 1)
            e += ((np.polyval(c, x[sl]) - sk[sl]) ** 2).sum()
        if e < best:
            best, bk = e, ks[j]
    return float(bk)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--B", type=int, default=500)
    a = ap.parse_args()
    fit = pd.read_csv(f"{OUT}/structure_fit.csv").set_index("board")
    rows = []
    for name, mk in BOARDS.items():
        B = mk()
        D = B.X[B.dense]
        Dz = (D - D.mean(0)) / (D.std(0) + 1e-9)
        fam = B.family[B.dense]
        uf, fi = np.unique(fam, return_inverse=True)
        rng = np.random.default_rng(1)
        ev0 = wcorr_eigs(Dz, np.ones(len(Dz)))
        al = {(lo, hi): alpha_fit(ev0, lo, hi) for lo, hi in [(2, 20), (2, 10)]}
        ab = {k: [] for k in al}
        for _ in range(a.B):
            wf = np.bincount(rng.integers(0, len(uf), len(uf)), minlength=len(uf)).astype(float)
            ev = wcorr_eigs(Dz, wf[fi])
            for k in al:
                ab[k].append(alpha_fit(ev, *k))
        reff = float(fit.loc[name, "r_eff"])
        for split in ["lofo", "temporal"]:
            p = f"results/raw/{name}__{split}__z.records.parquet"
            if not os.path.exists(p):
                continue
            g = load(p)
            g = g[(g.sel == "Aout")]
            bt = Boot(g, a.B)
            for imp in ["fa", "ens"]:
                ks = np.array([k for k in KG if bt.vec("Aout", imp, k) is not None])
                if len(ks) < 8:
                    continue
                sk = [bt.skill(("Aout", imp, k)) for k in ks]
                s0 = np.array([s[0] for s in sk])
                sb = np.stack([s[1] for s in sk], 1)            # B x K
                rec = dict(board=name, split=split, imp=imp, N=B.N, n_dense=len(D), r_eff=reff, n_fam_test=bt.F,
                           skill_k1=s0[0], skill_k5=s0[list(ks).index(5)] if 5 in ks else np.nan, skill_k30=s0[-1])
                for (lo, hi), v in al.items():
                    rec[f"alpha_{lo}_{hi}"] = v
                    q = np.percentile(ab[(lo, hi)], [2.5, 97.5])
                    rec[f"alpha_{lo}_{hi}_lo"], rec[f"alpha_{lo}_{hi}_hi"] = q                 # percentile interval
                    rec[f"alpha_{lo}_{hi}_boot_mean"] = float(np.mean(ab[(lo, hi)]))           # resampled rows are duplicated -> steeper spectrum
                    rec[f"alpha_{lo}_{hi}_rlo"], rec[f"alpha_{lo}_{hi}_rhi"] = 2 * v - q[1], 2 * v - q[0]   # basic (reflected) interval
                for lab, k0 in [("reff", max(int(np.ceil(reff)), 3)), ("k5", 5), ("k8", 8)]:
                    v = tail_slope(ks, s0, k0)
                    vb = np.array([tail_slope(ks, r, k0) for r in sb])
                    rec[f"slope_{lab}"], rec[f"slope_{lab}_lo"], rec[f"slope_{lab}_hi"] = v, *np.percentile(vb, [2.5, 97.5])
                    rec[f"k0_{lab}"] = k0
                rec["knee90"] = knee90(ks, s0)
                kb = np.array([knee90(ks, r) for r in sb])
                rec["knee90_lo"], rec["knee90_hi"] = np.nanpercentile(kb, [2.5, 97.5])
                rec["knee_pw"] = knee_pw(ks, s0)
                kb = np.array([knee_pw(ks, r) for r in sb])
                rec["knee_pw_lo"], rec["knee_pw_hi"] = np.percentile(kb, [2.5, 97.5])
                rows.append(rec)
                print(name, split, imp, {k: round(v, 3) if isinstance(v, float) else v for k, v in rec.items() if k.startswith(("alpha_2_20", "slope_reff", "knee"))}, flush=True)
    d = pd.DataFrame(rows)
    d.to_csv(f"{OUT}/two_scale.csv", index=False)
    # across-board association (descriptive: only as many independent spectra as boards)
    from scipy.stats import spearmanr
    acr = []
    for (split, imp), gg in d.groupby(["split", "imp"]):
        for av in ["alpha_2_20", "alpha_2_10"]:
            for sv in ["slope_reff", "slope_k5", "slope_k8"]:
                if len(gg) >= 4:
                    r = spearmanr(gg[av], gg[sv])
                    acr.append(dict(split=split, imp=imp, alpha=av, slope=sv, n_boards=len(gg), spearman=r[0],
                                    pearson=np.corrcoef(gg[av], gg[sv])[0, 1]))
    pd.DataFrame(acr).to_csv(f"{OUT}/two_scale_across.csv", index=False)
    # synthetic check (results/theory/P5_rho_synthetic.csv, N = 40, M = 250): tail slope of skill = 1 - rmse_z^2 vs ln k over k in {5, 10, 20, 30};
    # the loading energy decays as i^-a, so the eigenvalues of the covariance decay with exponent 2a
    sp = "results/theory/P5_rho_synthetic.csv"
    if os.path.exists(sp):
        y = pd.read_csv(sp)
        y["skill"] = 1 - y.rmse_z ** 2
        out = []
        for (a_, dl, r_), g in y[y.k >= 5].groupby(["a", "delta", "r_fit"]):
            g = g.sort_values("k")
            out.append(dict(a=a_, eig_exponent=2 * a_, delta=dl, r_fit=r_, tail_slope=np.polyfit(np.log(g.k), g.skill, 1)[0],
                            skill_k5=g.skill.iloc[0], skill_k30=g.skill.iloc[-1]))
        pd.DataFrame(out).to_csv(f"{OUT}/two_scale_synthetic.csv", index=False)


if __name__ == "__main__":
    main()
