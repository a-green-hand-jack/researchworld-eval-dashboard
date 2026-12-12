"""Summaries with family-clustered bootstrap CIs, paired contrasts C1-C5, k_G / k_eps and decisions.
usage: python3 -I analyze.py RAW_DIR OUT_DIR [--boot 400]
RAW_DIR holds the folders written by run_board.py (<board>__<split>[__mode]_s<seed>). Every statistic is a
function of per-model mean squared errors (average over the repetitions of the random splits and, for random
selectors, over draws); the bootstrap resamples held-out FAMILIES with replacement (same resample for all methods, so
differences are paired). RMSE in score points = sqrt(mean over models of the per-model mean squared error over T)."""
import sys, os, glob, re, argparse, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import core

ap = argparse.ArgumentParser(); ap.add_argument("raw"); ap.add_argument("out"); ap.add_argument("--boot", type=int, default=400)
ap.add_argument("--boards-dir", default="results/boards"); ap.add_argument("--train-side", default="results/train_side"); ap.add_argument("--seed", type=int, default=0)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
rng = np.random.default_rng(a.seed)
SEL = {"random": "random", "strat": "strat-category", "reliab": "reliability", "pivqr": "leverage-qr", "wrapper": "wrapper",
       "ours": "ours-pvgreedy", "ours_cv": "ours-pvgreedy-cv", "simple_tr": "best-simple-trainside", "none": "none"}
IMP = {"colmean": "colmean", "offset": "offset", "ridge": "ridge", "knn": "knn", "fa": "ppca-pa", "facv": "ppca-cv", "pcr": "pcr"}
EPS = (0.25, 0.5, 1.0)


def load(name_glob):
    """Concatenate runs of the same configuration over seeds; split ids made unique by the seed."""
    dirs = sorted(glob.glob(f"{a.raw}/{name_glob}_s*"))
    pcs, ranks, theo, folds = [], [], [], []
    for d in dirs:
        sd = int(re.search(r"_s(\d+)$", d).group(1))
        for lst, f in ((pcs, "per_case"), (ranks, "rank"), (theo, "theory"), (folds, "fold_info")):
            x = pd.read_parquet(f"{d}/{f}.parquet"); x["split"] = x["split"] + 100 * sd; lst.append(x)
    return (pd.concat(pcs), pd.concat(ranks), pd.concat(theo), pd.concat(folds)) if dirs else None


def add_trainside_comparator(pc, ts, fam):
    """C1' comparator chosen without held-out rows: for every (split, held-out family, k) the simple design (QR /
    reliability-only / wrapper) with the lowest TRAINING-side leave-one-model-out ridge error (c1p_train_scores.py) is
    the comparator; its per-model errors are relabelled selector 'simple_tr'. Returns the new per-case frame and how
    often each design was chosen."""
    ch = ts.loc[ts.groupby(["split", "group", "k"]).train_loo_mse.idxmin()][["split", "group", "k", "selector"]]
    sub = pc[pc.selector.isin(["pivqr", "reliab", "wrapper"])].copy()
    sub["group"] = fam[sub.model.values]
    sub = sub.merge(ch, on=["split", "group", "k", "selector"], how="inner")
    sub["selector"] = "simple_tr"
    return pd.concat([pc, sub.drop(columns="group")], ignore_index=True), ch.groupby(["k", "selector"]).size().unstack(fill_value=0)


