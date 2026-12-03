"""Fig. 5: (a) what predicts the price. Held-out R^2 of log(depth/m) on a board never used for fitting (leave-one-board-out over HELM,
OLLB sub-tasks, OLLB BBH), from the rule-specific gap to the leader alone (filled) and gap plus profile features (open); one marker per test board;
symmetric-log x axis (linear within +-1). Source: tables/R3_heldout_predictors.csv.
(b) calibration of the boost scale: the largest per-task gain over the six OLLB benchmarks of each fine-tune against its base model (one dot per pair, in score points: 1 point = 0.01 of the score range),
by parent size; bar = median with 95% base-cluster bootstrap interval, tick = 90th percentile; dashed lines = the budgets B = 5, 10, 20, 40 points of the price grid (the grid also has 2). Source: calib/calib_pairs.csv, calib/calib_summary.csv."""
import numpy as np, pandas as pd
from figcommon import *

A = args(__doc__)
RUL = ["mean", "geo", "min", "median", "q75", "borda", "plurality", "copeland", "q25"]
TB = {"helm57": ("o", "HELM"), "ollfine": ("s", "OLLB sub-tasks"), "ollbbh24": ("^", "OLLB BBH")}

def main():
    fig = plt.figure(figsize=(FULL, 2.9), constrained_layout=True)
    axa, axb = fig.subplots(1, 2, gridspec_kw=dict(width_ratios=[1.0, 1.0]))
    # (a)
    R = pd.read_csv(pathlib.Path(A.results) / "tables" / "R3_heldout_predictors.csv")
    for i, r in enumerate(RUL):
        for model, filled, dy in (("gap", True, -0.15), ("gap+profile", False, 0.15)):
            for tb, (mk, _) in TB.items():
                v = R[(R.rule == r) & (R.model == model) & (R.test == tb)].r2_test
                if len(v):
                    c = STYLE[r]["color"]
                    axa.plot(v.iloc[0], i + dy, marker=mk, color=c, mfc=c if filled else "white", mec=c, mew=0.9, ms=3.6, ls="none", alpha=0.95)
    axa.axvline(0.9, color="k", lw=0.7, ls="--"); axa.axvline(0, color="#888888", lw=0.6)
    axa.set_xscale("symlog", linthresh=1); axa.set_xlim(-40, 1.5); axa.set_xticks([-30, -10, -3, -1, 0, 1]); axa.set_xticklabels(["−30", "−10", "−3", "−1", "0", "1"])
    axa.xaxis.set_minor_locator(mpl.ticker.NullLocator())
    axa.set_yticks(range(len(RUL))); axa.set_yticklabels([STYLE[r]["label"] for r in RUL]); axa.invert_yaxis(); axa.grid(axis="y", visible=False)
    axa.set_xlabel("held-out R² of log depth / m"); axa.set_title("a  predicting the price", fontweight="bold")
    from matplotlib.lines import Line2D
    h = [Line2D([], [], marker="o", color="k", ls="none", mfc="k", ms=3.6), Line2D([], [], marker="o", color="k", ls="none", mfc="white", ms=3.6)] + \
        [Line2D([], [], marker=mk, color="#555555", ls="none", mfc="#555555", ms=3.6) for mk, _ in TB.values()]
    fig.legend(h, ["gap only", "gap + profile"] + [f"test board: {n}" for _, n in TB.values()], loc="outside lower left", ncol=5, fontsize=FS_SMALL, handletextpad=0.3, columnspacing=0.9)
    # (b)
    P = pd.read_csv(pathlib.Path(A.results) / "calib" / "calib_pairs.csv"); S = pd.read_csv(pathlib.Path(A.results) / "calib" / "calib_summary.csv")
    order = list(S.bucket); rng = np.random.default_rng(RNG_SEED)
    for i, b in enumerate(order):
        y = 100 * P[P.bucket == b].max_gain.values
        axb.plot(i + rng.uniform(-0.28, 0.28, len(y)), y, ".", color="#9a9a9a", ms=2.0, mew=0, alpha=0.6, zorder=2)
        s = S[S.bucket == b].iloc[0]
        axb.plot([i - 0.38, i + 0.38], [100 * s.max_gain_p50] * 2, color="k", lw=1.6, zorder=4)
        axb.plot([i, i], [100 * s.max_gain_p50_ci_lo, 100 * s.max_gain_p50_ci_hi], color="#0072B2", lw=1.8, zorder=3)
        axb.plot([i - 0.2, i + 0.2], [100 * s.max_gain_p90] * 2, color="#D55E00", lw=1.2, zorder=4)
    BUD = (5, 10, 20, 40)
    for B in BUD:
        axb.axhline(B, color="k", lw=0.5, ls="--")
    sec = axb.secondary_yaxis("right"); sec.set_yticks(BUD); sec.set_yticklabels([f"B = {B}" for B in BUD], fontsize=FS_SMALL); sec.tick_params(length=2)
    axb.set_xticks(range(len(order))); axb.set_xticklabels([f"{b}\n{int(S.pairs[i])}/{int(S.bases[i])}" for i, b in enumerate(order)], fontsize=FS_SMALL)
    axb.set_xlim(-0.6, len(order) - 0.4); axb.grid(axis="x", visible=False)
    axb.set_xlabel("parent size; pairs / distinct bases"); axb.set_ylabel("largest per-task gain, fine-tune − base (points)")
    axb.set_title("b  observed fine-tune gains", fontweight="bold")
    hb = [Line2D([], [], color="k", lw=1.6), Line2D([], [], color="#0072B2", lw=1.8), Line2D([], [], color="#D55E00", lw=1.2)]
    axb.legend(hb, ["median", "95% CI of median", "90th percentile"], loc="upper left", fontsize=FS_SMALL, handlelength=1.4, borderaxespad=0.1)
    save(fig, A.out, "fig_predict_calib")

if __name__ == "__main__":
    main()
