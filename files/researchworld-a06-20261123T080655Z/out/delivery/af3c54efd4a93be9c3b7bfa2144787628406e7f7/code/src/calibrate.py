"""Calibrate the synthetic generator (SynthWorld) to a real outcome matrix by matching summary statistics.
Stats (computed identically on the real matrix and on a large sample from the generator):
  pbar     mean accuracy over questions and configs
  vq       variance over questions of the per-question mean accuracy over configs (question difficulty)
  tau2     variance of the true accuracy of the configs (real: oracle-pool means with the binomial noise removed)
  sig2     mean per-config variance of the question-centred outcomes (paired noise, see theory.centred_noise_cov)
  keff     K_eff of the 60-config menu (extreme-value equivalent number of independent configs)
Parameters fitted: mu, sa, sg (idiosyncratic question x config noise), tb (spread of config effects), sf (low-rank, rank 3,
question x config interaction that makes configs correlated).
  python calibrate.py --matrix m.npz --menu_cols 0:60 --out results/synth_calibration.json"""
import argparse, json, os, sys, numpy as np
from scipy import optimize
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rwe.worlds import SynthWorld, default_attrs
from rwe import theory


def stats_of(Y, theta=None, N_O=None):
    """Y: [N, M] 0/1 working-pool outcomes. theta: true accuracies if known (synthetic); else deconvolved from Y."""
    pbar = Y.mean()
    vq = Y.mean(1).var()
    Cd, sig2 = theory.centred_noise_cov(Y)
    tau2 = float(np.var(theta, ddof=1)) if theta is not None else theory.tau2_hat(Y, Y.shape[0])
    ke, _ = theory.k_eff(Cd, K=Y.shape[1], rng=np.random.default_rng(0))
    return dict(pbar=float(pbar), vq=float(vq), tau2=float(tau2), sig2=float(sig2), keff=float(ke))


def make(par, M, grp, seed=0):
    mu, sa, sg, tb, sf = par
    return SynthWorld(M=M, mu=mu, sa=abs(sa), sg=abs(sg), tb=abs(tb), rho=0.0, sf=abs(sf), grp=grp, seed=seed)


def sim_stats(par, M, grp, N=6000, seed=1):
    w = make(par, M, grp)
    Y = w.draw(N, np.random.default_rng(seed))
    return stats_of(Y, theta=w.theta)


def fit(YW, grp, N=6000, x0=(-0.8, 1.2, 0.6, 0.15, 0.5)):
    tgt = stats_of(YW.astype(float))
    scale = dict(pbar=0.01, vq=0.003, tau2=None, sig2=None, keff=None)
    def loss(x):
        s = sim_stats(x, YW.shape[1], grp, N)
        l = ((s["pbar"] - tgt["pbar"]) / 0.01) ** 2 + ((s["vq"] - tgt["vq"]) / (0.05 * tgt["vq"])) ** 2
        l += (np.log(max(s["tau2"], 1e-8) / tgt["tau2"]) / 0.15) ** 2 + (np.log(s["sig2"] / tgt["sig2"]) / 0.05) ** 2
        l += (np.log(s["keff"] / tgt["keff"]) / 0.1) ** 2
        return l
    best = None
    for start in (x0, (-1.0, 0.8, 0.4, 0.2, 1.0), (-0.5, 1.5, 0.8, 0.1, 0.1)):
        r = optimize.minimize(loss, start, method="Nelder-Mead", options=dict(xatol=1e-3, fatol=1e-3, maxiter=250))
        if best is None or r.fun < best.fun:
            best = r
    par = best.x
    return dict(mu=float(par[0]), sa=abs(float(par[1])), sg=abs(float(par[2])), tb=abs(float(par[3])), sf=abs(float(par[4])), rho=0.0), tgt, sim_stats(par, YW.shape[1], grp, N * 3, seed=9), float(best.fun)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--matrix", required=True); ap.add_argument("--menu_cols", default="0:60"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    z = np.load(a.matrix); lo, hi = map(int, a.menu_cols.split(":"))
    ids = z["cfg_ids"][lo:hi] if "cfg_ids" in z else np.arange(lo, hi)
    grp = default_attrs(int(ids.max()) + 1)[ids, 0]
    par, tgt, fitted, f = fit(z["YW"][:, lo:hi], grp)
    out = dict(params=par, target=tgt, fitted=fitted, loss=f, M=int(hi - lo), grp=[int(g) for g in grp])
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("params", "target", "fitted", "loss")}, indent=1))
