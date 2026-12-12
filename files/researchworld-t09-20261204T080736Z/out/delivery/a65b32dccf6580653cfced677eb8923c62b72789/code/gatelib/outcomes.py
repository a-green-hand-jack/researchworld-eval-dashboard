"""Outcome model: y_i = alpha_i + tau z_i + Gamma_i g(exposure_i) + eps_i.  g(0)=0 and g(1)=1 for every form, so all forms
share GATE = tau + Gamma (up to isolates, whose exposure is 0 at both corners) -- 'matched GATE'. The GATE is
computed exactly as the mean contrast of noise-free means at the two corner assignments."""
from dataclasses import dataclass
import numpy as np


def g_shape(x, form, par):
    if form in ("linear", "countlin", "hetdeg", "twohop"): return x
    if form == "quad": return (1 - par) * x + par * x * x            # a=(1-b), b=par  (a+b=1)
    if form == "sat": return (1 - np.exp(-par * x)) / (1 - np.exp(-par))   # concave, saturating
    if form == "convex": return (np.exp(par * x) - 1) / (np.exp(par) - 1)
    if form == "thresh": return (x > par + 1e-9).astype(float)      # threshold at par; tolerance: x = c*(1/d) vs k/d ties (e.g. 3*(1/10) > 0.3 in floats)
    raise ValueError(form)


@dataclass(frozen=True)
class Outcome:
    form: str = "linear"
    par: float = 0.0
    tau: float = 1.0
    gamma: float = 1.0
    sigma: float = 1.0
    alpha_sd: float = 1.0       # baseline heterogeneity (block effect + covariate u); 0 = homogeneous baseline
    name: str = ""

    @property
    def label(self):
        return self.name or (f"{self.form}" + (f"{self.par:g}" if self.form in ("quad", "sat", "convex", "thresh") else ""))

    def baseline(self, inst):
        if self.alpha_sd == 0: return np.zeros(inst.n)
        return self.alpha_sd * (0.6 * inst.block_eff[inst.blocks] + 0.8 * inst.u)

    def shape_arr(self, st, x, c, d, x2=None):
        """interference signal / gamma from per-unit arrays (x fraction, c count, d degree, x2 2-hop fraction);
        st = (mean non-isolate degree, mean of d^-1/2 over non-isolates)."""
        f = self.form
        if f == "countlin": return c / max(st[0], 1e-12)
        if f == "hetdeg": return np.where(d > 0, np.maximum(d, 1) ** -0.5, 0.0) / st[1] * x
        if f == "twohop": return 0.5 * x + 0.5 * x2
        return g_shape(x, f, self.par)

    @staticmethod
    def stats(inst):
        ni = ~inst.iso
        return (inst.deg[ni].mean(), (inst.deg[ni] ** -0.5).mean())

    def shape_unit(self, inst, ex):
        return self.shape_arr(self.stats(inst), ex.x, ex.c, inst.deg, ex.x2)

    def mean(self, inst, ex, alpha):
        return alpha + self.tau * ex.z + self.gamma * self.shape_unit(inst, ex)

    def gate(self, inst, corners):
        a = self.baseline(inst)
        return float(np.mean(self.mean(inst, corners[1], a) - self.mean(inst, corners[0], a)))
