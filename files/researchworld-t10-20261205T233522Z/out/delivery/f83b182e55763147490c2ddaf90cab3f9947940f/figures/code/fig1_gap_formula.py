"""Fig. 1 (C1): measured vs closed-form relative variance gap of PPI++ (oracle lambda*) over the efficient estimator
(known g), E1 synthetic grid. Reads experiment-repo's native E1 file (results/e1_gap.csv):
one row per (scenario, n, N, method) with diff_meas, diff_se, diff_pred = Var(method) - Var(eff_oracle), paired.
The relative gap is diff / (sigma^2/n); sigma^2 is the file's own column, so measured and formula are scaled alike.
If an E1b file (scripts/run_e1b.py output, results/e1b_clip.csv) is present it adds the clip part: Var(ppi_py's lambda clipped
to [0,1], oracle) - Var(PPI++ unclipped, oracle) = diff_vs_free_*, against its own closed form."""
import glob
import os
import sys
import matplotlib.pyplot as plt
import pandas as pd
from common import *

Z999 = 3.2905  # DESIGN.md: 99.9% intervals for the E1 family
METHOD = "ppipp_oracle"
REQ = ["scenario", "kind", "shape", "Vr_over_sigma2", "sigma2", "n", "N", "R", "method", "diff_meas", "diff_se", "diff_pred"]


REQ_B = ["scenario", "Vr_over_sigma2", "sigma2", "beta", "n", "N", "method", "diff_vs_free_meas", "diff_vs_free_se",
         "diff_vs_free_pred"]
CLIP_METHOD = "ppipp_clip_oracle"


def series_of(r):
    s = r.scenario
    if s == "gauss_affine":
        return "affine $g$ ($V_r=0$)"
    if s.startswith("gauss"):
        return f"{r['shape']}" if s == "gauss" else f"{r['shape']}, $\\beta$=0.4"
    if s == "bern":
        return "Bernoulli $Y$"
    if s == "xinfo":
        return "$X$ informative"
    return "binary $f$ ($g$ affine)"


def write_caption(d, out):
    """Caption suggestion; every count and range is computed from the plotted rows."""
    e = d[~d.series.str.startswith("clip part")]
    # exact-identity cells (efficient and PPI++ are the same estimator, formula 0): measured difference is numerical zero
    # (RC4 counts them as identity checks, not as C1 cells; their MC interval is degenerate)
    ident = (e.diff_meas - e.diff_pred).abs() <= 1e-15
    dev = (e.rel_meas - e.rel_pred).abs()
    ok = (dev <= Z999 * e.rel_se) & ~ident
    t = e[~ident]
    clip = d[d.series.str.startswith("clip part")]
    cl = ("" if clip.empty else
          f" The clip series ({len(clip)} cells) shows the part of the gap of shipped PPI++ (\\texttt{{ppi\\_py}}, $\\hat\\lambda$ clipped to $[0,1]$) "
          f"over unclipped PPI++, against its closed form; the formula is inside the 99.9\\% interval in "
          f"{int(((clip.rel_meas - clip.rel_pred).abs() <= Z999 * clip.rel_se).sum())} of them "
          f"(only cells where the clip binds, i.e. formula $>0$).")
    reps = f"{e.R.min():,.0f}" if e.R.min() == e.R.max() else f"{e.R.min():,.0f} to {e.R.max():,.0f}"
    txt = (f"Closed-form variance gap of PPI++ (oracle weight $\\lambda^*$) over the efficient estimator, measured by simulation (known $g$) against the formula "
           f"$(V_r/\\sigma^2)\\,N/(n+N)$, in units of $\\sigma^2/n$: {len(e)} cells of the E1 grid "
           f"($n\\in[{int(e.n.min())},{int(e.n.max())}]$, $N\\in[{int(e.N.min())},{int(e.N.max())}]$, "
           f"$V_r/\\sigma^2\\in[{e.Vr_over_sigma2.min():g},{e.Vr_over_sigma2.max():g}]$, {reps} paired repetitions per cell); "
           f"the series are the shapes of the residual $r$ and the control scenarios. Panel (a): measured against formula (identity line); panel (b): the difference, "
           f"with 99.9\\% Monte Carlo intervals. {int(ok.sum())} of the {len(t)} non-degenerate cells have the formula inside the interval "
           f"({int(ident.sum())} further cells are exact identities, measured difference below $10^{{-15}}$); "
           f"largest absolute difference {dev[~ident].max():.3f} (in $\\sigma^2/n$)."
           f"{cl}")
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "fig1_caption.txt"), "w").write(txt + "\n")


