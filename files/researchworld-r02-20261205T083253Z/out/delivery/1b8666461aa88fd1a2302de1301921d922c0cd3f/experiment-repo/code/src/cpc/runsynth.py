"""One replicate of a synthetic cell: all methods on the same train/fit/cal/test draw; returns tidy rows."""
import numpy as np
from dataclasses import asdict
from .gen import Population, draw_replicate
from .methods import default_methods, SplitScore
from .evalm import slice_labels, slice_table

def run_replicate(cfg, rep, eps=1e-3, n_perm=100, with_control=True):
    pop = Population(cfg); d, f = draw_replicate(pop, rep)
    Xf, Yf, Yhf = d["fit"]; Xc, Yc, Yhc = d["cal"]; Xt, Yt, Yht = d["test"]
    rng = np.random.default_rng(np.random.SeedSequence([cfg.cell_seed, rep, 99]))
    lab = slice_labels(Yht)
    methods = default_methods(eps)
    if not with_control: methods = [m for m in methods if m.conformal]
    extra = SplitScore("L2", eps, name="split-L2+fit")           # control: calibrate on cal U fit
    methods.append(extra)
    cov_rows, slice_rows, gap_rows = [], [], []
    for m in methods:
        m.fit(Yhf, Yf)
        if m is extra: m.calibrate(np.r_[Yhc, Yhf], np.r_[Yc, Yf], cfg.alpha)
        else: m.calibrate(Yhc, Yc, cfg.alpha)
        c = (m.score(Yt, Yht) <= m.thr(Yht)).astype(float)
        cov_rows.append(dict(rep=rep, method=m.name, cov=c.mean(), conformal=m.conformal))
        st = slice_table(c, lab, Yht, rng, n_perm)
        for sch, t in st.items():
            gap_rows.append(dict(rep=rep, method=m.name, scheme=sch, G=t["G"], G_null_mean=t["G_null_mean"], G_null_q95=t["G_null_q95"]))
            for k in range(len(t["n_s"])):
                slice_rows.append(dict(rep=rep, method=m.name, scheme=sch, slice=k, n_s=int(t["n_s"][k]), cov_s=t["cov_s"][k],
                                       min_mean=t["min_mean"][k], ent_mean=t["ent_mean"][k]))
    return cov_rows, slice_rows, gap_rows
