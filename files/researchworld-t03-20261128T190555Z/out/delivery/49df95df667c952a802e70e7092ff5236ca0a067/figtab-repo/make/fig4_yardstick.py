"""Fig 4 (claim C3; appendix C): is estimator rerun noise below the variation practitioners already accept?

(a) top-3 disagreement (1 - mean pairwise agreement of top-3 sets) from three sources, per dataset x model (model seed 0):
    estimator reruns at the default budget (Covariance-Lee, 1x), resampling of the background data (reference phi*),
    retraining the model (test AUC within 0.01 of seed 0).
(b) paired per-instance mean differences with 95% bootstrap CI (e4_paired.csv): background - rerun, retrain - rerun
    (> 0: the source varies more than the rerun noise).
(c) retrain - background (re_minus_bg; > 0: retraining varies more than the background resample), including the rows that
    have no estimator reruns.
Right column: n instances and retrained models kept inside the AUC filter / retrained.
Rows without estimator reruns (explainer = none: German LR d = 8, 12, 16) have no black dot and no (b) entry; the cell with
too few retrained models (German d = 16 MLP: 2 of 10, results/STATUS.md) is not written to the result file and is
shown as an annotated empty row.
Inputs: results/summary/e4_floors.csv, e4_paired.csv.  Output: figures/fig4_yardstick.pdf
"""
import sys, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
import figstyle as fs
from data import read, need

K = 3
SRC = [("d_est", "estimator rerun", "o", "#000000"), ("d_bg", "background resample", "s", "#0072B2"), ("d_re", "model retrain", "^", "#D55E00")]
GREY = "0.35"
# cell absent from the result files: fewer than 3 retrained models inside the AUC filter (results/STATUS.md)
MISSING = [dict(dataset="german@16", d=16, model="mlp", note="no floor row: 2 of 10 retrained models within the AUC filter")]


def label(dataset, d, model):
    names = {"pima": "Pima", "acs": "ACS"}
    return f"{names.get(dataset, f'German d={d}')} {fs.MODEL_LABEL[model]}"


def main(out):
    fs.apply()
    fl = read("e4_floors.csv")
    pr = read("e4_paired.csv")
    need(fl, ["dataset", "d", "model", "explainer", "k", "n_inst", "R_retrain_kept", "R_retrain", "d_est", "d_bg", "d_re"], "e4_floors")
    need(pr, ["dataset", "d", "model", "explainer", "k", "contrast", "mean_diff", "lo", "hi"], "e4_paired")
    fl = fl[(fl.k == K) & fl.explainer.isin(["covK", "none"])]
    pr = pr[(pr.k == K) & pr.explainer.isin(["covK", "none"])]
    rows = [dict(r._asdict(), kind="cell") for r in fl.itertuples()]
    rows += [dict(m, kind="missing") for m in MISSING]
    rows.sort(key=lambda r: (r["d"], r["dataset"], r["model"]))
    n = len(rows)
    fig, axs = plt.subplots(1, 4, figsize=(fs.FULL, 0.2 * n + 0.95), sharey=True, gridspec_kw={"width_ratios": [1.15, 1.0, 0.8, 0.55]})
    a, b, c, t = axs
    y = np.arange(n)
    ok = [i for i, r in enumerate(rows) if r["kind"] == "cell"]
    for key, lab, m, col in SRC:
        a.plot([rows[i][key] for i in ok], y[ok], marker=m, color=col, ls="none", label=lab, ms=4)
    a.set(xlabel=f"top-{K} disagreement", xlim=(0, None))
    a.set_yticks(y); a.set_yticklabels([label(r["dataset"], r["d"], r["model"]) for r in rows]); a.invert_yaxis()
    a.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7, handletextpad=0.1, columnspacing=0.8, borderaxespad=0.1)

    def pair(ax, contrast, m, col, off, labtxt):
        first = True
        for i, r in enumerate(rows):
            if r["kind"] != "cell":
                continue
            q = pr[(pr.dataset == r["dataset"]) & (pr.model == r["model"]) & (pr.contrast == contrast)]
            if q.empty:
                continue
            q = q.iloc[0]
            ax.errorbar(q.mean_diff, i + off, xerr=[[q.mean_diff - q.lo], [q.hi - q.mean_diff]], color=col, marker=m, ms=4, ls="none", capsize=1.5,
                        elinewidth=0.8, label=labtxt if first else None)
            first = False

    pair(b, "bg_minus_est", "s", "#0072B2", -0.19, "background $-$ rerun")
    pair(b, "re_minus_est", "^", "#D55E00", 0.19, "retrain $-$ rerun")
    pair(c, "re_minus_bg", "D", "#009E73", 0.0, "retrain $-$ background")
    for ax, xl in ((b, "paired difference vs. rerun"), (c, "retrain $-$ background")):
        ax.axvline(0, color="0.4", lw=0.6)
        ax.set(xlabel=xl)
        ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=1, fontsize=7, handletextpad=0.1, borderaxespad=0.1)
    for i, r in enumerate(rows):
        if r["kind"] == "missing":
            a.text(0.01, i, "no floor row (2/10 models kept)", fontsize=7, color=GREY, va="center", ha="left", style="italic")
            t.text(0.0, i, "–, 2/10", fontsize=7, color=GREY, va="center", ha="left")
            continue
        kept = f"{int(r['R_retrain_kept'])}/{int(r['R_retrain'])}"
        t.text(0.0, i, f"{int(r['n_inst'])}, {kept}", fontsize=7, va="center", ha="left")
        if r["explainer"] == "none":
            b.text(0.02, i, "no reruns", fontsize=7, color=GREY, va="center", ha="left", style="italic")
    t.set_axis_off()
    t.set_title("$n$, kept", fontsize=7, loc="left", pad=2)
    a.tick_params(axis="y", length=0)
    print("fig4", fs.save(fig, out, fs.FULL))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fig4_yardstick.pdf")
