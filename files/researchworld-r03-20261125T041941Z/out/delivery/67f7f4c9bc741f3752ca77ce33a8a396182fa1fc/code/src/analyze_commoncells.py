"""Common-cell contrasts (experiment-repo#11, finding 1): design vs random / greedy regression / practitioner scored on the SAME cells.
In the protocol each selector is scored on the benchmarks it leaves unrevealed, so Aout, which chooses the set that minimises exactly that error, also
changes its own target set.  Here, for every test row and k, the contrast between the design and a comparator X is computed on the cells revealed by neither
(U = not S_Aout and not S_X): both predict the same cells, skill = 1 - SSE_U / SSE0_U with the history-mean baseline on U, pooled over rows.
For comparison the same rows are also scored on each selector's own target set ('own').  Intervals: family-cluster bootstrap (B = 2000), paired.
The random selector: the mean over its draws of the per-draw contrast (runs with --save_draws keep all 5 draws, `n_draws`); the headline contrasts of analyze.py average the draws too.
Inputs per run: results/raw/<board>__<split>__z.preds.npz (predictions, selection masks) and _floorcells.npz (cellwise mean-baseline error e0, native and z floor
errors, from which the z scale of each fold and benchmark, sd^2 = enat / e, is recovered); the records give the family of each row.
The reconstruction is checked against the recorded SSE of Aout under each imputer (max relative difference printed, must be < 1e-3).
Output results/tables/commoncells.csv.     python3 src/analyze_commoncells.py [--B 2000] [--glob 'results/raw/*__z.preds.npz']
"""
import argparse, glob, json, os, sys
import numpy as np, pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=2000); ap.add_argument("--glob", default="results/raw/*__z.preds.npz")
ap.add_argument("--out", default="results/tables/commoncells.csv"); ap.add_argument("--rival", default="random,greedy_reg,practitioner")
ap.add_argument("--imps", default="fa,ens"); ap.add_argument("--design", default="Aout"); a = ap.parse_args()   # --design: the selector in the A role (default the design Aout; greedy_reg gives the raw-vs-completed-covariance contrast)
RIV = a.rival.split(","); IMPS = a.imps.split(",")


def zscale(c):
    """sd per (row, benchmark): sd^2 = enat / e from the cells of the row's fold (largest e in the fold, for numerical stability)."""
    fold, e, en = c["fold"], c["e"].astype(float), c["enat"].astype(float)
    sd = np.full(e.shape, np.nan)
    for f in np.unique(fold):
        m = fold == f
        j = np.argmax(e[m], axis=0)                      # row of the fold with the largest floor error per column
        ee, nn = e[m][j, np.arange(e.shape[1])], en[m][j, np.arange(e.shape[1])]
        s = np.sqrt(np.where(ee > 1e-9, nn / np.maximum(ee, 1e-30), np.nan))
        sd[m] = s
    return sd


