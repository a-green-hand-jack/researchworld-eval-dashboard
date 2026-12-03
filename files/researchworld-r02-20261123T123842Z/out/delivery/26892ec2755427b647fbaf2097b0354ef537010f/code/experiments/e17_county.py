"""E17 (Brief rev. 5, H17): US county presidential vote shares 2016 -> 2020; protocol in results/h17_protocol.md.
Usage: e17_county.py CSV2016 CSV2020 OUT_PREFIX [R=40]"""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd
from compconf import predictor, scores as S, evalx, gen
from compconf.factorial import _tfun, _ridge_fit
from compconf.h16 import rms_models, bins

f16, f20, out = sys.argv[1], sys.argv[2], sys.argv[3]
R = int(sys.argv[4]) if len(sys.argv) > 4 else 40
ALPHA = 0.1
REG = {**{s: 0 for s in "CT ME MA NH RI VT NJ NY PA".split()}, **{s: 1 for s in "IL IN MI OH WI IA KS MN MO NE ND SD".split()},
       **{s: 2 for s in "DE DC FL GA MD NC SC VA WV AL KY MS TN AR LA OK TX".split()}, **{s: 3 for s in "AZ CO ID MT NV NM UT WY AK CA HI OR WA".split()}}
a = pd.read_csv(f16, dtype={"combined_fips": str}); b = pd.read_csv(f20, dtype={"county_fips": str})
a["fips"] = a.combined_fips.str.zfill(5).replace({"46113": "46102"})
a = a[a.state_abbr != "AK"]
m = a.merge(b[b.state_name != "Alaska"], left_on="fips", right_on="county_fips", suffixes=("16", "20"))
assert len(m) == 3112, len(m)
def comp(d, s):
    D, Rr, T = d["votes_dem" + s].values, d["votes_gop" + s].values, d["total_votes" + s].values
    assert (D + Rr <= T).all()
    return np.stack([D, Rr, T - D - Rr], 1) / T[:, None]
c16, c20 = comp(m, "16"), comp(m, "20")
X = np.stack([np.log(c16[:, 0] / c16[:, 1]) / np.sqrt(2), np.sqrt(2 / 3) * np.log(np.sqrt(c16[:, 0] * c16[:, 1]) / c16[:, 2]), np.log(m.total_votes16.values)], 1)
reg = m.state_abbr.map(REG).values
assert not np.isnan(reg.astype(float)).any()
n = len(m); NF, ND, NC = 1000, 600, 600
print("n", n, "other==0 in 2020:", int((c20[:, 2] == 0).sum()), flush=True)


def gap_w(cover, Mf, w, minsize=30):
    cnt = Mf @ w
    cov = (Mf @ (w * cover)) / np.maximum(cnt, 1)
    d = np.abs(cov - (1 - ALPHA)); d[cnt < minsize] = 0
    return d.max()


UNSEEN = ("reg", "min", "ent")
CONTR = [("euc.mq_gb", "euc.none"), ("euc.mq_gb", "euc.rs_gb"), ("euc.mq_poly", "euc.none"), ("euc.mq_poly", "euc.rs_poly"), ("euc.rs_gb", "euc.none"),
         ("euc.mq_gb", "euc.mpn"), ("euc.mq_gb", "euc.mvs"), ("hel.none", "euc.none"), ("ait.none", "euc.none"), ("pw.none", "euc.none"), ("hel.mq_gb", "euc.mq_gb"),
         ("euc.mq5_gb", "euc.rs_gb"), ("euc.mq_gb", "euc.mq_poly")]
