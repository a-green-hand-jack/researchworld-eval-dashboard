"""Fig 3: is single-run reliability a function of the resolvability gap/sigma, and does the Gaussian account predict the budget?

(a) Top-1, the three estimators overlaid. Population instances of all 12 cells and all budgets with >= 1 pair
(results/instance_level.parquet, rows without z_oracle / plug-in dropped), binned by the oracle resolvability z = gap_abs/sigma_gap (`z_oracle`; own sigma of each estimator)
in the bins [0, .25, .5, .75, 1, 1.5, 2, 3, 4, 6, inf). Symbols (KS hollow circle, perm triangle, KS-CL square): bin mean of the measured top-1 reliability r_i (`r_top1`;
for ks `r_top1_h1`, repeats 50-99, because the covariance of ks is estimated on repeats 0-49) with a 95% interval from 500 resamples of (dataset, model,
instance) clusters, plotted at the bin mean of z (open last bin at 9) with a small horizontal offset per estimator. Solid lines: bin means of the multivariate
Gaussian plug-in `g_mv_top1` per estimator. Grey dashed line: bin mean of the pairwise plug-in `g_pw_top1` = Phi(z), of the ks_cl rows only. r_i is the posterior mean
(sum of successes + 1)/(R + 2) of R runs (R = 100, ks R = 50), whose expectation for a true probability g is (R g + 1)/(R + 2); the plug-ins are drawn after the
same transform (`--no-shrink` draws g itself), so the plateau of r_i at 0.99 (ks 0.98) is not read as a failure.
(b) E3 (results/e3_prediction.csv, tau 0.9): `log2_error` = log2(op_predicted/op_measured), in doublings, one dot per (cell, claim) with both operating points reached,
for the claims top-1, top-3 set and sign, six columns: KS / perm / KS-CL with sigma from the pilot (`oracle`: SD over the 100 repeats at the pilot budget) and from one run
(KS: `inrun_split`, half-run differences; perm, KS-CL: `inrun`, in-run SE). Bar = median over the dots of the claim; grey band = +-1 doubling. Hollow dot = the cell is already
adequate at the pilot budget (`op_measured_at_or_below_m0`: the prediction cannot be tested, the error can only be >= 0); a cross at the bottom where no cell had both operating points.
--resid-out also writes the residual r - g_mv by budget (appendix).
usage: fig3_plugin.py RESULTS_DIR OUT.pdf [--resid-out OUT2.pdf] [--no-shrink]
"""
import argparse, os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest

ap = argparse.ArgumentParser()
ap.add_argument("results"); ap.add_argument("out")
ap.add_argument("--resid-out"); ap.add_argument("--no-shrink", action="store_true")
a = ap.parse_args()
f = lambda n: os.path.join(a.results, n)
il = pd.read_parquet(f("instance_level.parquet"))
il = il[(il.instance_set == "population") & (il.n_pairs > 0)].dropna(subset=["z_oracle", "g_mv_top1", "g_pw_top1"])
assert not il.unseparated.any()
CODES = ["ks", "perm", "ks_cl"]
NAME = {"ks": "paired KernelSHAP (KS)", "perm": "antithetic permutation", "ks_cl": "KS, Covert–Lee (KS-CL)"}
EDGES = np.array([0, .25, .5, .75, 1, 1.5, 2, 3, 4, 6, np.inf])
rng = np.random.default_rng(0)

def prep(code):
    x = il[il.estimator_code == code].copy()
    rcol, R = ("r_top1_h1", 50) if code == "ks" else ("r_top1", 100)
    x = x.dropna(subset=[rcol])
    sh = (lambda g: g) if a.no_shrink else (lambda g: (R * g + 1) / (R + 2))
    x["r"], x["gmv"], x["gpw"] = x[rcol], sh(x.g_mv_top1), sh(x.g_pw_top1)
    x["bin"] = np.digitize(x.z_oracle, EDGES[1:-1])
    x["cl"] = pd.factorize(x.dataset + "/" + x.model + "/" + x.instance.astype(str))[0]
    return x

