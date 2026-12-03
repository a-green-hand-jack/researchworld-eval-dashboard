"""H20 (Brief rev. 9, R11): the default D = E-rq tested on fresh synthetic cells (part A replication, part B stress) with the machinery of H19 (compconf/h19.py, run_core).
Parts: A = hadd3 / hln5 / hmix6 (3 covariates); B1 = hadd3 with n_diag = 300; B2 = hadd3d10 (d = 10, scale on x1, x2); B3 = hadd3h (scale on a hidden 4th covariate).
Estimators (predictor, sigma-hat-gb, E-rq quantile regression, GCC linear part) see the covariates of the part (B2: all ten; B3: x1..x3 only); selection coordinates
Z, the F_hold2 families and the F_sel families use x1..x3. Protocol: results/h20_protocol.md."""
import numpy as np
from . import gen, predictor, h19
from .runner import SIZES

PARTS = {
    "A": dict(seed0=200_000_000, dir0=205_000_000, sizes={}),
    "B1": dict(seed0=210_000_000, dir0=215_000_000, sizes=dict(ndiag=300)),
    "B2": dict(seed0=220_000_000, dir0=225_000_000, sizes={}),
    "B3": dict(seed0=230_000_000, dir0=235_000_000, sizes={}),
}
FAMILY = {"A": ("hadd3", "hln5", "hmix6"), "B1": ("hadd3",), "B2": ("hadd3d10",), "B3": ("hadd3h",)}
NV = 1000


def run_rep_h20(part, family, K, tv, seed, pop_seed=0, gcc_reps=True, nvol=12):
    sz = dict(SIZES); sz.update(PARTS[part]["sizes"])
    rng = np.random.default_rng(seed + 1)               # null medians, volume points, volume proposals
    rng_boot = np.random.default_rng(seed + 19)         # validation-item bootstrap of the rule
    rng_orc = np.random.default_rng(seed + 2)           # oracle-sigma Monte Carlo
    pop = gen.Population(K, pop_seed)
    par = gen.tune(family, K, tv, pop)
    ntot = sz["ntrain"] + sz["ndiag"] + sz["ncal"] + sz["m"] + NV
    x, p, y = gen.draw(pop, family, par, ntot, np.random.default_rng(seed))
    xv = x[:, :3].copy()                                # the covariates of the predictor and of the selection coordinates
    xe = x if family == "hadd3d10" else xv              # covariates of sigma-hat, E-rq and GCC
    i1 = sz["ntrain"]; i2 = i1 + sz["ndiag"]; i3 = i2 + sz["ncal"]; i4 = i3 + sz["m"]
    ltype = "clr" if family in gen.LOGISTIC_FAMILIES else "ce"
    pr = predictor.SoftmaxReg(3, ltype).fit(xv[:i1], y[:i1])
    ph = np.maximum(pr.predict(xv), 1e-12); ph /= ph.sum(1, keepdims=True)
    sl = dict(d=slice(i1, i2), c=slice(i2, i3), t=slice(i3, i4), v=slice(i4, ntot))
    d0 = PARTS[part]["dir0"]
    if family == "hadd3d10":
        ctx = dict(K=K, U=h19.cell_dirs(K, tv, 10, d0), U2=h19.cell_dirs(K, tv, 3, d0 + 7_000_000))
    else:
        ctx = dict(K=K, U=h19.cell_dirs(K, tv, 3, d0))
    for s, a in sl.items():
        ctx["y" + s] = y[a]; ctx["ph" + s] = ph[a]; ctx["X" + s] = xe[a]; ctx["Xg" + s] = xe[a]; ctx["Z" + s] = xv[a]; ctx["R" + s] = xe[a]
        if family == "hadd3d10":
            ctx["R2" + s[0]] = xv[a]
    from .h16 import oracle_rms
    ctx["oc"] = oracle_rms(family, par, x[sl["c"]], p[sl["c"]], ph[sl["c"]], rng_orc)
    ctx["ot"] = oracle_rms(family, par, x[sl["t"]], p[sl["t"]], ph[sl["t"]], rng_orc)
    ctx["ov"] = oracle_rms(family, par, x[sl["v"]][:NV], p[sl["v"]][:NV], ph[sl["v"]][:NV], rng_orc)
    meta = dict(part=part, family=family, K=K, tv=tv, seed=seed, n_cal=sz["ncal"], n_diag=sz["ndiag"], m=sz["m"])
    return h19.run_core(ctx, rng, rng_boot, (NV,), gcc_reps, nvol, meta, True, main_nv=NV)
