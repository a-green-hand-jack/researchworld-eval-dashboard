"""F7 (E1): does cross-validation reveal GATE error? Left: Spearman correlation across the 8 linear specifications between 5-fold CV MSE
and GATE MSE, per outcome shape (dots: 5 graph families, bar: median). Right: relative RMSE of the CV-selected specification vs the best one."""
import numpy as np
from common import *

setup()
cv = pd.read_csv(os.path.join(RES, "summary", "E1_cv_vs_error.csv"))
order = [s for s in SHAPE_ORDER if s in set(cv.o_shape)]
fig, axes = plt.subplots(1, 2, figsize=(FULL, 2.4))
ax = axes[0]
for i, s in enumerate(order):
    v = cv[cv.o_shape == s].rho_cv_vs_mse_across_specs.to_numpy()
    ax.plot(v, np.full(len(v), i), "o", color="#0072B2", ms=3, alpha=0.6, mec="none")
    ax.plot([np.median(v)] * 2, [i - 0.3, i + 0.3], color="k", lw=1.5)
ax.set_yticks(range(len(order))); ax.set_yticklabels([SHAPE_LABEL[s] for s in order]); ax.invert_yaxis()
ax.axvline(0, color="0.5", lw=0.6); ax.set_xlim(-0.3, 1.0)
ax.set_xlabel("Spearman: CV MSE rank vs GATE MSE rank\n(across 8 specifications; 1 = CV ranks them correctly)", fontsize=7)
ax = axes[1]
for i, s in enumerate(order):
    d = cv[cv.o_shape == s]
    sel, best, rf = d.rrmse_cv_selected.median(), d.rrmse_best_spec.median(), d.rrmse_reg_frac.median()
    ax.plot([best, sel], [i, i], color="0.6", lw=1)
    ax.plot(best, i, "o", color="#009E73", ms=4, label="best specification in hindsight" if i == 0 else None)
    ax.plot(sel, i, "s", color="#882255", ms=4, label="chosen per replicate by CV" if i == 0 else None)
    ax.plot(rf, i, "^", color=STYLE["reg_frac"][1], ms=3.5, label="fixed regression (reg_frac)" if i == 0 else None)
ax.set_yticks(range(len(order))); ax.set_yticklabels([]); ax.invert_yaxis()
ax.set_xlabel("relative RMSE of the GATE estimate\n(median over 5 graph families)", fontsize=7)
fig.tight_layout(w_pad=1.0, rect=(0, 0.1, 1, 1))
h, l = ax.get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=6.5, columnspacing=1.0)
save(fig, "F7_cv")
