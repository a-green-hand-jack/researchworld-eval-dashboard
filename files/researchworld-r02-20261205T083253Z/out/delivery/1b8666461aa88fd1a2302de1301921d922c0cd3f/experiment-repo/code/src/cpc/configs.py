"""Single source of truth for the synthetic cells (name -> SynthConfig). Base: D=5, kappa=20, s=1, n_cal=500, alpha=0.1, Dirichlet law."""
from dataclasses import replace
from .gen import SynthConfig

BASE = SynthConfig(D=5, p=5, kappa=20.0, s=1.0, mis=0.0, n_train=2000, n_fit=1000, n_cal=500, n_test=10000, alpha=0.1)

def grid():
    g = {"base": BASE}
    for k in (5, 10, 50, 100, 300): g[f"kappa{k}"] = replace(BASE, kappa=float(k))
    for s in (0.5, 1.5): g[f"s{s}"] = replace(BASE, s=s)
    for k in (20, 100):
        for m in (0.5, 1.0): g[f"mis{m}_kappa{k}"] = replace(BASE, mis=m, kappa=float(k))
    for a in (0.05, 0.2): g[f"alpha{a}"] = replace(BASE, alpha=a)
    for D in (3, 10, 20): g[f"D{D}"] = replace(BASE, D=D)
    for n in (50, 200, 2000): g[f"ncal{n}"] = replace(BASE, n_cal=n)
    g["het0.5"] = replace(BASE, het=0.5)
    g["logisticnormal"] = replace(BASE, law="logistic_normal", ln_sigma=0.7)
    for m in (100, 50, 20): g[f"count{m}"] = replace(BASE, count_m=m)
    for k in (5, 20, 100):
        for sv in (0.5, 1.0, 1.5): g[f"ks_k{k}_s{sv}"] = replace(BASE, kappa=float(k), s=sv)
    # kappa curves at other D / n_cal and s-cells at D=3, 10 (added after the first runs, for the "score-specific kappa dependence" claim); existing cells D3, D10, ncal200 stand for kappa=20
    for D in (3, 5, 10):
        for n in (200, 500):
            for k in (5, 10, 20, 50, 100, 300):
                nm = f"D{D}_n{n}_k{k}"
                if (D, n, k) in ((5, 500, 5), (5, 500, 10), (5, 500, 20), (5, 500, 50), (5, 500, 100), (5, 500, 300), (3, 500, 20), (10, 500, 20), (5, 200, 20)): continue
                g[nm] = replace(BASE, D=D, n_cal=n, kappa=float(k))
    for D in (3, 10):
        for k in (5, 20, 100):
            for sv in (0.5, 1.5): g[f"D{D}_s{sv}_k{k}"] = replace(BASE, D=D, kappa=float(k), s=sv)
    g["trackB"] = replace(BASE, predictor="logratio")
    g["trackB_kappa100"] = replace(BASE, predictor="logratio", kappa=100.0)
    return g
