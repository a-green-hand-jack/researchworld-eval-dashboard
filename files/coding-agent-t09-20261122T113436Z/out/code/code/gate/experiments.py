"""Experiment grid definitions. Each block returns a list of job dicts (one job = one world, all designs x dgps x R reps)."""
import itertools

# DGP list shared by all blocks: (form, r, rho)
FORMS5 = ["lin_frac", "lin_count", "concave", "threshold", "twohop"]
DGPS = [("lin_frac", 0.0, 0.0)] + [(f, r, 0.0) for f in FORMS5 for r in (0.5, 1.0, 2.0)] + [("equilib", 0.0, rho) for rho in (0.3, 0.6, 0.8)]
GBM_FORMS = ["lin_frac", "threshold"]   # gbm is run only for these forms at r=1 (cost)
REAL = dict(icc=0.3, het=0.3, adeg=0.3, sigma=1.0)       # "realistic" nuisance structure
CLEAN = dict(icc=0.0, het=0.0, adeg=0.0, sigma=1.0)      # iid baseline + noise only
B5 = dict(kind="bernoulli", p=0.5); C5 = dict(kind="cluster", p=0.5)


def job(name, graph, nuis, designs, R, seed, cost=1.0, gbm=True, dgps=None, **extra):
    spec = dict(graph=graph, seed=seed, **nuis, **extra)
    return dict(name=name, spec=spec, designs=designs, dgps=dgps or DGPS, R=R, gbm=GBM_FORMS if gbm else None, cost=cost)


def block(b, R=200):
    J = []
    if b == "real":      # E1: real graphs, realistic nuisance, designs incl. p ablation
        D = [B5, C5, dict(kind="bernoulli", p=0.25), dict(kind="bernoulli", p=0.1)]
        for gname, c in [("stanford", 4.0), ("egofb", 1.0)]:
            for s in range(3):
                J.append(job(f"real_{gname}_s{s}", dict(kind=gname), REAL, D, R, 100 + s, cost=c))
    if b == "scale":     # E2: scaling in n, sparse and dense, clean nuisance
        for deg in (20, 100):
            for n in (1000, 2000, 4000, 8000, 16000):
                for s in range(2):
                    J.append(job(f"scale_d{deg}_n{n}_s{s}", dict(kind="sbm", n=n, deg=deg, k=40, phi=0.8), CLEAN, [B5, C5], R, 200 + s, cost=n / 4000 * (1 if deg == 20 else 3), gbm=(n <= 4000)))
    if b == "degree":    # E3: degree sweep x community strength
        for deg in (5, 10, 20, 40, 80, 160):
            for phi in (0.5, 0.8, 0.95):
                for s in range(2):
                    J.append(job(f"degree_d{deg}_phi{phi}_s{s}", dict(kind="sbm", n=4000, deg=deg, k=40, phi=phi), CLEAN, [B5, C5], R, 300 + s, cost=1 + deg / 40))
    if b == "family":    # E4: graph families, realistic nuisance
        for kind, kw in [("er", {}), ("ba", {}), ("ws", dict(p=0.1)), ("sbm", dict(k=40, phi=0.8))]:
            for deg in (10, 40):
                for s in range(3):
                    J.append(job(f"family_{kind}_d{deg}_s{s}", dict(kind=kind, n=4000, deg=deg, **kw), REAL, [B5, C5], R, 400 + s, cost=1 + deg / 40))
    if b == "nuis":      # E5: noise / ICC / heterogeneity ablations (one at a time) on SBM n=4000 deg 20
        base = dict(CLEAN)
        for key, vals in [("sigma", (0.5, 2.0, 4.0)), ("icc", (0.3, 0.6, 0.9)), ("het", (0.4, 0.8)), ("adeg", (0.5, 1.0))]:
            for v in vals:
                nu = dict(base); nu[key] = v
                for s in range(2):
                    J.append(job(f"nuis_{key}{v}_s{s}", dict(kind="sbm", n=4000, deg=20, k=40, phi=0.8), nu, [B5, C5], R, 500 + s))
    if b == "edgeq":     # E6: observed graph differs from true interference graph
        for q in (0.1, 0.3, 0.5, 0.8):
            for gname, c in [("sbm", 1.0), ("egofb", 1.0)]:
                for s in range(2):
                    g = dict(kind="sbm", n=4000, deg=20, k=40, phi=0.8) if gname == "sbm" else dict(kind="egofb")
                    J.append(job(f"edgeq_{gname}_q{q}_s{s}", g, REAL, [B5, C5], R, 600 + s, cost=c, edge_q=q))
    if b == "cap":       # E7: cluster granularity (max cluster size as fraction of n) on real graphs, + SBM
        for gname, c in [("stanford", 3.0), ("egofb", 1.0), ("sbm", 1.0)]:
            for cap in (1 / 10, 1 / 160, 1 / 640):
                g = dict(kind="sbm", n=4000, deg=20, k=40, phi=0.8) if gname == "sbm" else dict(kind=gname)
                J.append(job(f"cap_{gname}_cap{round(1/cap)}", g, REAL, [C5], R, 700, cost=c, cluster_cap=cap, gbm=False))
    if b == "extra":     # E8: dose design, oracle-form regression, high-p designs (separate output directory)
        DOSE = dict(kind="dose", p=0.5, doses=[0.0, 0.25, 0.5, 0.75, 1.0])
        D = [B5, C5, DOSE]
        for name, g, nu, c in [("stanford", dict(kind="stanford"), REAL, 4.0), ("egofb", dict(kind="egofb"), REAL, 1.0),
                               ("sbm_d20", dict(kind="sbm", n=4000, deg=20, k=40, phi=0.8), CLEAN, 1.0),
                               ("sbm_d100", dict(kind="sbm", n=4000, deg=100, k=40, phi=0.8), CLEAN, 2.0)]:
            for s_ in range(2 if name.startswith("sbm") else 1):
                j = job(f"extra_{name}_s{s_}", g, nu, D, R, 800 + s_, cost=c)
                j["oracle"] = True
                J.append(j)
        for name, g in [("stanford", dict(kind="stanford")), ("egofb", dict(kind="egofb"))]:
            J.append(job(f"extra_phigh_{name}", g, REAL, [dict(kind="bernoulli", p=0.75), dict(kind="bernoulli", p=0.9)], R, 800, cost=3.0, gbm=False))
    if b == "align":     # E9: alignment of the baseline's community effect with the design clusters (separate output directory)
        for name, g, c in [("stanford", dict(kind="stanford"), 4.0), ("egofb", dict(kind="egofb"), 1.0)]:
            for part in ("coarse", "random"):
                for s_ in range(3):
                    J.append(job(f"align_{name}_{part}_s{s_}", g, REAL, [B5, C5], R, 100 + s_, cost=c, gbm=False, icc_partition=part))
    return J