class Board:
    """Holds the per-model mean squared error matrix (configs x models) and bootstrap weights over families."""
    def __init__(self, name, split_type, tag, boot):
        self.board, self.split_type, self.tag = name, split_type, tag
        pc, self.rank, self.theory, self.fold = load(tag)
        mod = pd.read_csv(f"{a.boards_dir}/{name}_models.csv")
        self.trainside = None
        tsf = sorted(glob.glob(f"{a.train_side}/{tag}_s*.csv"))
        if tsf:
            pc, self.trainside = add_trainside_comparator(pc, pd.concat([pd.read_csv(f) for f in tsf]), mod.family.values)
        X = pd.read_csv(f"{a.boards_dir}/{name}_scores.csv", index_col=0)
        self.X = X.values
        self.M, self.N = X.shape
        fam = mod.family.values
        self.fams, self.fam_idx = np.unique(fam, return_inverse=True)
        self.F = np.eye(len(self.fams))[self.fam_idx]                      # models x families
        self.n_split = pc.split.nunique()
        agg = pc.groupby(["selector", "imputer", "k", "model"])[["mse_std", "mse_pts"]].mean().reset_index()
        self.cfg = agg[["selector", "imputer", "k"]].drop_duplicates().reset_index(drop=True)
        self.cfg_index = {tuple(r): i for i, r in enumerate(self.cfg.itertuples(index=False, name=None))}
        key = agg.set_index(["selector", "imputer", "k"])
        self.mse_pts = agg.pivot_table(index=["selector", "imputer", "k"], columns="model", values="mse_pts").reindex(
            pd.MultiIndex.from_frame(self.cfg)).values                    # C x M
        self.mse_std = agg.pivot_table(index=["selector", "imputer", "k"], columns="model", values="mse_std").reindex(
            pd.MultiIndex.from_frame(self.cfg)).values
        self.A_pts, self.A_std = self.mse_pts @ self.F, self.mse_std @ self.F      # C x families
        self.nf = self.F.sum(0)
        nfam = len(self.fams)
        W = np.random.default_rng([a.seed, nfam]).multinomial(nfam, np.ones(nfam) / nfam, size=boot).astype(float)    # boot x families
        W = np.vstack([np.ones(nfam), W])                                           # row 0 = point estimate
        self.W = W
        self.den = W @ self.nf                                                      # boot+1
        self.kg = sorted(pc.k.unique())
        self.nT = None
        self.r_pa = float(self.fold.r_hat.median()); self.r_cv = float(self.fold.get("r_cv", pd.Series([np.nan])).median())
        self.ksel = sorted(k for k in self.kg if k > 0)

    def idx(self, s, i, k):
        return self.cfg_index.get((s, i, k))

    def rmse_b(self, i):
        """bootstrap distribution (row 0 = point) of RMSE (score points) for config index i or list."""
        return np.sqrt((self.A_pts[i] @ self.W.T) / self.den)

    def rmse_std_b(self, i):
        return np.sqrt((self.A_std[i] @ self.W.T) / self.den)

    def mse_b(self, i):
        return (self.A_pts[i] @ self.W.T) / self.den


def ci(x):
    return np.percentile(x[1:], 2.5, axis=0), np.percentile(x[1:], 97.5, axis=0)


def curves_for(B):
    rows = []
    rk = B.rank.dropna(subset=["spearman"]).groupby(["selector", "imputer", "k"])[["spearman", "top1", "top5"]].mean()
    for (s, i, k), j in B.cfg_index.items():
        if s == "none" and k != 0 and False:
            continue
        r = B.rmse_b(j); lo, hi = ci(r[None].T if False else r.reshape(-1, 1))
        rs = B.rmse_std_b(j)
        row = dict(board=B.board, split=B.split_type, M_train=B.M - int(round(B.nf.mean())), N=B.N, pool_size=None, target_size=None,
                   imputer=IMP[i], selector=SEL[s], k=k, n_heldout=B.M, n_reps=B.n_split, rmse=r[0], rmse_lo=lo[0], rmse_hi=hi[0],
                   rmse_std=rs[0], r2_vs_colmean=np.nan, ci_method="family-cluster bootstrap 95% (percentile)")
        row["mae"] = np.nan; row["coverage90"] = np.nan
        if (s, i, k) in rk.index:
            row.update(rk.loc[(s, i, k)].to_dict())
        rows.append(row)
    df = pd.DataFrame(rows)
    # attach baselines
    j0 = B.idx("none", "colmean", 0); r0 = B.rmse_b(j0); l0, h0 = ci(r0.reshape(-1, 1))
    df["rmse_k0"], df["rmse_k0_lo"], df["rmse_k0_hi"] = r0[0], l0[0], h0[0]
    kP = max(B.kg)
    for i in sorted(df.imputer.unique()):
        inv = {v: k for k, v in IMP.items()}
        jp = B.idx("none", inv[i], kP)
        if jp is None:
            continue
        rp = B.rmse_b(jp); lp, hp = ci(rp.reshape(-1, 1))
        m = df.imputer == i
        df.loc[m, "rmse_pool"], df.loc[m, "rmse_pool_lo"], df.loc[m, "rmse_pool_hi"] = rp[0], lp[0], hp[0]
    df["r2_vs_colmean"] = 1 - (df.rmse_std ** 2) / float(B.rmse_std_b(j0)[0] ** 2)
    df["pool_size"] = kP; df["target_size"] = int(round(0.3 * B.N)) if "category" not in B.split_type else np.nan
    return df


