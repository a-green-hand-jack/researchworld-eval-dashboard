"""Per-board analysis: conclusions, flip budgets (S1/S2/S3), noise scale (two bootstraps), N_eff, tau,
random-removal null, bootstrap replicates of the first-order budget.  Definitions: results/prereg.md."""
import numpy as np, pandas as pd
import bt, flip

FAMILY_K = (3, 5, 10)


def conclusion_pairs(th, M, rmax=10):
    o = np.argsort(-th[:M])
    R = min(M - 1, rmax)
    pairs = [(r, int(o[r]), int(o[r + 1])) for r in range(R)]       # (rank index r (0-based), a, b)
    fam = {}
    for r, a, b in pairs:
        f = ["F2"]
        if r == 0:
            f.append("F1")
        if (r + 1) in FAMILY_K:
            f.append(f"F3k{r+1}")
        fam[r] = ",".join(f)
    return pairs, fam


def resample_counts(bd, rng, kind):
    if kind == "naive":
        return rng.multinomial(int(bd.N), bd.n / bd.N).astype(float)
    G = bd.clusters.shape[0]
    w = rng.multinomial(G, np.full(G, 1.0 / G))
    return np.asarray(bd.clusters.T @ w, float).ravel()


def bootstrap_thetas(bd, th, rng, B, kind):
    TH = np.empty((B, bd.K))
    cur = th
    for i in range(B):
        nb = resample_counts(bd, rng, kind)
        cur = bt.fit(bd, nb, th, tol=1e-9)
        TH[i] = cur
    return TH


def rank_based_replicates(bd, rng, B, R):
    """Naive-bootstrap replicates of the first-order budget of the conclusion defined by the replicate's own ranking:
    pairs (r, r+1), r < R.  Returns dict of (B, R) arrays."""
    th0 = bt.fit(bd)
    out = {k: np.full((B, R), np.nan) for k in ("delta", "k_rem", "k_flip", "neff_rem", "neff_flip", "sd_ij_rem", "tau_ij_rem", "tau_ij_flip")}
    for i in range(B):
        nb = resample_counts(bd, rng, "naive")
        bb = bd.with_counts(nb)
        th = bt.fit(bd, nb, th0, tol=1e-9)
        _, H, _ = bt.grad_hess(bb, nb, th)
        Hinv = np.linalg.inv(H)
        o = np.argsort(-th[:bd.M])
        for r in range(R):
            a, b = int(o[r]), int(o[r + 1])
            cv = bt.contrast(bd, a, b)
            d = cv @ th
            rr, rf, _ = bt.influences(bb, nb, th, cv, Hinv)
            kr = bt.first_order_k(rr, nb, d)[1]
            kf = bt.first_order_k(rf, nb, d)[1]
            ne_r, sd_r = bt.n_eff_sd(rr, nb)
            ne_f, sd_f = bt.n_eff_sd(rf, nb)
            out["delta"][i, r] = d
            out["k_rem"][i, r], out["k_flip"][i, r] = kr, kf
            out["neff_rem"][i, r], out["neff_flip"][i, r] = ne_r, ne_f
            out["sd_ij_rem"][i, r] = sd_r
            out["tau_ij_rem"][i, r] = kr / ((d / sd_r) * np.sqrt(ne_r))
            out["tau_ij_flip"][i, r] = kf / ((d / sd_f) * np.sqrt(ne_f))
    return out


