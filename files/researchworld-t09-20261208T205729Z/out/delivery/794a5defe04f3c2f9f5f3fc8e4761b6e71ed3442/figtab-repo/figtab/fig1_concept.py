"""Fig 1 (claim: regression GATE is extrapolation; under Bernoulli the all-treated / all-control
exposures lie outside the realised exposure range, under graph-cluster randomisation they do not).

Computed, not drawn: one SBM draw, a concave-saturating response g(x), OLS of y on (z, x) with
x = treated-neighbour fraction, same code path as the study's setup. Illustrative generator only;
parameters are printed to stdout and into the caption note in the output .json.
Usage: python figtab/fig1_concept.py figures/fig1_concept.pdf
"""
import sys, json
import numpy as np
import matplotlib.pyplot as plt
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import style

N, K, D_IN, D_OUT, SEED, P = 3000, 30, 18.0, 2.0, 1, 0.5
A_DIRECT, STRENGTH = 1.0, 2.0

def g(x):                       # concave saturating spillover response
    return STRENGTH * (1 - np.exp(-3 * x)) / (1 - np.exp(-3))

def sbm(rng):
    blk = np.repeat(np.arange(K), N // K)
    m = N // K
    p_in, p_out = D_IN / m, D_OUT / (N - m)
    same = blk[:, None] == blk[None, :]
    prob = np.where(same, p_in, p_out)
    A = rng.random((N, N)) < prob
    A = np.triu(A, 1); A = A | A.T
    return A.astype(float), blk

def exposure(A, z):
    return (A @ z) / np.maximum(A.sum(1), 1)

def main(out):
    style.apply()
    rng = np.random.default_rng(SEED)
    A, blk = sbm(rng)
    deg = A.sum(1)
    designs = {
        "Bernoulli": (rng.random(N) < P).astype(float),
        "Graph-cluster": (rng.random(K) < P).astype(float)[blk],
    }
    xs = np.linspace(0, 1, 200)
    fig, axes = plt.subplots(1, 2, figsize=style.fig_size(1.0, 0.42), sharey=True)
    info = {"n": N, "clusters": K, "mean_degree": float(deg.mean()), "p": P, "seed": SEED}
    for ax, (name, z) in zip(axes, designs.items()):
        x = exposure(A, z)
        y = A_DIRECT * z + g(x) + rng.normal(0, 0.15, N)
        X = np.column_stack([np.ones(N), z, x])
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        gate_true = A_DIRECT + g(1.0) - g(0.0)
        gate_hat = beta[1] + beta[2]
        col = style.COL["bernoulli" if name == "Bernoulli" else "gcr"]
        ax.plot(xs, g(xs), color=style.COL["truth"], label="true response $g(x)$")
        # exposure component of the fit, centred so fit and truth agree at the mean realised exposure
        h = lambda t: g(x).mean() + beta[2] * (t - x.mean())
        ax.plot(xs, h(xs), color=style.COL["fit"], ls="--", label="OLS fit (linear in $x$)")
        # realised exposure distribution as a strip at the bottom
        ax.set_ylim(-1.1, 3.1)
        hax = ax.inset_axes([0, 0, 1, 0.2], sharex=ax)
        hax.hist(x, bins=40, range=(0, 1), color=col, alpha=0.85)
        hax.set_yticks([]); hax.set_xticks([]); hax.spines[:].set_visible(False)
        for xv, lab in [(0, "all-control"), (1, "all-treated")]:
            ax.axvline(xv, color=style.COL["grey"], lw=0.6, ls=":")
        for xv in (0.0, 1.0):
            ax.annotate("", xy=(xv, h(xv)), xytext=(xv, g(xv)),
                        arrowprops=dict(arrowstyle="<->", color=style.COL["gcr"], lw=1))
        ax.set_title(f"{name}: net GATE bias {gate_hat - gate_true:+.2f}", loc="left")
        ax.set_xlabel("neighbour treated fraction $x$")
        ax.set_xlim(-0.03, 1.03); ax.set_yticks([0, 1, 2, 3])
        info[name] = {"exposure_q01": float(np.quantile(x, .01)), "exposure_q99": float(np.quantile(x, .99)),
                      "gate_true": float(gate_true), "gate_hat": float(gate_hat)}
    axes[0].set_ylabel("exposure response")
    axes[0].legend(frameon=False, loc="upper left", bbox_to_anchor=(0.0, 0.98))
    style.check_min_type(fig)
    fig.savefig(out)
    json.dump(info, open(out.rsplit(".", 1)[0] + ".json", "w"), indent=1)
    print(json.dumps(info, indent=1))

if __name__ == "__main__":
    main(sys.argv[1])
