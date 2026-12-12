"""E13: CIFAR-10H, sigma-hat(x) with embedding features (H12), semi-synthetic known-scale source (H15), and the beta-hat_noise
sensitivity to epsilon / p-hat range (H6a exploratory). Usage: e13_c10h_scale.py CNN_NPZ COUNTS_NPZ OUT_PREFIX [R]

Targets per split: 'full' (released composition), 'N10' (10 annotators subsampled without replacement), 'sem1' / 'sem5' (H15, Brief
rev. 4e: every image gets a random group g in {1,2,3}, target = composition of N_g annotators subsampled without replacement, sem1:
N_g in {1,3,25} = primary design, sem5: N_g in {5,10,25} = exploratory realistic-contrast arm; g is exposed to the scorer as covariate).
Per predictor (i: CNN trained on CIFAR-10 train; ii: head fit on 4000 CIFAR-10H images) and split: diagnostic split D is cut in
halves A (fits the score's scale model) and B (fits the slice-family model sigma_B). Slices: min-component bins, entropy
terciles, argmax class, sigma_B-terciles (secondary; favours the sigma-hat score by construction), group (sem only).
Scores: geometry in {euc, hel, ait, pw} x scale in {none, loc, emb (ridge on 32 PCA components of the CNN penultimate layer, PCA fit
on A), embp (emb + p-hat features), grp (emb + group one-hot, sem only), mxa (Mondrian on terciles of the emb sigma-hat), oraclegrp
(sem only: group-constant scale from the mean log residual norm of the group on cal+test, an upper bound for any g-based scale)}
plus Mondrian-by-g (sem), Mondrian on ||p-hat|| terciles (mp), and the exploratory RMS-scale variants embr/grpr (sigma^2 = ridge of the squared residual norm). Paired image-level bootstrap (nboot=100, shared weights) for the contrasts in `contrast`."""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from sklearn.decomposition import PCA
from compconf import predictor, scores as S, evalx, runner
from compconf.factorial import GEOMS, _tfun, _ridge_fit, _loc_fit, _r2

cnn, cnt_f, out = sys.argv[1], sys.argv[2], sys.argv[3]
R = int(sys.argv[4]) if len(sys.argv) > 4 else 40
Z = np.load(cnn); C = np.load(cnt_f)["rel"]
M_ = C.sum(1); F_full = C / M_[:, None]
P1 = np.maximum(Z["probs"].astype(float), 1e-12); P1 /= P1.sum(1, keepdims=True)
feat = Z["feat"].astype(float)
SPL = {"i": (0, 2000, 3000, 5000), "ii": (4000, 1000, 2000, 3000)}
ALPHA = 0.1
GNS = {"sem1": np.array([1, 3, 25]), "sem5": np.array([5, 10, 25])}
DB = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "raw", "e5_decomp_bins.csv"))
AC = {pn: (DB[DB.predictor == pn].a.mean(), DB[DB.predictor == pn].c.mean()) for pn in ("i", "ii")}   # first-order MSE = A + C (1/N - 1/M_i)


def pred_logsig(pn, gn, mi):
    """formula log sigma_g - log sigma_{N=25}: mean over images of 0.5 log[(A + C(1/N_g - 1/M_i)) / (A + C(1/25 - 1/M_i))]."""
    A, C = AC[pn]
    return float(np.mean(0.5 * np.log((A + C * (1 / gn - 1 / mi)) / (A + C * (1 / 25 - 1 / mi)))))


def subsample_rows(N_row, rng):
    out_ = np.empty_like(F_full)
    for i in range(len(C)):
        out_[i] = rng.multivariate_hypergeometric(C[i], int(N_row[i])) / N_row[i]
    return out_


def slope_ci(g, logr, rng, GN, nb=200):
    """slope of mean log residual norm on -0.5 log N_g, bootstrap CI over images (exploratory; the primary H15 test is the group-mean recovery)."""
    def sl(idx):
        gm = np.array([logr[idx][g[idx] == k].mean() for k in range(3)])
        return np.polyfit(-0.5 * np.log(GN), gm, 1)[0]
    b = [sl(rng.integers(0, len(g), len(g))) for _ in range(nb)]
    return sl(np.arange(len(g))), np.percentile(b, 2.5), np.percentile(b, 97.5)