def kG_table(B, r_theory):
    """G(k), k_G, k_eps with bootstrap for each imputer x selector."""
    rows = []
    j0 = B.idx("none", "colmean", 0); kP = max(B.kg)
    m0 = B.mse_b(j0)
    for i in sorted({c[1] for c in B.cfg_index if c[0] != "none"}):
        jp = B.idx("none", i, kP)
        if jp is None:
            continue
        mp = B.mse_b(jp)
        for s in sorted({c[0] for c in B.cfg_index if c[0] != "none" and c[1] == i}):
            ks = [k for k in B.ksel if k < kP and B.idx(s, i, k) is not None]
            R = np.stack([np.sqrt(B.mse_b(B.idx(s, i, k))) for k in ks])        # K x boot+1
            R0, RP = np.sqrt(m0), np.sqrt(mp)
            G = (R0 - R) / (R0 - RP)
            def first(mask):
                out = np.full(mask.shape[1], np.inf)
                for c in range(mask.shape[1]):
                    w = np.where(mask[:, c])[0]
                    if len(w):
                        out[c] = ks[w[0]]
                return out
            kG = first(G >= 0.9)
            den_ci = np.percentile((R0 - RP)[1:], 2.5)
            row = dict(board=B.board, split=B.split_type, imputer=IMP[i], selector=SEL[s], rhat_pa=B.r_pa, rhat_cv=B.r_cv,
                       k_G=kG[0] if np.isfinite(kG[0]) else np.nan, k_G_lo=np.percentile(kG[1:], 2.5), k_G_hi=np.percentile(kG[1:], 97.5),
                       k_G_defined=bool(den_ci > 0), k_G_note="" if den_ci > 0 else "not_defined: CI of RMSE0-RMSEP includes 0",
                       G_at_kmin=G[0, 0], pool_size=kP)
            for e in EPS:
                kk = first(R ** 2 <= (1 + e) * mp[None, :])
                row[f"k_eps_{e}"] = kk[0] if np.isfinite(kk[0]) else np.nan
                row[f"k_eps_{e}_lo"], row[f"k_eps_{e}_hi"] = np.percentile(kk[1:], 2.5), np.percentile(kk[1:], 97.5)
            for k, g, lo, hi in zip(ks, G[:, 0], np.percentile(G[:, 1:], 2.5, axis=1), np.percentile(G[:, 1:], 97.5, axis=1)):
                row[f"G_k{k}"] = g; row[f"G_k{k}_lo"] = lo; row[f"G_k{k}_hi"] = hi
            rows.append(row)
    return pd.DataFrame(rows)


def kg_boot(B, s, i):
    """bootstrap distribution (row 0 = point) of k_G for selector s, imputer i (inf if never reached)."""
    kP = max(B.kg); ks = [k for k in B.ksel if k < kP and B.idx(s, i, k) is not None]
    R0, RP = np.sqrt(B.mse_b(B.idx("none", "colmean", 0))), np.sqrt(B.mse_b(B.idx("none", i, kP)))
    G = (R0 - np.stack([np.sqrt(B.mse_b(B.idx(s, i, k))) for k in ks])) / (R0 - RP)
    out = np.full(G.shape[1], np.inf)
    for c in range(G.shape[1]):
        w = np.where(G[:, c] >= 0.9)[0]
        if len(w):
            out[c] = ks[w[0]]
    return out


