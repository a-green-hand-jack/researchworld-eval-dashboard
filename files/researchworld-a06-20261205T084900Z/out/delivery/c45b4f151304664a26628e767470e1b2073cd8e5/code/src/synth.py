"""Synthetic arm: latent-difficulty x config-skill generator with known truth.

p(correct | question q, config c) = g + (1-g) * sigmoid(a * (theta_c - b_q)),  b_q ~ N(0,1).
theta_c = theta0 + tau * u_c; u_c is a smooth function of a d-dim latent config coordinate z_c (so that
local proposals find better configs: 'adaptivity has something to find'); a fraction of the skill variance
`indep` is config-specific noise. Configs of generator 'D' carry demos: their cells on their own demo
questions are correct with prob p_leak (answer visible in the prompt).
Pool = N questions drawn once; truth is the pool mean over the truth block (N large => fresh ~ population).
"""
import numpy as np
from core import Pool


def make_pool(N=20000, C=200, tau=0.1, theta0=-0.6, a=1.4, g=0.1, d=3, ell=0.8, indep=0.5, n_demo_cfg=0,
              p_leak=0.9, seed=0, M=12, n_gen=1, tag="synth"):
    rng = np.random.default_rng(seed)
    b = rng.normal(size=N)
    z = rng.uniform(-1, 1, size=(C, d))
    # smooth function of z: random Fourier features, standardised
    Wf = rng.normal(size=(d, 6)) / ell; ph = rng.uniform(0, 2 * np.pi, 6)
    f = np.cos(z @ Wf + ph).sum(1); f = (f - f.mean()) / f.std()
    u = np.sqrt(1 - indep) * f + np.sqrt(indep) * rng.normal(size=C)
    theta = theta0 + tau * u
    P = g + (1 - g) / (1 + np.exp(-a * (theta[None, :] - b[:, None])))
    gen = np.array(["S"] * C)
    R = np.arange(M)
    demos = [[] for _ in range(C)]
    if n_demo_cfg:
        for c in range(C - n_demo_cfg, C):
            gen[c] = "D"; demos[c] = list(rng.choice(R, 3, replace=False))
            P[demos[c], c] = p_leak
    # reference ('untuned') config: the S-config whose skill is closest to the median; excluded from the search candidates
    sidx = np.flatnonzero(gen == "S")
    ref = int(sidx[np.argmin(np.abs(theta[sidx] - np.median(theta[sidx])))]); gen[ref] = "Z"
    X = (rng.random(P.shape) < P).astype(np.uint8)
    sim = -np.sqrt(((z[:, None, :] - z[None, :, :]) ** 2).sum(-1))
    sim = np.exp(sim / 0.5)                     # locality kernel in config space
    return Pool(X=X, gen=gen, demos=demos, R=R, sim=sim, meta=dict(ref=ref, tag=tag, tau=tau, theta0=theta0, a=a, g=g, seed=seed,
                theta=theta, P=None))