def gap_w(cover, Mf, w, minsize=30):
    cnt = Mf @ w
    cov = (Mf @ (w * cover)) / np.maximum(cnt, 1)
    d = np.abs(cov - (1 - ALPHA)); d[cnt < minsize] = 0
    return d.max()


rows, srows, t0 = [], [], time.time()
CONTR = [("emb", "none"), ("embp", "none"), ("emb", "loc"), ("mxa", "none"), ("mp", "none"), ("emb", "mp"), ("embr", "none"), ("embr", "mp")]
for r in range(R):
    rng = np.random.default_rng(888000 + r)
    perm = rng.permutation(10000)
    grp = rng.integers(0, 3, 10000)
    tg = {"full": F_full, "N10": subsample_rows(np.full(10000, 10), rng), "sem1": subsample_rows(GNS["sem1"][grp], rng), "sem5": subsample_rows(GNS["sem5"][grp], rng)}
    for pn in ("i", "ii"):
        nf, nd, nc, nt = SPL[pn]
        fit_i, d_i = perm[:nf], perm[nf:nf + nd]
        c_i, t_i = perm[nf + nd:nf + nd + nc], perm[nf + nd + nc:nf + nd + nc + nt]
        if pn == "i":
            ph = P1
        else:
            h = predictor.SoftmaxHead().fit(feat[fit_i], F_full[fit_i])
            ph = np.maximum(h.predict(feat), 1e-12); ph /= ph.sum(1, keepdims=True)
        dA, dB = d_i[: nd // 2], d_i[nd // 2:]
        pca = PCA(32, random_state=0).fit(feat[dA])
        Zf = pca.transform(feat)
        Emb = lambda ii: np.hstack([np.ones((len(ii), 1)), Zf[ii]])
        EmbP = lambda ii: np.hstack([Emb(ii), np.log(ph[ii].min(1))[:, None], -(ph[ii] * np.log(ph[ii])).sum(1)[:, None], np.log((ph[ii] ** 2).sum(1))[:, None]])
        Grp = lambda ii: np.hstack([Emb(ii), np.eye(3)[grp[ii]]])
        for tname, yy in tg.items():
            meta = dict(predictor=pn, target=tname, split=r, n_diag=nd, n_cal=nc, m=nt)
            bh, ci, drop = S.beta_hat(yy[d_i], ph[d_i], eps=1e-3, nbins=20, pmax=0.2, nboot=30, rng=rng)
            gam = S.gamma_from_beta(bh, 0.1, 1.0)
            info = dict(beta_hat=bh, beta_lo=ci[0], beta_hi=ci[1], gamma_hat=gam, drop=drop)
            # sigma_B terciles for the secondary slice family, from the euclid log-norm, model fit on half B
            rB = np.log(np.linalg.norm(yy[dB] - ph[dB], axis=1) + 1e-12)
            fB = _ridge_fit(Emb(dB), rB)
            sB_c, sB_t = fB(Emb(c_i)), fB(Emb(t_i))
            M, fam = evalx.slice_matrix(ph[c_i], ph[t_i])
            eB = np.quantile(sB_c, [1 / 3, 2 / 3]); bt = np.searchsorted(eB, sB_t)
            extra = [bt == j for j in range(3)]; efam = ["sB"] * 3
            if tname.startswith("sem"):
                extra += [grp[t_i] == j for j in range(3)] + [grp[t_i] == 1, grp[t_i] == 2]; efam += ["grp"] * 3 + ["g23"] * 2
            M = np.vstack([M, np.array(extra)]); fam = np.concatenate([fam, efam])
            nul = evalx.null_gaps(M, fam, nc, ALPHA, 100, rng)
            W = rng.multinomial(nt, np.full(nt, 1.0 / nt), size=100)
            covs = {}
            Mfam = {f_: M[fam == f_] for f_ in np.unique(fam)}
            for g in GEOMS:
                Tf = _tfun(g, gam)
                rr = {nm: np.linalg.norm(Tf(yy[ii]) - Tf(ph[ii]), axis=1) for nm, ii in (("A", dA), ("c", c_i), ("t", t_i), ("d", d_i))}
                lA = np.log(rr["A"] + 1e-12)
                sig = {"none": (np.ones(nc), np.ones(nt))}
                f = _loc_fit(ph[dA], lA); sig["loc"] = (np.exp(f(ph[c_i])), np.exp(f(ph[t_i])))
                fe = _ridge_fit(Emb(dA), lA); sig["emb"] = (np.exp(fe(Emb(c_i))), np.exp(fe(Emb(t_i))))
                # exploratory RMS-scale variant: sigma^2 = ridge of the squared residual norm (estimates the formula's quantity, not E log r)
                def rms_fit(Fn):
                    fr = _ridge_fit(Fn(dA), rr["A"] ** 2); fl = 1e-3 * (rr["A"] ** 2).mean()
                    return lambda ii: np.sqrt(np.maximum(fr(Fn(ii)), fl))
                fre = rms_fit(Emb); sig["embr"] = (fre(c_i), fre(t_i))
                fp = _ridge_fit(EmbP(dA), lA); sig["embp"] = (np.exp(fp(EmbP(c_i))), np.exp(fp(EmbP(t_i))))
                r2 = {"loc": _r2(np.log(rr["t"] + 1e-12), np.log(sig["loc"][1])), "emb": _r2(np.log(rr["t"] + 1e-12), np.log(sig["emb"][1])),
                      "embp": _r2(np.log(rr["t"] + 1e-12), np.log(sig["embp"][1])), "embr": _r2(np.log(rr["t"] + 1e-12), np.log(sig["embr"][1]))}
                if tname.startswith("sem"):
                    fg = _ridge_fit(Grp(dA), lA); sig["grp"] = (np.exp(fg(Grp(c_i))), np.exp(fg(Grp(t_i))))
                    r2["grp"] = _r2(np.log(rr["t"] + 1e-12), np.log(sig["grp"][1]))
                    frg = rms_fit(Grp); sig["grpr"] = (frg(c_i), frg(t_i))
                    r2["grpr"] = _r2(np.log(rr["t"] + 1e-12), np.log(sig["grpr"][1]))
                    pool = np.log(np.concatenate([rr["c"], rr["t"]]) + 1e-12); gp = np.concatenate([grp[c_i], grp[t_i]])
                    gm = np.array([pool[gp == k].mean() for k in range(3)])
                    sig["oraclegrp"] = (np.exp(gm[grp[c_i]]), np.exp(gm[grp[t_i]]))
                    r2["oraclegrp"] = _r2(np.log(rr["t"] + 1e-12), gm[grp[t_i]])
                    GN = GNS[tname]
                    sl = slope_ci(grp[d_i], np.log(rr["d"] + 1e-12), rng, GN)
                    lt_ = np.log(sig["grp"][1]); mi_t = M_[t_i]
                    gmh = np.array([lt_[grp[t_i] == k].mean() for k in range(3)])
                    lq_ = np.log(sig["grpr"][1]); gmr = np.array([lq_[grp[t_i] == k].mean() for k in range(3)])
                    prd = np.array([pred_logsig(pn, GN[k], mi_t[grp[t_i] == k]) for k in range(3)])
                    zs = np.array([(yy[t_i][grp[t_i] == k] == 0).mean() for k in range(3)])
                    lr = np.log(rr["t"] + 1e-12)   # observed per-group mean log radius and log-RMS radius (the formula's quantity), relative to group 3 (N=25)
                    lrm = np.array([lr[grp[t_i] == k].mean() for k in range(3)])
                    lrms = np.array([0.5 * np.log((rr["t"][grp[t_i] == k] ** 2).mean()) for k in range(3)])
                    srows.append(dict(meta, geom=g, slope=sl[0], slope_lo=sl[1], slope_hi=sl[2],
                                      **{f"gm{k}": gmh[k] - gmh[2] for k in range(3)}, **{f"gmr{k}": gmr[k] - gmr[2] for k in range(3)}, **{f"pred{k}": prd[k] for k in range(3)},
                                      **{f"zero_share{k}": zs[k] for k in range(3)},
                                      **{f"obs_meanlog{k}": lrm[k] - lrm[2] for k in range(3)}, **{f"obs_logrms{k}": lrms[k] - lrms[2] for k in range(3)}))
                for sname, (sc_, st_) in sig.items():
                    q = S.conf_threshold(rr["c"] / sc_, ALPHA)
                    covs[f"{g}.{sname}"] = ((rr["t"] / st_) <= q, g, sname, r2.get(sname, np.nan))
                e = np.quantile(sig["emb"][0], [1 / 3, 2 / 3]); bc_, bt_ = np.searchsorted(e, sig["emb"][0]), np.searchsorted(e, sig["emb"][1])
                q = np.array([S.conf_threshold(rr["c"][bc_ == b], ALPHA) for b in range(3)])
                covs[f"{g}.mxa"] = (rr["t"] <= q[bt_], g, "mxa", r2["emb"])
                if tname.startswith("sem"):
                    gc, gt = grp[c_i], grp[t_i]
                    q = np.array([S.conf_threshold(rr["c"][gc == b], ALPHA) for b in range(3)])
                    covs[f"{g}.mgrp"] = (rr["t"] <= q[gt], g, "mgrp", np.nan)
                nb_c, nb_t = np.linalg.norm(ph[c_i], axis=1), np.linalg.norm(ph[t_i], axis=1)   # Mondrian on ||p-hat|| terciles (the E2/E7 variant)
                e2 = np.quantile(nb_c, [1 / 3, 2 / 3]); b2c, b2t = np.searchsorted(e2, nb_c), np.searchsorted(e2, nb_t)
                q = np.array([S.conf_threshold(rr["c"][b2c == b], ALPHA) for b in range(3)])
                covs[f"{g}.mp"] = (rr["t"] <= q[b2t], g, "mp", np.nan)
            for name, (cv, g, sname, r2_) in covs.items():
                gp_ = evalx.gaps(cv, M, fam, ALPHA)
                row = dict(meta, method=name, geom=g, scale=sname, cov=float(cv.mean()), r2=r2_, **info,
                           ws=evalx.worst_slice_heldout(cv, M, ALPHA, rng=rng))
                for f_ in np.unique(fam):
                    row[f"gap_{f_}"] = gp_[f_]; row[f"exc_{f_}"] = gp_[f_] - nul[f_]
                row["gap_all"] = gp_["all"]; row["exc_all"] = gp_["all"] - nul["all"]
                rows.append(row)
            # paired image-level bootstrap of the contrasts, per geometry
            for g in GEOMS:
                for s1, s0 in CONTR + ([("grp", "none"), ("mgrp", "none"), ("oraclegrp", "none"), ("grp", "mgrp"), ("grpr", "none"), ("grpr", "mgrp")] if tname.startswith("sem") else []):
                    a, b = covs[f"{g}.{s1}"][0], covs[f"{g}.{s0}"][0]
                    for f_ in ["min", "ent", "cls", "sB"] + (["grp", "g23"] if tname.startswith("sem") else []):
                        Mf = Mfam[f_]
                        da = np.array([gap_w(a, Mf, w) for w in W[:60]]); db = np.array([gap_w(b, Mf, w) for w in W[:60]])
                        dd = da - db
                        srows.append(dict(meta, geom=g, contrast=f"{s1}-{s0}", family=f_, diff=float(dd.mean()), diff_sd=float(dd.std()),
                                          diff_point=float(evalx.gaps(a, M, fam, ALPHA)[f_] - evalx.gaps(b, M, fam, ALPHA)[f_])))
    print(f"split {r+1}/{R} {time.time()-t0:.0f}s", flush=True)
    if r % 5 == 4 or r == R - 1:
        pd.DataFrame(rows).to_csv(out + "_scale.csv.gz", index=False)
        pd.DataFrame(srows).to_csv(out + "_contrast.csv.gz", index=False)
print("HUTIAN_WAKE: e13 done", flush=True)