def board_params(B, rng_):
    """r_hat (parallel analysis on the whole board, bootstrap over models), noise, coherence, T2 predictions."""
    Z = (B.X - B.X.mean(0)) / B.X.std(0)
    r_pa, ev = core.parallel_analysis(Z, rng_)
    rs = [core.parallel_analysis(Z[rng_.integers(0, B.M, B.M)], rng_, n_perm=10)[0] for _ in range(40)]
    null_thr = []
    out = []
    for name, r in (("pa", r_pa), ("cv", int(B.r_cv) if np.isfinite(B.r_cv) else r_pa)):
        Bf, psi = core.fit_fa(Z, r)
        mu, lev = core.coherence(Bf, psi)
        Bt = Bf / np.sqrt(psi)[:, None]
        s2 = np.linalg.eigvalsh(Bt.T @ Bt)[::-1]
        rho = 1.0 / psi.mean()                                   # RMSE_0^2 / sigma_hat^2 in standardised units (var = 1)
        nP = int(round(0.7 * B.N))
        def r_eff(k): return int(np.sum(k / B.N * s2 > 1))
        ke = {}
        for e in EPS:
            cand = [k for k in range(1, nP) if r_eff(k) > 0 and r_eff(k) / k <= e and k >= r_eff(k)]
            ke[e] = cand[0] if cand else np.nan
        reff = r_eff(nP)
        out.append(dict(board=B.board, split=B.split_type, rank_rule=name, rhat=r, rhat_pa_whole=r_pa, rhat_pa_lo=np.percentile(rs, 2.5), rhat_pa_hi=np.percentile(rs, 97.5),
                        sigma2_hat=float(psi.mean()), sigma_hat=float(np.sqrt(psi.mean())), mu_hat=mu, rho_hat=rho, r_eff_pool=reff, M=B.M, N=B.N,
                        k_G_pred=float(core.k_g_pred(max(reff, 1), rho)), **{f"k_eps_pred_{e}": ke[e] for e in EPS}))
    spec = pd.DataFrame({"board": B.board, "split": B.split_type, "idx": np.arange(len(ev)), "eigenvalue": ev})
    # parallel analysis threshold again (reported)
    n = B.M
    null = np.stack([np.linalg.eigvalsh(np.corrcoef(np.column_stack([rng_.permutation(Z[:, j]) for j in range(B.N)]), rowvar=False))[::-1] for _ in range(30)])
    spec["pa_threshold95"] = np.percentile(null, 95, axis=0)
    levs = pd.DataFrame({"board": B.board, "split": B.split_type, "benchmark": pd.read_csv(f"{a.boards_dir}/{B.board}_tasks.csv").task,
                         "category": pd.read_csv(f"{a.boards_dir}/{B.board}_tasks.csv").category,
                         "whitened_leverage_pa": core.coherence(*core.fit_fa(Z, r_pa))[1],
                         "whitened_leverage_cv": core.coherence(*core.fit_fa(Z, int(B.r_cv) if np.isfinite(B.r_cv) else r_pa))[1]})
    return pd.DataFrame(out), spec, levs


def paired(B, sel_a, imp_a, sel_b, imp_b, ks, cid):
    rows = []
    for k in ks:
        ja, jb = B.idx(sel_a, imp_a, k), B.idx(sel_b, imp_b, k)
        if ja is None or jb is None:
            continue
        d = B.rmse_b(ja) - B.rmse_b(jb)
        lo, hi = ci(d.reshape(-1, 1))
        rb = B.rmse_b(ja)[0]
        rows.append(dict(board=B.board, split=B.split_type, contrast_id=cid, selector_a=SEL[sel_a] + "/" + IMP[imp_a],
                         selector_b=SEL[sel_b] + "/" + IMP[imp_b], k=k, k_over_rhat_pa=k / B.r_pa, k_over_rhat_cv=k / B.r_cv if np.isfinite(B.r_cv) else np.nan,
                         diff=d[0], lo=lo[0], hi=hi[0], n_clusters=len(B.fams), rmse_a=rb,
                         margin=min(0.5, 0.05 * rb)))
    return rows