def main():
    a = args(__doc__)
    style()
    # e1_gap.csv is the file experiment-repo names as the E1 result (RC4: first run with the step rows replaced by the rerun).
    # e1_firstrun_gh.csv, the superseded first run, is never plotted; it is only compared with e1_gap.csv by bytes.
    fr = os.path.join(a.results, "e1_firstrun_gh.csv")
    if os.path.exists(fr) and open(fr, "rb").read() == open(os.path.join(a.results, "e1_gap.csv"), "rb").read():
        print("WARNING: e1_gap.csv is byte-identical to e1_firstrun_gh.csv: the RC4 step rerun is not in it", file=sys.stderr)
    d = read(a.results, "e1_gap.csv", REQ)
    d = d[(d.method == METHOD) & d.diff_meas.notna()].copy()
    d["rel_meas"] = d.diff_meas * d.n / d.sigma2
    d["rel_se"] = d.diff_se * d.n / d.sigma2
    d["rel_pred"] = d.diff_pred * d.n / d.sigma2
    d["series"] = [series_of(r) for _, r in d.iterrows()]
    fb = sorted(glob.glob(os.path.join(a.results, "e1b_clip.csv")))   # run_e1b.py's output; e1b_clip_summary/_verdict are its summaries
    if fb:
        b = read(a.results, os.path.basename(fb[0]), REQ_B)
        b = b[(b.method == CLIP_METHOD) & b.diff_vs_free_meas.notna() & (b.diff_vs_free_pred > 0)].copy()
        b["rel_meas"] = b.diff_vs_free_meas * b.n / b.sigma2
        b["rel_se"] = b.diff_vs_free_se * b.n / b.sigma2
        b["rel_pred"] = b.diff_vs_free_pred * b.n / b.sigma2
        b["series"] = [f"clip part (shipped PPI++), $\\beta$={bb:g}" for bb in b.beta]
        d = pd.concat([d, b[d.columns.intersection(b.columns)]], ignore_index=True)
    write_caption(d, a.out)
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(FULL_W, 2.6))
    cols = list(OI.values())[1:]
    lim = float(max(d.rel_pred.max(), d.rel_meas.max())) * 1.06
    ax.plot([0, lim], [0, lim], color="0.4", lw=0.8, zorder=1)
    bx.axhline(0, color="0.4", lw=0.8, zorder=1)
    for i, name in enumerate(dict.fromkeys(d.series)):
        g = d[d.series == name]
        kw = dict(fmt=MARKERS[i % len(MARKERS)], ms=2.8, lw=0.5, capsize=0.8, color=cols[i % len(cols)], zorder=3)
        ax.errorbar(g.rel_pred, g.rel_meas, yerr=Z999 * g.rel_se, label=name, **kw)
        bx.errorbar(g.rel_pred, g.rel_meas - g.rel_pred, yerr=Z999 * g.rel_se, **kw)
    ax.set(xlim=(-0.02 * lim, lim), ylim=(-0.02 * lim, lim))
    ax.set_aspect("equal", adjustable="box")
    ax.set_title("(a) measured vs formula", loc="left")
    ax.set_xlabel(r"formula: $(V_r/\sigma^2)\,N/(n+N)$, or the clip part")
    ax.set_ylabel("measured relative variance gap")
    ax.legend(loc="upper left", handletextpad=0.2, borderaxespad=0.2, labelspacing=0.25, fontsize=TICK_PT)
    bx.set_title("(b) measured $-$ formula", loc="left")
    bx.set_xlabel("formula (as in a)")
    bx.set_ylabel("difference (bars: 99.9% MC interval)")
    fig.tight_layout(pad=0.4, w_pad=1.0)
    save(fig, a.out, "fig1_gap_formula.pdf")


if __name__ == "__main__":
    main()
