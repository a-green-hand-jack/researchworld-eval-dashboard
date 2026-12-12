"""E1: synthetic data with known g = E[Y | f(,x)]; closed-form variances of the estimators in the Brief."""
import zlib
import numpy as np
from scipy.optimize import brentq
from numpy.polynomial.hermite_e import hermegauss

from . import estimators as E

_X, _W = hermegauss(200)
_W = _W / np.sqrt(2 * np.pi)  # E_{N(0,1)}[h] = sum(W * h(X))
ROOT = 20261206


def Eg(h):
    """E_{N(0,1)}[h(f)], composite Gauss-Legendre on [-12, 0.5] and [0.5, 12] (the break point of the 'step' shape).
    (RC4: the first version used 200-node Gauss-Hermite, which is inexact for the discontinuous step.)"""
    t, w = np.polynomial.legendre.leggauss(400)
    tot = 0.0
    for a, b in ((-12.0, 0.5), (0.5, 12.0)):
        x = 0.5 * (b - a) * t + 0.5 * (b + a)
        tot += 0.5 * (b - a) * np.sum(w * h(x) * np.exp(-0.5 * x * x) / np.sqrt(2 * np.pi))
    return float(tot)


def Eg_gh(h):
    """the original 200-node Gauss-Hermite rule (kept to reproduce the first, uncorrected predictions)"""
    return float(np.sum(_W * h(_X)))


RAW = {"quad": lambda f: f**2, "cubic": lambda f: f**3, "step": lambda f: (f > 0.5).astype(float),
       "sine": lambda f: np.sin(2 * f)}


def shape(name):
    """h_s orthonormalised against {1, f} under N(0,1): returns vectorised h with E h=0, E hf=0, Var h=1."""
    h0 = RAW[name]
    m0 = Eg(h0); b = Eg(lambda f: h0(f) * f)
    r = lambda f: h0(f) - m0 - b * f
    s = np.sqrt(Eg(lambda f: r(f) ** 2))
    return lambda f: r(f) / s


def expit(z):
    return 1 / (1 + np.exp(-z))


class DGP:
    """kind: 'gauss' (Y=g+eps, sigma=1), 'bern' (Y~Bern(expit(a+b f+c h))), 'binf' (f=1[Z>0], g affine),
    'xinfo' (f~N(0,1), X~N(0,1), g=m+beta f+gamma x; the predictor sees f only)."""

    def __init__(self, kind, shape_name="quad", c2=0.0, beta=1.0, gamma2=0.0, target_bern=None, binY="gauss"):
        self.kind, self.shape_name, self.c2, self.beta, self.gamma2, self.binY = kind, shape_name, c2, beta, gamma2, binY
        self.m = 0.5
        if kind == "gauss":
            h = shape(shape_name); c = np.sqrt(c2)
            self.g = lambda f: self.m + beta * f + c * h(f)
            self.mu, self.Vf, self.Vr, self.sig2, self.beta_ = self.m, 1.0, c2, 1.0, beta
        elif kind == "unif":  # f ~ U(-sqrt3, sqrt3), g exactly quadratic (E5: polynomial learners are well specified for deg>=2)
            c = np.sqrt(c2)
            self.g = lambda f: self.m + beta * f + c * (f**2 - 1) / np.sqrt(0.8)
            self.mu, self.Vf, self.Vr, self.sig2, self.beta_ = self.m, 1.0, c2, 1.0, beta
        elif kind == "bern":
            h = shape(shape_name)
            a, b = -0.5, 1.0

            def stats(c):
                p = lambda f: expit(a + b * f + c * h(f))
                mu = Eg(p); bet = Eg(lambda f: p(f) * f)
                var_g = Eg(lambda f: p(f) ** 2) - mu**2
                sig2 = Eg(lambda f: p(f) * (1 - p(f)))
                return p, mu, bet, var_g - bet**2, sig2

            if target_bern is not None:
                fun = lambda c: stats(c)[3] / stats(c)[4] - target_bern
                lo = fun(0.0)
                if lo > 0: raise ValueError(f"baseline V_r/sig2 {lo+target_bern:.3f} already above target")
                c = brentq(fun, 0.0, 8.0)
            else:
                c = 0.0
            self.c = c
            self.g, self.mu, self.beta_, self.Vr, self.sig2 = stats(c)
            self.Vf = 1.0
        elif kind == "binf":
            self.g = lambda f: self.m + beta * (f - 0.5) if binY == "gauss" else 0.2 + 0.5 * f
            if binY == "gauss":
                self.mu, self.Vf, self.Vr, self.sig2, self.beta_ = self.m, 0.25, 0.0, 1.0, beta
            else:
                self.mu, self.Vf, self.Vr, self.beta_ = 0.45, 0.25, 0.0, 0.5
                self.sig2 = 0.5 * 0.2 * 0.8 + 0.5 * 0.7 * 0.3
        elif kind == "xinfo":
            self.mu, self.Vf, self.Vr, self.sig2, self.beta_ = self.m, 1.0, gamma2, 1.0, beta
        else:
            raise ValueError(kind)

    def key(self):
        return f"{self.kind}|{self.binY}|{self.shape_name}|{self.c2:.3f}|{self.beta}|{self.gamma2:.3f}|{self.Vr:.5f}"

    def draw(self, rng, R, M):
        """returns f (R,M) (the predictor output), gfull (R,M) (E[Y|Z]), Y (R,M)"""
        z = rng.uniform(-np.sqrt(3), np.sqrt(3), (R, M)) if self.kind == "unif" else rng.standard_normal((R, M))
        if self.kind == "binf":
            f = (z > 0).astype(float); g = self.g(f)
        elif self.kind == "xinfo":
            x = rng.standard_normal((R, M)); f = z
            g = self.m + self.beta * f + np.sqrt(self.gamma2) * x
        else:
            f = z; g = self.g(f)
        if self.kind == "bern" or (self.kind == "binf" and self.binY == "bern"):
            Y = (rng.random((R, M)) < g).astype(float)
        else:
            Y = g + rng.standard_normal((R, M))
        return f, g, Y

    def predicted(self, n, N):
        """closed-form variances (Brief)"""
        Vg = self.beta_**2 * self.Vf + self.Vr; s2, Vr, b, Vf = self.sig2, self.Vr, self.beta_, self.Vf
        return dict(classical=(s2 + Vg) / n, ppi=(s2 + Vr + (b - 1) ** 2 * Vf) / n + Vf / N,
                    ppipp_oracle=(s2 + Vr) / n + b**2 * Vf / (n + N), eff_oracle=s2 / n + Vg / (n + N),
                    cross_oracle=s2 / n + Vg / N,
                    ppipp_clip_oracle=self.var_lam(min(b * N / (n + N), 1.0), n, N))

    def var_lam(self, lam, n, N):
        """variance of lam*mean_U f + mean_L(Y - lam f) for a fixed lam"""
        return (self.sig2 + self.Vr + (self.beta_ - lam) ** 2 * self.Vf) / n + lam**2 * self.Vf / N