def slope_c5(B, sel, imp, rhat, variant="main"):
    """C5: slope of log(MSE_k/MSE_P - 1) on log(rhat/k) for k >= rhat (real data: full-pool floor).
    Diagnostic variants (labelled, not the pre-specified C5): 'k<=P/2' keeps only k <= |P|/2 (away from saturation at
    k -> |P|); 'finite-pool' regresses on log(rhat*(1/k - 1/|P|)), the without-replacement correction of the T2 law."""
    kP = max(B.kg); jp = B.idx("none", imp, kP)
    ks = [k for k in B.ksel if k < kP and k >= rhat and B.idx(sel, imp, k) is not None]
    if variant == "k<=P/2":
        ks = [k for k in ks if k <= kP / 2]
    if jp is None or len(ks) < 3:
        return None
    mP = B.mse_b(jp)
    ex = np.stack([B.mse_b(B.idx(sel, imp, k)) / mP - 1 for k in ks])        # K x boot+1
    ok = (ex > 0).all(0)
    kk = np.array(ks, dtype=float)
    x = np.log(rhat * (1 / kk - 1 / kP)) if variant == "finite-pool" else np.log(rhat / kk)
    sl = np.array([np.polyfit(x, np.log(np.maximum(ex[:, c], 1e-9)), 1)[0] if ok[c] else np.nan for c in range(ex.shape[1])])
    return sl[0], np.nanpercentile(sl[1:], 2.5), np.nanpercentile(sl[1:], 97.5), float(np.mean(ok[1:]))