def binned(x, cols, nb=len(EDGES) - 1, B=500):
    """per bin: mean of each col, and a cluster-bootstrap interval of the mean of cols[0]"""
    n = x.cl.nunique()
    S = {c: np.zeros((n, nb)) for c in cols}; N = np.zeros((n, nb))
    np.add.at(N, (x.cl.to_numpy(), x.bin.to_numpy()), 1)
    for c in cols: np.add.at(S[c], (x.cl.to_numpy(), x.bin.to_numpy()), x[c].to_numpy())
    mean = {c: S[c].sum(0) / np.maximum(N.sum(0), 1) for c in cols}
    idx = rng.integers(0, n, size=(B, n))
    bs = np.stack([S[cols[0]][i].sum(0) / np.maximum(N[i].sum(0), 1) for i in idx])
    return mean, np.percentile(bs, [2.5, 97.5], axis=0), N.sum(0)

fs.apply()
W = fs.VENUE["text_width_in"]; H = 2.55
fig = plt.figure(figsize=(W, H))
XL = 9.0  # plotting position of the open last bin (z >= 6)
axa = fig.add_axes([0.095, 0.30, 0.355, 0.56])
ECOL = {"ks": "#222222", "perm": "#56B4E9", "ks_cl": "#E69F00"}
EMK = {"ks": "o", "perm": "^", "ks_cl": "s"}
EN = {"ks": "KS", "perm": "perm", "ks_cl": "KS-CL"}
zb = {}
for k, code in enumerate(CODES):
    x = prep(code)
    mean, ci, n = binned(x, ["r", "gmv", "gpw"])
    zbin = np.array([x[x.bin == b].z_oracle.mean() for b in range(len(EDGES) - 1)])
    zbin[-1] = XL
    ok = n > 0
    sh = 10 ** ((k - 1) * 0.035)    # small horizontal offset so the three intervals do not overlap
    axa.plot(zbin[ok], mean["gmv"][ok], color=ECOL[code], ls="-", lw=1.1, alpha=0.9)
    axa.errorbar(zbin[ok] * sh, mean["r"][ok], yerr=np.clip([mean["r"][ok] - ci[0][ok], ci[1][ok] - mean["r"][ok]], 0, None),
                 fmt=EMK[code], color=ECOL[code], ms=3.0, lw=0.7, capsize=1.0, zorder=4, mfc=ECOL[code] if code != "ks" else "white")
    zb[code] = (zbin, mean["gpw"], n)
zbin, gpw, n = zb["ks_cl"]
axa.plot(zbin[n > 0], gpw[n > 0], color="#888888", ls="--", lw=1.0)
axa.set_xscale("log"); axa.set_xlim(0.08, 14)
axa.set_xticks([0.1, 1, XL]); axa.set_xticklabels(["0.1", "1", "$\\geq$6"]); axa.minorticks_off()
axa.set_ylim(0.35, 1.02); axa.set_ylabel("top-1 reliability", labelpad=2)
axa.set_xlabel("resolvability $z$ = gap$/\\sigma$", labelpad=1)
h = [Line2D([], [], color=ECOL[c], marker=EMK[c], ms=3.0, lw=1.1, mfc=ECOL[c] if c != "ks" else "white", label=EN[c]) for c in CODES]
h.append(Line2D([], [], color="#888888", ls="--", lw=1.0, label="pairwise $\\Phi(z)$"))
axa.legend(handles=h, loc="lower right", handlelength=1.8, borderaxespad=0.2, labelspacing=0.25, fontsize=7)
fig.text(0.012, 0.955, "(a) top-1: measured vs Gaussian plug-in", fontsize=8, va="center", ha="left")
# (b) E3
e3 = pd.read_csv(f("e3_prediction.csv")); e3 = e3[e3.tau == 0.9]
CAT = [("kernel_paired", "oracle"), ("kernel_paired", "inrun_split"), ("permutation_antithetic", "oracle"),
       ("permutation_antithetic", "inrun"), ("kernel_paired_cl", "oracle"), ("kernel_paired_cl", "inrun")]