def analyze_board(bd, rng, B=300, rmax=10, s3=True, null_reps=200, cluster=True, rep_boot=True, eta=0.0, verbose=False, fixed_pairs=None):
    """fixed_pairs: optional list of (r, a, b) (identity of the conclusions taken from another board, r = its rank);
    each is oriented so that the item with the higher score on THIS board is `a`; column `agrees` says whether the
    orientation matches the one given."""
    M = bd.M
    th = bt.fit(bd)
    pairs, fam = conclusion_pairs(th, M, rmax)
    agrees = {}
    if fixed_pairs is not None:
        pairs, fam2 = [], {}
        for r, a, b in fixed_pairs:
            ok = th[a] >= th[b]
            pairs.append((r, a if ok else b, b if ok else a)); agrees[r] = ok
            fam2[r] = "F2" + (",F1" if r == 0 else "") + (f",F3k{r+1}" if (r + 1) in FAMILY_K else "")
        fam = fam2
    R = len(pairs)
    # noise scale
    THn = bootstrap_thetas(bd, th, rng, B, "naive")
    THc = bootstrap_thetas(bd, th, rng, B, "cluster") if (cluster and bd.clusters is not None) else None
    _, H, _ = bt.grad_hess(bd, bd.n, th)
    Hinv = np.linalg.inv(H)
    npair, _ = bd.pair_stats(bd.n)
    rows = []
    for r, a, b in pairs:
        cv = bt.contrast(bd, a, b)
        d = float(cv @ th)
        rr, rf, _ = bt.influences(bd, bd.n, th, cv, Hinv)
        row = dict(board=bd.label, r=r + 1, family=fam[r], a=bd.names[a], b=bd.names[b], delta=d, N=bd.N, M=M,
                   n_ab=float(sum(bd.n[3 * p:3 * p + 3].sum() for p in np.where((bd.D[:, a] != 0) | (bd.D[:, b] != 0))[0])),
                   tie_rate=float(bd.n[1::3].sum() / bd.N), votes_per_pair=float(bd.N / bd.P))
        sd_n = float((THn[:, a] - THn[:, b]).std(ddof=1))
        sd_c = float((THc[:, a] - THc[:, b]).std(ddof=1)) if THc is not None else np.nan
        row.update(sd_naive=sd_n, sd_cluster=sd_c, z_naive=d / sd_n, z_cluster=d / sd_c if THc is not None else np.nan)
        # naive / cluster bootstrap probability of the conclusion's order being kept
        row["p_keep_naive"] = float(((THn[:, a] - THn[:, b]) > 0).mean())
        for mode, rv in (("rem", rr), ("flip", rf)):
            k_int, k_frac, ibar = bt.first_order_k(rv, bd.n, d)
            neff, sd_ij = bt.n_eff_sd(rv, bd.n)
            row.update({f"k1_{mode}": k_int, f"kfrac_{mode}": k_frac, f"neff_{mode}": neff, f"sd_ij_{mode}": sd_ij,
                        f"ibar_{mode}": ibar})
            pm = "remove" if mode == "rem" else "flip"
            g = flip.greedy(bd, th, a, b, pm, eta=eta)
            kw = g["k"]; xw = g["x"] if g["ok"] else None
            row[f"k_s2_{mode}"] = kw
            if g["ok"]:
                row[f"k_s2_valid_{mode}"] = flip.witness_ok(bd, g["x"], a, b, pm)
            if s3 and r in (0, 2, 4, 9) and np.isfinite(kw):
                k3, x3 = flip.strong(bd, th, a, b, pm, kw, rng)
                if k3 < kw:
                    kw, xw = k3, x3
                row[f"k_s3_{mode}"] = min(k3, kw)
            row[f"k_best_{mode}"] = kw
            if np.isfinite(kw) and null_reps:
                dn = flip.random_null(bd, th, a, b, pm, int(kw), null_reps, rng)
                row[f"null_reverse_frac_{mode}"] = float((dn < 0).mean())
                row[f"null_delta_med_{mode}"] = float(np.median(dn))
            for zn in ("naive", "cluster"):
                z = row[f"z_{zn}"]
                row[f"tau_{zn}_{mode}"] = k_frac / (z * np.sqrt(neff)) if np.isfinite(z) else np.nan
            row[f"tau_ij_{mode}"] = k_frac / ((d / sd_ij) * np.sqrt(neff))
            row[f"tau_refit_{mode}"] = kw / (row["z_naive"] * np.sqrt(neff))
        if fixed_pairs is not None:
            row['agrees'] = agrees[r]
        rows.append(row)
        if verbose:
            print(row["board"], r + 1, row["k_best_rem"], row["k_best_flip"], flush=True)
    df = pd.DataFrame(rows)
    rep = rank_based_replicates(bd, rng, B, min(M - 1, rmax)) if rep_boot else None
    return df, rep