if __name__ == "__main__":
    spec = [("mteb_eng", "lfo", "mteb_eng__lfo"), ("mteb_eng", "lomo", "mteb_eng__lomo"), ("mteb_eng_clean", "lfo", "mteb_eng_clean__lfo"),
            ("mteb_mult", "lfo", "mteb_mult__lfo"), ("mteb_eng", "lfo-category-shift", "mteb_eng__lfo__category"),
            ("helm_fine", "lfo", "helm_fine__lfo")]
    curves, kgs, paireds, params, specs, levss, plug, c5, kdiff = [], [], [], [], [], [], [], [], []
    boards = {}
    chosen = []
    for name, st, tag in spec:
        if not glob.glob(f"{a.raw}/{tag}_s*"):
            print("missing", tag); continue
        B = Board(name, st, tag, a.boot); boards[(name, st)] = B
        print("loaded", name, st, B.M, B.N, B.n_split, "splits", flush=True)
        curves.append(curves_for(B)); kgs.append(kG_table(B, None))
        p, sp, lv = board_params(B, rng); params.append(p); specs.append(sp); levss.append(lv)
        rh_pa, rh_cv = B.r_pa, (B.r_cv if np.isfinite(B.r_cv) else B.r_pa)
        ks = [k for k in B.ksel if k < max(B.kg)]
        # C1 (pre-specified): random - ours, PPCA (PA rank). Post-hoc variant with CV rank labelled in selector names.
        paireds += paired(B, "random", "fa", "ours", "fa", ks, "C1")
        paireds += paired(B, "random", "facv", "ours_cv", "facv", ks, "C1-posthoc-cv-rank")
        paireds += paired(B, "random", "ridge", "wrapper", "ridge", ks, "X-wrapper-vs-random-ridge")
        paireds += paired(B, "ours_cv", "facv", "wrapper", "facv", ks, "X-ours-cv-vs-wrapper-ppca-cv")
        paireds += paired(B, "random", "ridge", "pivqr", "ridge", ks, "X-qr-vs-random-ridge")
        paireds += paired(B, "random", "facv", "reliab", "facv", ks, "X-reliability-vs-random")
        # C1' (ours vs the best simple design among QR / reliability-only / wrapper, same imputer). The comparator is
        # the one with the lowest held-out point RMSE at that k (hindsight choice: favours the comparator, so a win
        # for ours is conservative; the Outline asks for a training-side choice, which is not stored: not done).
        for imp, ours in (("fa", "ours"), ("facv", "ours_cv")):
            for k in ks:
                cands = [(B.rmse_b(B.idx(sel, imp, k))[0], sel) for sel in ("pivqr", "reliab", "wrapper") if B.idx(sel, imp, k) is not None]
                if cands and B.idx(ours, imp, k) is not None:
                    best = min(cands)[1]
                    paireds += paired(B, best, imp, ours, imp, [k], f"C1p-{IMP[imp]}-vs-hindsight-best-simple:{best}")
        # C1' as the Brief states it: comparator = the simple design with the lowest training-side nested error
        if B.trainside is not None:
            for imp, ours in (("fa", "ours"), ("facv", "ours_cv")):
                for k in ks:
                    paireds += paired(B, "simple_tr", imp, ours, imp, [k], f"C1p-train-{IMP[imp]}-vs-best-simple-trainside")
            for k, row in B.trainside.iterrows():
                chosen.append(dict(board=name, split=st, k=k, **row.to_dict()))
        # C3 category-stratified vs random (fixed imputers)
        for imp in ("fa", "facv", "ridge"):
            paireds += paired(B, "random", imp, "strat", imp, ks, f"C3-{IMP[imp]}")
        # C2: offset vs best imputer under random S (best = lowest point RMSE among non-offset, per k)
        for k in ks:
            cands = [(B.rmse_b(B.idx("random", i, k))[0], i) for i in ("ridge", "knn", "fa", "facv", "pcr") if B.idx("random", i, k) is not None]
            if cands:
                best = min(cands)[1]
                paireds += paired(B, "random", "offset", "random", best, [k], "C2-offset-vs-best:" + IMP[best])
        # C5 slopes
        for sel, imp, rule in (("random", "facv", "cv"), ("random", "fa", "pa"), ("random", "ridge", "pa")):
            rh = rh_cv if rule == "cv" else rh_pa
            for variant in ("main", "k<=P/2", "finite-pool"):
                r = slope_c5(B, sel, imp, rh, variant)
                if r:
                    c5.append(dict(board=name, split=st, selector=SEL[sel], imputer=IMP[imp], rhat=rh, rank_rule=rule, variant=variant, slope=r[0], lo=r[1], hi=r[2], frac_boot_defined=r[3]))
        # T1 plug-in vs observed (standardised MSE, random + ours selectors, PPCA imputers)
        th = B.theory.groupby(["selector", "imputer", "k"]).apply(lambda g: np.average(g.t1_std, weights=g.n_te)).rename("t1_plugin_mse_std").reset_index()
        for _, r in th.iterrows():
            j = B.idx(r.selector, r.imputer, r.k)
            if j is None or r.selector == "none":
                continue
            obs = float(B.rmse_std_b(j)[0] ** 2)
            plug.append(dict(board=name, split=st, selector=SEL[r.selector], imputer=IMP[r.imputer], k=r.k, observed_mse_std=obs, t1_plugin_mse_std=r.t1_plugin_mse_std))
    # C4: k_G (LFO) - k_G (LOMO) for matching boards, paired bootstrap through the same family resample is not available
    # (LOMO has singleton clusters), so the bootstrap is over models for both; reported as an unpaired-by-resample CI of the difference.
    for name in ("mteb_eng",):
        if (name, "lfo") in boards and (name, "lomo") in boards:
            Bl, Bo = boards[(name, "lfo")], boards[(name, "lomo")]
            for s, i in (("random", "facv"), ("random", "ridge"), ("ours_cv", "facv"), ("wrapper", "ridge"), ("random", "fa")):
                try:
                    a1, a0 = kg_boot(Bl, s, i), kg_boot(Bo, s, i)
                except Exception as e:
                    continue
                d = a1 - a0
                fin = np.isfinite(d[1:])
                kdiff.append(dict(board=name, selector=SEL[s], imputer=IMP[i], kG_lfo=a1[0], kG_lomo=a0[0], diff=d[0],
                                  lo=np.percentile(d[1:][fin], 2.5) if fin.any() else np.nan, hi=np.percentile(d[1:][fin], 97.5) if fin.any() else np.nan,
                                  frac_finite=fin.mean(), contrast_id="C4"))
    pd.DataFrame(kdiff).to_csv(f"{a.out}/c4_kG_lfo_vs_lomo.csv", index=False)
    pd.concat(curves).to_csv(f"{a.out}/summary_curves.csv", index=False)
    kgT = pd.concat(kgs); kgT.to_csv(f"{a.out}/kG_table.csv", index=False)
    pd.DataFrame(paireds).to_csv(f"{a.out}/summary_paired.csv", index=False)
    pd.concat(params).to_csv(f"{a.out}/board_params.csv", index=False)
    pd.concat(specs).to_csv(f"{a.out}/spectra.csv", index=False); pd.concat(levss).to_csv(f"{a.out}/leverage.csv", index=False)
    pd.DataFrame(plug).to_csv(f"{a.out}/t1_plugin_vs_observed.csv", index=False)
    pd.DataFrame(chosen).to_csv(f"{a.out}/c1p_trainside_choice_counts.csv", index=False)
    pd.DataFrame(c5).to_csv(f"{a.out}/c5_slopes.csv", index=False)
    print("written", flush=True)