rows, crows, t0 = [], [], time.time()
for r in range(R):
    rng = np.random.default_rng(17_000_000 + r)
    perm = rng.permutation(n)
    fi, di, ci, ti = perm[:NF], perm[NF:NF + ND], perm[NF + ND:NF + ND + NC], perm[NF + ND + NC:]
    nt = len(ti)
    pr = predictor.SoftmaxReg(2, "ce").fit(X[fi], c20[fi])
    ph = np.maximum(pr.predict(X), 1e-12); ph /= ph.sum(1, keepdims=True)
    meta = dict(split=r, n_diag=ND, n_cal=NC, m=nt)
    bh, ci_, drop = S.beta_hat(c20[di], ph[di], eps=1e-3, nbins=20, pmax=0.2, nboot=30, rng=rng)
    gam = S.gamma_from_beta(bh, 0.1, 1.0)
    info = dict(beta_hat=bh, gamma_hat=gam, drop=drop, zero_frac=float((c20[ti] == 0).mean()), tv_test=float(np.median(0.5 * np.abs(c20[ti] - ph[ti]).sum(1))))
    M, fam = evalx.slice_matrix(ph[ci], ph[ti])
    vs_e = np.quantile(X[ci, 2], [1 / 3, 2 / 3]); vs_t = np.searchsorted(vs_e, X[ti, 2])
    M = np.vstack([M, np.array([reg[ti] == j for j in range(4)] + [vs_t == j for j in range(3)])]); fam = np.concatenate([fam, ["reg"] * 4 + ["vs"] * 3])
    nul = evalx.null_gaps(M, fam, NC, ALPHA, 100, rng)
    Mfam = {f_: M[fam == f_] for f_ in np.unique(fam)}
    W = rng.multinomial(nt, np.full(nt, 1.0 / nt), size=100).astype(float)
    Teu, Thel, Tait, Tpw = _tfun("euc", 1.0), _tfun("hel", 1.0), _tfun("ait", 1.0), _tfun("pw", gam)
    res = {}
    for g_, Tf in (("euc", Teu), ("hel", Thel), ("ait", Tait), ("pw", Tpw)):
        res[g_] = [np.linalg.norm(Tf(c20[i]) - Tf(ph[i]), axis=1) for i in (di, ci, ti)]
    rd, rc, rt = res["euc"]; hd, hc, ht = res["hel"]
    F3 = [gen.feats(X[i], 3) for i in (di, ci, ti)]
    sig = rms_models(F3[0], rd ** 2, F3[1:], X[di], [X[ci], X[ti]])
    covs = {}
    def resc(name, g_, sc_c, sc_t, rc_, rt_):
        q = S.conf_threshold(rc_ / sc_c, ALPHA); covs[name] = ((rt_ / sc_t) <= q, g_)
    def mond(name, g_, sc_c, sc_t, nb, rc_, rt_):
        bc_, bt_, nb = bins(sc_c, sc_t, nb)
        q = np.array([S.conf_threshold(rc_[bc_ == b], ALPHA) for b in range(nb)]); covs[name] = (rt_ <= q[bt_], g_)
    for g_ in ("euc", "hel", "ait", "pw"):
        resc(f"{g_}.none", g_, np.ones(NC), np.ones(nt), res[g_][1], res[g_][2])
    for k in ("poly", "gb"):
        resc(f"euc.rs_{k}", "euc", sig[k][0], sig[k][1], rc, rt)
        mond(f"euc.mq_{k}", "euc", sig[k][0], sig[k][1], 3, rc, rt)
        mond(f"euc.mq5_{k}", "euc", sig[k][0], sig[k][1], 5, rc, rt)
        mond(f"hel.mq_{k}", "hel", sig[k][0], sig[k][1], 3, hc, ht)
    mond("euc.mpn", "euc", np.linalg.norm(ph[ci], axis=1), np.linalg.norm(ph[ti], axis=1), 3, rc, rt)
    mond("euc.mvs", "euc", X[ci, 2], X[ti, 2], 3, rc, rt)
    for name, (cv, g_) in covs.items():
        gp = evalx.gaps(cv, M, fam, ALPHA)
        row = dict(meta, method=name, geom=g_, cov=float(cv.mean()), ws=evalx.worst_slice_heldout(cv, M, ALPHA, rng=rng), **info)
        for f_ in np.unique(fam):
            row[f"gap_{f_}"] = gp[f_]; row[f"exc_{f_}"] = gp[f_] - nul[f_]
        row["exc_unseen"] = max(row[f"exc_{f_}"] for f_ in UNSEEN)
        # per-slice |coverage - 0.9| of the unseen/visible slices, for the premise table
        cs = (M @ cv.astype(float)) / np.maximum(M.sum(1), 1)
        for j in range(len(fam)):
            if fam[j] in ("reg", "vs"):
                row[f"cov_{fam[j]}{j}"] = cs[j]
        rows.append(row)
    ex = lambda cv, w: max(gap_w(cv, Mfam[f_], w) - nul[f_] for f_ in UNSEEN)
    for s1, s0 in CONTR:
        a_, b_ = covs[s1][0], covs[s0][0]
        for f_ in ("unseen",) + tuple(np.unique(fam)):
            if f_ == "unseen":
                da = np.array([ex(a_, w) for w in W]); db = np.array([ex(b_, w) for w in W])
                dp = max(gap_w(a_, Mfam[x], np.ones(nt)) - nul[x] for x in UNSEEN) - max(gap_w(b_, Mfam[x], np.ones(nt)) - nul[x] for x in UNSEEN)
            else:
                da = np.array([gap_w(a_, Mfam[f_], w) for w in W]); db = np.array([gap_w(b_, Mfam[f_], w) for w in W])
                dp = gap_w(a_, Mfam[f_], np.ones(nt)) - gap_w(b_, Mfam[f_], np.ones(nt))
            crows.append(dict(meta, contrast=f"{s1} - {s0}", family=f_, diff_point=float(dp), diff_sd=float((da - db).std())))
    print(f"split {r+1}/{R} {time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_csv(out + "_scale.csv.gz", index=False); pd.DataFrame(crows).to_csv(out + "_contrast.csv.gz", index=False)
print("HUTIAN_WAKE: e17 done", flush=True)