def lam_hat_rows(Y, fl, fu):
    n, N = Y.shape[1], fu.shape[1]
    pt = fu.mean(1) + (Y - fl).mean(1)
    gr = Y - pt[:, None]; gh = fl - pt[:, None]
    cov = 2.0 * np.mean((gr - gr.mean(1, keepdims=True)) * (gh - gh.mean(1, keepdims=True)), axis=1)
    vh = np.concatenate([gh, fu - pt[:, None]], axis=1).var(1, ddof=1)
    return np.clip(np.where(vh > 0, cov / (2 * (1 + n / N) * vh), 0.0), 0, 1)


METHODS = ["classical", "ppi", "ppipp_oracle", "ppipp_hat", "eff_oracle", "cross_oracle"]


def run_cell(dgp, n, N, R, chunk=500, extra=()):
    """returns per-method squared errors (R,) arrays about the exact true mean, paired across methods.
    extra=('ppipp_clip_oracle',) adds PPI++ with the oracle lambda clipped to [0,1] (E1b)."""
    key = f"{dgp.key()}|{n}|{N}"
    e = {m: np.empty(R) for m in METHODS + list(extra)}
    for ci, r0 in enumerate(range(0, R, chunk)):
        Rc = min(chunk, R - r0)
        rng = np.random.default_rng(np.random.SeedSequence([ROOT, zlib.crc32(key.encode()), ci]))
        f, g, Y = dgp.draw(rng, Rc, n + N)
        fl, fu, gl, gu, Yl = f[:, :n], f[:, n:], g[:, :n], g[:, n:], Y[:, :n]
        mu = dgp.mu
        rho = N / (n + N)
        th = {}
        th["classical"] = Yl.mean(1)
        th["ppi"] = fu.mean(1) + (Yl - fl).mean(1)
        lam_star = dgp.beta_ * N / (n + N)
        th["ppipp_oracle"] = lam_star * fu.mean(1) + (Yl - lam_star * fl).mean(1)
        lh = lam_hat_rows(Yl, fl, fu)
        th["ppipp_hat"] = lh * fu.mean(1) + (Yl - lh[:, None] * fl).mean(1)
        th["eff_oracle"] = rho * gu.mean(1) + (Yl - rho * gl).mean(1)
        th["cross_oracle"] = gu.mean(1) + (Yl - gl).mean(1)
        lc = min(lam_star, 1.0)
        th["ppipp_clip_oracle"] = lc * fu.mean(1) + (Yl - lc * fl).mean(1)
        for m in METHODS + list(extra):
            e[m][r0:r0 + Rc] = (th[m] - mu) ** 2
    return e