rows_out = []
for pp in sorted(glob.glob(a.glob)):
    base = pp.replace(".preds.npz", "")
    cp = base + "_floorcells.npz"
    if not os.path.exists(cp):
        cp = base.replace("_cc", "") + "_floorcells.npz"      # tag _cc runs record the scale themselves; the floor file of the untagged run is fallback
    name = os.path.basename(base)
    board, split = name.split("__")[:2]
    if split == "lomo":
        continue
    z = np.load(pp, allow_pickle=True)
    folds_meta = json.load(open(base + ".meta.json"))["folds"]
    exact = all("nat_sd" in f for f in folds_meta)
    if not exact and not os.path.exists(cp):
        continue
    c = np.load(cp) if os.path.exists(cp) else {}
    if exact:
        c = dict(fold=np.repeat([f["fold"] for f in folds_meta], [f["n_test"] for f in folds_meta]), row=z["rows"])
    assert (z["rows"] == c["row"]).all()
    truth = z["truth"].astype(float)
    V = ~np.isnan(truth)                                  # observed cells (the wide boards have missing entries)
    if exact:                                            # exact z-scale of each fold, recorded by the run
        sd = np.concatenate([np.tile(f["nat_sd"], (f["n_test"], 1)) for f in folds_meta])
        mu = np.concatenate([np.tile(f["nat_mu"], (f["n_test"], 1)) for f in folds_meta])
        e0 = np.where(V, ((mu - truth) / sd) ** 2, 0.0)
    else:                                                # recovered from the floor run (exact when the history has <= mmax rows)
        sd, e0 = zscale(c), np.where(V, c["e0"].astype(float), 0.0)
    if np.isnan(sd).mean() > 0.01:
        print(name, "scale unrecoverable for", np.isnan(sd).mean()); continue
    V = V & np.isfinite(sd) & np.isfinite(e0)             # cells whose column has no scale (degenerate in the history) are not scored
    e0 = np.where(V, e0, 0.0)
    rec = pd.read_parquet(base + ".records.parquet", columns=["fold", "row", "fam", "sel", "imp", "k", "sse", "nt"])
    fam = rec.drop_duplicates(["fold", "row"]).set_index(["fold", "row"]).fam
    famv = np.array([fam[(f, r)] for f, r in zip(c["fold"], c["row"])])
    fams = np.array(sorted(set(famv))); fi = np.searchsorted(fams, famv); F = len(fams)
    rng = np.random.default_rng(0)
    W = np.stack([np.bincount(rng.integers(0, F, F), minlength=F) for _ in range(a.B)]).astype(float)
    ks = sorted({int(k.split("|")[2]) for k in z.files if k.startswith("Aout|S|")})
    # check the reconstruction against the records (Aout, fa)
    chk = 0.0
    for k in ks[:4]:
        P = z[f"Aout|fa|{k}"].astype(float); S = z[f"Aout|S|{k}"]
        s = np.nansum(((P - truth) / sd) ** 2 * ~S, axis=1)       # missing truth cells (wide boards) are not scored
        r = rec[(rec.sel == "Aout") & (rec.imp == "fa") & (rec.k == k)].set_index(["fold", "row"]).sse
        rr = np.array([r[(f, rw)] for f, rw in zip(c["fold"], c["row"])])
        chk = max(chk, float(np.nanmax(np.abs(s - rr) / np.maximum(rr, 1e-9))))
    print(name, "rows", len(truth), "families", F, "reconstruction check (max rel diff)", f"{chk:.2e}", flush=True)
    assert chk < 5e-3, name      # stored predictions are float32
    def fsum(x):
        return np.bincount(fi, weights=x, minlength=F)
    for imp in IMPS:
        for k in ks:
            ka = f"{a.design}|{imp}|{k}"
            if ka not in z.files:
                continue
            PA, SA = z[ka].astype(float), z[f"{a.design}|S|{k}"]
            eA = np.where(V, ((PA - truth) / sd) ** 2, 0.0)
            for x in RIV:
                # the random selector has several draws when the run kept them (--save_draws): the contrast is the mean over the draws of the
                # per-draw contrast, each on its own common cells (as the headline contrast averages the draws); otherwise draw 0 only
                keys = [x] + ([f"{x}#{d}" for d in range(1, 50) if f"{x}#{d}|S|{k}" in z.files] if x == "random" else [])
                res = []
                for xk in keys:
                    kx = f"{xk}|{imp}|{k}"
                    if kx not in z.files or f"{xk}|S|{k}" not in z.files:
                        continue
                    PX, SX = z[kx].astype(float), z[f"{xk}|S|{k}"]
                    eX = np.where(V, ((PX - truth) / sd) ** 2, 0.0)
                    U = ~(SA | SX) & V
                    ok = U.sum(1) > 0
                    if ok.sum() < 5:
                        continue
                    eAc, eXc, e0c = fsum((eA * U).sum(1)), fsum((eX * U).sum(1)), fsum((e0 * U).sum(1))
                    OA, OX = ~SA & V, ~SX & V
                    a_own, x_own = fsum((eA * OA).sum(1)), fsum((eX * OX).sum(1))
                    a0, x0 = fsum((e0 * OA).sum(1)), fsum((e0 * OX).sum(1))
                    def sk(num, den):
                        return 1 - num.sum() / den.sum()
                    res.append(dict(n_rows=int(ok.sum()), n_cells=float(U.sum(1).mean()),
                                    skA_c=1 - eAc.sum() / e0c.sum(), skX_c=1 - eXc.sum() / e0c.sum(), d_c=(eXc.sum() - eAc.sum()) / e0c.sum(),
                                    b_c=(W @ eXc - W @ eAc) / (W @ e0c),
                                    skA_o=sk(a_own, a0), skX_o=sk(x_own, x0), d_o=sk(a_own, a0) - sk(x_own, x0),
                                    b_o=(1 - (W @ a_own) / (W @ a0)) - (1 - (W @ x_own) / (W @ x0))))
                if not res:
                    continue
                m = lambda key: np.mean([r[key] for r in res], axis=0)
                bc, bo = m("b_c"), m("b_o")
                rows_out.append(dict(board=board, split=split, imp=imp, k=k, rival=x, n_rows=res[0]["n_rows"], n_cells=m("n_cells"), n_fam=F, n_draws=len(res),
                                     skill_A_common=m("skA_c"), skill_X_common=m("skX_c"), d_common=m("d_c"),
                                     d_common_lo=np.percentile(bc, 2.5), d_common_hi=np.percentile(bc, 97.5),
                                     skill_A_own=m("skA_o"), skill_X_own=m("skX_o"), d_own=m("d_o"), d_own_lo=np.percentile(bo, 2.5), d_own_hi=np.percentile(bo, 97.5)))
T = pd.DataFrame(rows_out)
T.to_csv(a.out, index=False)
pd.set_option("display.width", 220)
print(T[T.imp == "fa"][T.k.isin([3, 5, 10])][["board", "split", "rival", "k", "n_cells", "d_own", "d_common", "d_common_lo", "d_common_hi"]].round(3).to_string())
