"""Fig. 6 (claim C4, H3' held-out): when does the design-based (Hajek) estimator beat REG-L?  Held-out suite h3ho only (group == held-out, 332 cells).
Inputs: results/tables/h3_regime.csv, h3_summary.csv, h3_rprime.csv.
(a) regime map: x = N_e,min (log), y = s/|B| (log); cells with B = 0 (|B| < 1e-9: the 60 linear-response cells) on a 'no bias' strip at the top, where the
    vertical position inside the strip is the noise level sigma (0.15, 0.5, 1.5 from bottom to top) and carries no s/B. Colour = measured winner,
    shape = predicted winner (declared rule, h3_regime.pred_winner), hollow = borderline (predicted MSE ratio within a factor 1.25 of 1).
    Dashed black line: bias-limited boundary s/|B| = sqrt(N_e,min / c) of the declared rule, c = median V_H N_e,min / s^2 (V_H = Vbrief_k0): a guide, exact only
    when the design variance of REG-L is negligible against B^2 and P_def >= .5.  Dotted box: R' = {N_e,min >= 25 and s/|B| <= 2}: exact in this plane.
(b) measured vs predicted ln(MSE_Hajek / MSE_REG-L) (natural log, as h3_summary) on the cells where Hajek is defined in >= 50% of replicates (n_def50 = 229); y = x, OLS line.
(c) accuracy of the winner by family: declared rule, R', always-REG-L, on decisive cells; R' and the declared rule also on the in-sample (development) ER cells."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from figlib import *

apply_style()
reg = table("h3_regime"); H = reg[reg.group == "held-out"].copy()
smry = table("h3_summary"); rp = table("h3_rprime")
assert len(H) == 332

# ---------------- (a)
NOB = H.B.abs() < 1e-9
assert NOB.sum() == 60 and (H[NOB].rname == "lin").all() and (H[~NOB].rname != "lin").all()
c_line = float(np.median(H.Vbrief_k0 * H.N_e_min / H.s_noise ** 2))
line_pred = np.where(H.s_over_B.where(~NOB, np.inf) < np.sqrt(H.N_e_min / c_line), "Hajek", "REG-L")
agree = int((line_pred == H.pred_winner).sum())
print("bias-limited line (c = %.3f) reproduces the declared prediction in %d / 332 cells" % (c_line, agree))
Rp = (H.N_e_min >= 25) & (H.s_over_B <= 2) & ~NOB
print("R' flags %d cells; Hajek wins %d of them" % (Rp.sum(), (Rp & (H.meas_winner == "Hajek")).sum()))
XLO, XHI, YLO, YHI = 1.5e-3, 300.0, 0.25, 300.0
STRIP = {0.15: 60.0, 0.5: 95.0, 1.5: 150.0}
COL = {"Hajek": VERMILION, "REG-L": BLUE, "tie": GREY}
MK = {"Hajek": "s", "REG-L": "o"}

fig = new_fig(2.95)
gs = fig.add_gridspec(3, 3, width_ratios=[1.4, 1.1, 1.1], height_ratios=[0.075, 0.075, 1])
ax = fig.add_subplot(gs[2, 0])
ys = np.where(NOB, H.sig.map(STRIP), H.s_over_B.where(~NOB, 1.0))
H["ypl"] = ys
for pw in ("REG-L", "Hajek"):
    for mw in ("REG-L", "tie", "Hajek"):
        for bord in (False, True):
            d = H[(H.pred_winner == pw) & (H.meas_winner == mw) & (H.borderline == bord)]
            if not len(d):
                continue
            ax.plot(d.N_e_min, d.ypl, ls="none", marker=MK[pw], ms=3.4 if pw == "REG-L" else 3.1, mew=0.7, mec=COL[mw],
                    mfc="white" if bord else COL[mw], alpha=0.85, zorder=3)
xx = np.logspace(np.log10(XLO), np.log10(XHI), 50)
ax.plot(xx, np.sqrt(xx / c_line), color=BLACK, lw=0.9, ls=(0, (4, 2)), zorder=2)
ax.add_patch(Rectangle((25, YLO), XHI - 25, 2 - YLO, fill=False, ec=BLACK, lw=0.8, ls=":", zorder=2))
ax.axhline(30, color=GREY, lw=0.5, zorder=1)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(XLO, XHI); ax.set_ylim(YLO, YHI)
ax.set_xticks([1e-2, 1e-1, 1, 10, 100]); ax.set_xticklabels(["0.01", "0.1", "1", "10", "100"])
ax.set_yticks([0.3, 1, 3, 10, 95]); ax.set_yticklabels(["0.3", "1", "3", "10", "$B$=0"]); ax.minorticks_off()
ax.set_xlabel("fewest exposed units (log)"); ax.set_ylabel(r"noise over bias $s/|B|$")
panel_label(ax, "(a)", x=0.0, y=1.0)

# ---------------- (b)
D = H[H.def_meas >= 0.5].copy()
assert len(D) == int(smry[(smry.group == "held-out") & (smry.fam == "ALL")].n_def50.iloc[0]) == 229
x = np.log(D.ratio_pred); y = np.log(D.mse_ratio)
sl, ic = np.polyfit(x, y, 1)
r2 = np.corrcoef(x, y)[0, 1] ** 2
S = smry[(smry.group == "held-out") & (smry.fam == "ALL")].iloc[0]
assert abs(sl - S.slope_logratio) < 5e-3 and abs(ic - S.intercept_logratio) < 5e-3 and abs(r2 - S.r2_logratio) < 5e-3  # natural log: slope, intercept and R^2 as in h3_summary
FAM = [("er", "ER", GREY, "o"), ("ba", "BA", ORANGE, "^"), ("rgg", "RGG", GREEN, "D"), ("sbm", "SBM", PINK, "P"),
       ("ws", "WS", BLACK, "v"), ("stanford3", "Stanford3", SKY, "*")]
ax2 = fig.add_subplot(gs[2, 1])
for f, lab, col, mk in FAM:
    d = D[D.fam == f]
    ax2.plot(np.log(d.ratio_pred), np.log(d.mse_ratio), ls="none", marker=mk, ms=2.8 if mk != "*" else 4.5, mfc=col, mec="none" if f == "er" else col,
             mew=0.3, alpha=0.55 if f == "er" else 0.9, label=lab, zorder=3)
lim = np.array([-5.8, 6.9])
ax2.plot(lim, lim, color=BLACK, lw=0.7, ls="--", zorder=2)
ax2.plot(lim, ic + sl * lim, color=VERMILION, lw=0.9, zorder=2)
ax2.axhline(0, color=GREY, lw=0.5, zorder=1); ax2.axvline(0, color=GREY, lw=0.5, zorder=1)
ax2.set_xlim(-5.5, 6.7); ax2.set_ylim(-4.1, 7.6)
ax2.set_xlabel("predicted ln MSE ratio (Hájek / REG-L)")
ax2.set_ylabel("measured ln MSE ratio (Hájek / REG-L)")
ax2.text(0.98, 0.03, "slope %.2f\nR² %.2f, $n$ = %d" % (sl, r2, len(D)), transform=ax2.transAxes, ha="right", va="bottom", fontsize=MIN_PT, linespacing=0.95)
panel_label(ax2, "(b)", x=0.0, y=1.0)

# ---------------- (c)
rows = [("all held-out", "ALL")] + [(lab, f) for f, lab, _, _ in FAM]
acc = []
for lab, f in rows:
    s = smry[(smry.group == "held-out") & (smry.fam == f)].iloc[0]
    r = rp[(rp.group == "held-out") & (rp.family == f)]
    dec = rp[(rp.group == "held-out") & (rp.family == f) & (rp.rule == "R'")].iloc[0]
    d_acc = float(r[r.rule == "H3' declared"].accuracy.iloc[0]); r_acc = float(r[r.rule == "R'"].accuracy.iloc[0])
    assert abs(d_acc - s.accuracy) < 1e-6
    acc.append((lab, int(dec.decisive), d_acc, r_acc, 1 - dec.hajek_wins / dec.decisive))
r = rp[(rp.group == "in-sample") & (rp.family == "ALL")]
ri = r[r.rule == "R'"].iloc[0]; di = r[r.rule == "H3' declared"].iloc[0]
acc.append(("ER, in-sample", int(ri.decisive), float(di.accuracy), float(ri.accuracy), 1 - ri.hajek_wins / ri.decisive))
assert abs(acc[0][4] - 262 / 323) < 1e-9
ax3 = fig.add_subplot(gs[2, 2])
yp = np.arange(len(acc))[::-1].astype(float); yp[-1] -= 0.5
for (lab, n, da, ra, ba), yy in zip(acc, yp):
    ax3.plot([ba], [yy], ls="none", marker="|", ms=7, mew=1.3, color=GREY, zorder=2)
    ax3.plot([da], [yy], ls="none", marker="o", ms=3.8, color=BLACK, zorder=3)
    ax3.plot([ra], [yy], ls="none", marker="D", ms=3.4, mfc="white", mec=BLACK, mew=0.8, zorder=3)
ax3.axhline(yp[-1] + 0.75, color=GREY, lw=0.5)
ax3.set_yticks(yp); ax3.set_yticklabels(["%s (%d)" % (l, n) for l, n, *_ in acc])
ax3.set_xlim(0.5, 1.02); ax3.set_ylim(yp[-1] - 0.6, yp[0] + 0.6)
ax3.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9, 1.0]); ax3.set_xticklabels(["50", "60", "70", "80", "90", "100"])
ax3.set_xlabel("winner correct (%)")
ax3.tick_params(axis="y", length=0)
panel_label(ax3, "(c)", x=0.0, y=1.0)
err = rp[(rp.group == "held-out") & (rp.family == "ALL")].set_index("rule")
n_err_decl = int(err.loc["H3' declared", "false_pos"] + err.loc["H3' declared", "false_neg"]); fp = int(err.loc["H3' declared", "false_pos"])
n_err_r = int(err.loc["R'", "false_pos"] + err.loc["R'", "false_neg"]); fn_r = int(err.loc["R'", "false_neg"])
print("declared errors %d, of which rule says Hajek and REG-L wins %d; R' errors %d, of which rule says REG-L and Hajek wins %d" % (n_err_decl, fp, n_err_r, fn_r))
assert n_err_decl == 26

# legends in strips above the panels
def strip(r, c0, c1):
    a = fig.add_subplot(gs[r, c0:c1]); a.axis("off"); return a
def mk(m, ms, fc, ec, **kw):
    return Line2D([], [], ls="none", marker=m, ms=ms, mfc=fc, mec=ec, mew=0.7, **kw)
strip(0, 0, 2).legend(handles=[mk("o", 3.4, BLUE, BLUE, label="REG-L wins"), mk("s", 3.1, VERMILION, VERMILION, label="Hajek wins"), mk("o", 3.4, GREY, GREY, label="tie"),
                               mk("o", 3.4, "none", BLACK, label="rule: REG-L"), mk("s", 3.1, "none", BLACK, label="rule: Hajek")],
                      loc="center left", ncol=5, columnspacing=0.7, handletextpad=0.1, borderaxespad=0.0)
strip(1, 0, 2).legend(handles=[mk("o", 3.4, "white", BLACK, label="hollow: borderline"), Line2D([], [], color=BLACK, lw=0.9, ls=(0, (4, 2)), label="declared-rule limit"),
                               Line2D([], [], color=BLACK, lw=0.8, ls=":", label="R′ box")],
                      loc="center left", ncol=3, columnspacing=0.7, handletextpad=0.3, handlelength=1.4, borderaxespad=0.0)
strip(0, 2, 3).legend(handles=[mk("o", 3.8, BLACK, BLACK, label="declared rule"), mk("D", 3.4, "white", BLACK, label="R′")],
                      loc="center left", ncol=2, columnspacing=0.7, handletextpad=0.1, borderaxespad=0.0)
strip(1, 2, 3).legend(handles=[Line2D([], [], ls="none", marker="|", ms=7, mew=1.3, color=GREY, label="always REG-L")],
                      loc="center left", handletextpad=0.1, borderaxespad=0.0)
ax2.legend(handles=[Line2D([], [], ls="none", marker=m, ms=3.0 if m != "*" else 4.5, mfc=col, mec=col, label=lab) for _, lab, col, m in FAM] + [Line2D([], [], color=BLACK, lw=0.7, ls="--", label="$y=x$"), Line2D([], [], color=VERMILION, lw=0.9, label="OLS")],
           loc="upper left", ncol=2, columnspacing=0.6, handletextpad=0.1, borderaxespad=0.1, labelspacing=0.15)
save(fig, "fig6_rule", max_h_in=3.0)
