"""Fig. 3 (claim C4): the norm is a state, not a clock.

(a) total parameter norm vs tau = eta*lambda*step for several widths (one run per width,
`curves` joined to `runs`), marks at t_fit and t_gen. (b) `norm_scaling`: equilibrium norm
and norm at t_gen vs parameter count, log-log, with the analysis' fitted slopes
(`norm_slopes`) and the pre-committed acceptance bands. The committed band for ||theta(t_gen)|| (`predictions`, quantity norm_gen) is drawn in (b). The CV of the norm at t_gen per width (E3) is the separate appendix figure `app_norm_cv.pdf` (Outline rev. 6: first to move out of the main text).
"""
import argparse
import os
import numpy as np
from matplotlib.ticker import ScalarFormatter, NullFormatter
from . import style, io

BCOL = ["black", style.GREY]  # panels b, c monochrome: colour in panel a encodes width


def _main_cells(sc):
    """The primary confirmatory cells (standard parametrisation, tag t1_main) of the MLP."""
    return sc[(sc.arch == "mlp") & (sc.seed_set == "confirmatory") & (sc.param == "standard") & (sc.tag == "t1_main")]


def app_cv(out):
    sc = io.read_table("norm_scaling", ["arch", "width", "quantity", "cv", "n", "seed_set", "param", "tag"])
    d = _main_cells(sc[sc.quantity == "norm_gen"]).sort_values("width")
    fig, c = style.fig(1, 1, height_in=2.2, width_frac=0.5)
    c.plot(np.arange(len(d)), 100 * d.cv, "o-", color="black")
    c.set_xticks(np.arange(len(d))); c.set_xticklabels([f"{int(w)}\n({int(n)})" for w, n in zip(d.width, d.n)])
    c.axhline(5, color=style.GREY, ls="--", lw=0.8, label="E3 bound (5 %)")
    c.set_xlabel("width $d$ (seeds)"); c.set_ylabel(r"CV of $\|\theta(t_{gen})\|$ (%)"); c.legend()
    style.save(fig, out)
    io.write_numbers(out, {"norm_scaling": d.to_dict("records")})


MAX_CURVES = 5
# panel b series: (param, tag, f, eta_lam) -> label, colour, marker, filled; the primary cells carry the fitted slope.
# eta_lam None / f None stand for the primary cell's value
SERIES = [(("standard", "t1_main", None, None), "primary", "black", "o", True),
          (("standard", "t1_lrmult", None, None), "lr-multiplier arm", style.GREY, "s", False),
          (("muP", "t1_mup", None, None), r"$\mu$P-like", "black", "^", False),
          (("standard", "t1_main", None, 3e-3), r"$\eta\lambda$ = 3e-3", style.GREY, "D", True),
          (("standard", "t1_main", 0.5, None), "$f$ = 0.5", "black", "v", True)]


