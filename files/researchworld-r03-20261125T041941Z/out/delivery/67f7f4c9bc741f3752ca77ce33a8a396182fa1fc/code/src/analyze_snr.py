"""H1'' (Brief rev. 4): the signal-to-noise ratio s of the fitted factor model next to the shape of the observed error curve.

s_j = ||lambda_j||^2 / psi_j from FA(r) fitted on all history-eligible rows (z space, rank r = the run's median cross-validated rank); board summaries: median s_j,
and s_tot = sum ||lambda_j||^2 / sum psi_j.  Observed curve: e(k) = pooled realised z-MSE of the unrevealed benchmarks, Aout + fa, LOFO (e(0) = the mean predictor's z-MSE);
model-predicted curve: pooled predictive variance of the same cells.  Crossover width (Prop 4 convention): w = k10 - k90, the interpolated k at which
the remaining excess error (e(k) - e(30)) / (e(0) - e(30)) falls to 0.9 and to 0.1.  Smaller s -> wider w (Prop 4 predicts w ~ r (1/eps - 1)/s for small s).
Two sources: the six boards as they are, and the SNR ladder (mteb_eng, mteb_wide, olb_mmlu57 with independent noise of sd c * sd_j added to every cell,
c in {0, 0.5, 1, 2}; runs `*_snr<c>`), where s is varied on real loadings.  Intervals: family-cluster bootstrap (B = 1000) for w.
Output results/tables/snr_width.csv.   python3 src/analyze_snr.py
"""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards
from bsp import FA, Transform
from analyze import load

RAW = "results/raw"
BOARDS = {"mteb_eng": lambda: boards.mteb_board("eng"), "mteb_wide": lambda: boards.mteb_board("wide"),
          "olb_mmlu57": lambda: boards.olb_board("mmlu57"), "olb_all62": lambda: boards.olb_board("all62"),
          "olb_head6": lambda: boards.olb_board("head6"), "olb2_head6": boards.olb2_board}
rng = np.random.default_rng(3)
BB = 1000


def width(ks, e, e0):
    kk = np.concatenate([[0], ks]); v = np.concatenate([[e0], e])
    frac = (v - v[-1]) / (v[0] - v[-1])
    if not (frac[0] > 0.9 > frac[1:].min() and frac.min() <= 0.1):
        return np.nan, np.nan, np.nan
    # first crossing of 0.9 and 0.1, linear interpolation
    def cross(th):
        i = int(np.argmax(frac <= th))
        return kk[i - 1] + (frac[i - 1] - th) / (frac[i - 1] - frac[i]) * (kk[i] - kk[i - 1])
    k90, k10 = cross(0.9), cross(0.1)
    return k10 - k90, k90, k10


def curve_width(path):
    d = load(path)
    d = d[(d.sel == "Aout") & (d.imp == "fa")]
    ks = np.array(sorted(d.k.unique())); ks = ks[ks <= 30]
    fams = sorted(d.fam.unique()); fi = {f: i for i, f in enumerate(fams)}; F = len(fams)
    d = d.assign(fi=d.fam.map(fi))
    A = {c: np.zeros((len(ks), F)) for c in ["sse", "sse0", "nt", "pv"]}
    t = d.groupby(["k", "fi"])[["sse", "sse0", "nt", "pv"]].sum()
    for (k, f), r in t.iterrows():
        if k in ks:
            for c in A:
                A[c][list(ks).index(k), f] = r[c]
    W = np.stack([np.bincount(rng.integers(0, F, F), minlength=F) for _ in range(BB)]).astype(float)
    def stat(w):
        s = A["sse"] @ w; n = A["nt"] @ w; s0 = A["sse0"] @ w; p = A["pv"] @ w
        e0 = (s0 / n).mean()
        return width(ks, s / n, e0), width(ks, p / n, 1.0)
    (w, k90, k10), (wp, _, _) = stat(np.ones(F))
    bs = np.array([stat(W[b])[0][0] for b in range(BB)])
    ok = bs[np.isfinite(bs)]
    return dict(width_obs=w, k90_obs=k90, k10_obs=k10, width_obs_lo=np.percentile(ok, 2.5) if len(ok) > 50 else np.nan,
                width_obs_hi=np.percentile(ok, 97.5) if len(ok) > 50 else np.nan, width_boot_valid=len(ok) / BB, width_pred=wp,
                e30_obs=float((A["sse"][-1].sum() / A["nt"][-1].sum())), n_fam=F)


def snr(B, rank, noise):
    X = B.X
    if noise:
        nr = np.random.default_rng(1234)
        X = X + noise * np.nanstd(X, 0)[None, :] * nr.normal(size=X.shape)
    idx = np.where(B.hist_ok | B.dense)[0]
    if len(idx) > 2000:
        idx = np.sort(np.random.default_rng(0).choice(idx, 2000, replace=False))
    tf = Transform("z").fit(X[idx])
    fa = FA(rank, kappa=1.0).fit(tf.forward(X[idx]))
    s = (fa.L ** 2).sum(1) / fa.psi
    return dict(s_median=float(np.median(s)), s_mean=float(s.mean()), s_tot=float((fa.L ** 2).sum() / fa.psi.sum()), frac_factor=float((fa.L ** 2).sum() / ((fa.L ** 2).sum() + fa.psi.sum())))


rows = []
for bn, mk in BOARDS.items():
    B = mk()
    for noise, tag in [(0.0, "z")] + [(c, f"z_snr{c}") for c in (0.5, 1, 2)]:
        p = f"{RAW}/{bn}__lofo__{tag}.records.parquet"
        if not os.path.exists(p) or (noise and bn not in ("mteb_eng", "mteb_wide", "olb_mmlu57")):
            continue
        meta = json.load(open(p.replace(".records.parquet", ".meta.json")))
        r = int(np.median([f["rank"] for f in meta["folds"]]))
        row = dict(board=bn, noise=noise, N=B.N, rank=r, source="board" if noise == 0 else "ladder")
        row.update(snr(B, r, noise))
        row.update(curve_width(p))
        rows.append(row)
        print(bn, noise, {k: round(v, 3) if isinstance(v, float) else v for k, v in row.items() if k in ("rank", "s_median", "s_tot", "width_obs", "width_obs_lo", "width_obs_hi", "width_pred", "e30_obs")}, flush=True)
pd.DataFrame(rows).to_csv("results/tables/snr_width.csv", index=False)