SRC = {"oracle": "pilot", "inrun_split": "1 run", "inrun": "1 run"}
ESHORT = {"kernel_paired": "KS", "permutation_antithetic": "perm", "kernel_paired_cl": "KS-CL"}
CL = ["top1", "topk3", "sign"]; off = {"top1": -0.27, "topk3": 0.0, "sign": 0.27}
ax = fig.add_axes([0.575, 0.30, 0.415, 0.56])
for i, (est, src) in enumerate(CAT):
    for c in CL:
        r = e3[(e3.estimator == est) & (e3.sigma_source == src) & (e3.claim == c)]
        v = r.log2_error.to_numpy(); hollow = r.op_measured_at_or_below_m0.to_numpy().astype(bool)
        good = ~np.isnan(v)
        if not good.any():
            ax.scatter([i + off[c]], [-1.95], marker="x", s=12, color=fs.CLAIM_COLOR[c], lw=0.9, clip_on=False, zorder=3); continue
        y = v[good]; hl = hollow[good]
        order = np.argsort(y, kind="stable"); y, hl = y[order], hl[order]
        xs = np.empty(len(y))
        for yy in np.unique(np.round(y)):  # spread dots at (nearly) the same height
            m = np.round(y) == yy; xs[m] = np.linspace(-0.11, 0.11, m.sum()) if m.sum() > 1 else 0
        ax.scatter(i + off[c] + xs, y, s=8, marker=fs.CLAIM_MARKER[c], facecolors=np.where(hl, "white", fs.CLAIM_COLOR[c]).tolist(),
                   edgecolors=fs.CLAIM_COLOR[c], linewidths=0.7, zorder=3)
        ax.plot([i + off[c] - 0.1, i + off[c] + 0.1], [np.median(y)] * 2, color=fs.CLAIM_COLOR[c], lw=1.3, zorder=2)
ax.axhspan(-1, 1, color="#EEEEEE", zorder=0)
ax.axhline(0, color=fs.INK, lw=0.6)
ax.set_xticks(range(len(CAT)))
ax.set_xticklabels([f"{ESHORT[e]}\n{SRC[s]}" for e, s in CAT])
ax.set_xlim(-0.55, len(CAT) - 0.45); ax.set_ylim(-2.4, 5.7)
ax.set_yticks([-2, 0, 2, 4])
ax.set_ylabel("operating point,\nlog$_2$ predicted/measured", labelpad=2)
ax.tick_params(axis="x", pad=2)
fig.text(0.51, 0.955, "(b) budget rule from $\\sigma$: predicted $-$ measured", fontsize=8, va="center", ha="left")
h = [Line2D([], [], lw=0, marker=fs.CLAIM_MARKER[c], ms=4, color=fs.CLAIM_COLOR[c], label=fs.CLAIM_LABEL[c].replace(" feature", "")) for c in CL]
h += [Line2D([], [], lw=0, marker="o", ms=4, mfc="white", color="#555555", label="untestable (at/below pilot)"),
      Line2D([], [], lw=0, marker="x", ms=4, color="#555555", label="no cell reached")]
fig.legend(handles=h, loc="lower right", ncol=3, bbox_to_anchor=(1.0, 0.0), handletextpad=0.2, columnspacing=0.9, fontsize=7, labelspacing=0.2)
manifest.check_min_font(fig, fs.VENUE["min_font_pt"])
fig.savefig(a.out)
inputs = [f("instance_level.parquet"), f("e3_prediction.csv")]
manifest.record(a.out, "scripts/fig3_plugin.py", inputs)
print("wrote", a.out)

if a.resid_out:
    fig, axs = plt.subplots(1, 3, figsize=(W, 2.35), sharey=True)
    for k, code in enumerate(CODES):
        ax = axs[k]; x = prep(code)
        x["res"] = x.r - x.gmv
        for d in fs.DATASETS:
            g = x[x.dataset == d].groupby("budget").res.agg(["mean", "sem"]).reset_index()
            ax.errorbar(g.budget, g["mean"], yerr=1.96 * g["sem"], color="#333333", marker=fs.DATASET_MARKER[d], ms=3.5 if d != "german" else 5,
                        lw=0.8, capsize=1.2, label=fs.DATASET_LABEL[d].split(" ")[0], ls={"german": "-", "pima": "--", "acs": ":"}[d])
        ax.axhline(0, color=fs.INK, lw=0.6); ax.set_xscale("log")
        ax.set_title(NAME[code], fontsize=8); ax.set_xlabel("model evaluations per run")
        if k == 0: ax.set_ylabel("measured $-$ predicted\ntop-1 reliability")
    axs[0].legend(loc="lower right", frameon=False, handlelength=2.4)
    fig.tight_layout()
    manifest.check_min_font(fig, fs.VENUE["min_font_pt"])
    fig.savefig(a.resid_out)
    manifest.record(a.resid_out, "scripts/fig3_plugin.py", inputs[:1])
    print("wrote", a.resid_out)