def main(out, f, eta_lam):
    runs = io.read_table("runs", ["run_id", "arch", "width", "f", "eta_lam", "seed", "seed_set", "tag", "param", "t_fit", "t_gen"])
    cur = io.read_table("curves", ["run_id", "step", "norm"])
    sc = io.read_table("norm_scaling", ["arch", "width", "params", "quantity", "median", "ci_lo", "ci_hi", "cv", "n",
                                        "seed_set", "param", "tag", "f", "eta_lam"])
    sl = io.read_table("norm_slopes", ["quantity", "slope", "ci_lo", "ci_hi", "band_lo", "band_hi"])
    r = runs[(runs.arch == "mlp") & np.isclose(runs.f, f) & np.isclose(runs.eta_lam, eta_lam) & (runs.seed_set == "confirmatory")
             & (runs.param == "standard") & (runs.tag == "t1_main") & runs.run_id.isin(cur.run_id)]
    r = r.sort_values(["width", "seed"]).drop_duplicates("width")  # one run per width: its lowest delivered seed
    if len(r) > MAX_CURVES:  # a legend of ten curves is not readable: an even spread over the widths, all in the numbers file
        r = r.iloc[np.unique(np.round(np.linspace(0, len(r) - 1, MAX_CURVES)).astype(int))]
    fig, (a, b) = style.fig(1, 2, height_in=2.8)
    try:
        pred = io.read_table("predictions", ["id", "quantity", "lo", "hi"])
    except FileNotFoundError:
        pred = None
    for i, (_, row) in enumerate(r.iterrows()):
        cc = cur[cur.run_id == row.run_id].sort_values("step")
        col = style.COLORS[i % 6]
        a.plot(cc.step * eta_lam, cc.norm, color=col, ls=style.LINESTYLES[i % 4], label=f"d = {int(row.width)}")
        for t, mk, filled in ((row.t_fit, "o", True), (row.t_gen, "^", False)):
            if np.isfinite(t):
                y = np.interp(t, cc.step, cc.norm)
                a.plot(t * eta_lam, y, mk, color=col, mfc=col if filled else "white", ms=4.5, zorder=5)
    a.plot([], [], "ko", ms=4.5, label=r"$t_{fit}$"); a.plot([], [], "k^", mfc="white", ms=4.5, label=r"$t_{gen}$")
    a.set_xlabel(r"$\tau=\eta\lambda\,t$"); a.set_ylabel(r"$\|\theta\|_2$"); a.set_xscale("log")
    a.set_title(f"MLP, f = {f:g}, one seed per width"); style.panel_label(a, "a")
    g = sc[(sc.quantity == "norm_gen") & (sc.arch == "mlp") & (sc.seed_set == "confirmatory")
]
    for (pa, tg, f_, e_), nm, col, mk, filled in SERIES:
        d = g[(g.param == pa) & (g.tag == tg) & np.isclose(g.f, f if f_ is None else f_)
              & np.isclose(g.eta_lam, eta_lam if e_ is None else e_)].sort_values("params")
        if d.empty:
            continue
        y = d["median"].values
        b.errorbar(d.params, y, yerr=[y - d.ci_lo.values, d.ci_hi.values - y], color=col,
                   marker=mk, mfc=col if filled else "white", ms=4.5, ls="none", capsize=1.5,
                   elinewidth=0.7, label=nm)
    if pred is not None and (pred.quantity == "norm_gen").any():
        q = pred[pred.quantity == "norm_gen"].iloc[0]
        allr = runs[(runs.arch == "mlp") & (runs.seed_set == "confirmatory") & runs.norm_gen.notna()]
        if "arm" in allr.columns:  # the scope arm (other operations and prime) is not the study the committed band is about
            allr = allr[allr.arm != "scope"]
        if "gen_censored" in allr.columns:
            allr = allr[~allr.gen_censored.astype(bool)]
        out_ = allr[(allr.norm_gen < q.lo) | (allr.norm_gen > q.hi)]
        rng = np.random.default_rng(0)  # fixed jitter so that stacked runs of one cell are not drawn on top of each other
        for (pa, tg, f_, e_), nm, col, mk, filled in SERIES:
            o = out_[(out_.param == pa) & (out_.tag == tg) & np.isclose(out_.f, f if f_ is None else f_)
                     & np.isclose(out_.eta_lam, eta_lam if e_ is None else e_)]
            if len(o):
                b.plot(o.params.values * np.exp(rng.uniform(-0.05, 0.05, len(o))), o.norm_gen.values, mk, color=col, ms=3.2,
                       mfc=col if filled else "white", ls="none", zorder=4)
        b.plot([], [], "o", mfc="none", mec="black", ms=3.2, ls="none", label=f"runs outside band: {len(out_)}, by arm")
    s = sl[sl.quantity == "norm_gen"]
    d0 = g[(g.param == "standard") & (g.tag == "t1_main") & np.isclose(g.f, f) & np.isclose(g.eta_lam, eta_lam)].sort_values("params")
    if len(s) and len(d0) > 1:
        s = s.iloc[0]
        x = np.array([d0.params.min(), d0.params.max()])
        ref = np.sqrt(x[0] * x[-1])
        yref = np.exp(np.interp(np.log(ref), np.log(d0.params), np.log(d0["median"])))
        acc = "" if not np.isfinite(s.band_lo) else f" (accept {s.band_lo:g}\u2013{s.band_hi:g})"
        b.plot(x, yref * (x / ref) ** s.slope, color="black", lw=0.9,
               label=rf"slope {s.slope:.3f} [{s.ci_lo:.3f}, {s.ci_hi:.3f}]{acc}")
    b.set_xscale("log")
    style.plain_log_axis(b, "x")
    b.set_xlabel("parameters"); b.set_ylabel(r"$\|\theta(t_{gen})\|_2$"); b.set_title("Norm at generalisation"); style.panel_label(b, "b")
    if pred is not None:
        for _, q in pred[pred.quantity == "norm_gen"].iterrows():
            b.axhspan(q.lo, q.hi, facecolor="0.85", alpha=0.5, lw=0, zorder=0, label=f"committed band [{q.lo:g}, {q.hi:g}]")
    hs = [ax.get_legend_handles_labels() for ax in (a, b)]
    style.legend(fig, sum((h[0] for h in hs), []), sum((h[1] for h in hs), []), ncol=3, handlelength=2)
    style.save(fig, out)
    io.write_numbers(out, {"f": f, "eta_lam": eta_lam, "norm_scaling": g.to_dict("records"),
                           "norm_slopes": sl.to_dict("records"), "runs_outside_band": None if pred is None else out_.drop(columns=[c for c in out_.columns if c.startswith("ev_")]).to_dict("records"), "runs_shown": r.drop(columns=[c for c in r.columns if c.startswith("ev_")]).to_dict("records")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="figures/fig3_norm_state.pdf")
    ap.add_argument("--f", type=float, default=0.3)
    ap.add_argument("--eta-lam", type=float, default=1e-3)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    main(a.out, a.f, a.eta_lam)
    app_cv(os.path.join(os.path.dirname(a.out) or ".", "app_norm_cv.pdf"))
