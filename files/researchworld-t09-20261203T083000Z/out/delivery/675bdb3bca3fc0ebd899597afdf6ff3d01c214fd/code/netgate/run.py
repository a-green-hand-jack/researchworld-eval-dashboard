"""Experiment driver: one task = one graph instance x many scenarios x R replicates."""
from dataclasses import asdict
import numpy as np
import pandas as pd
from . import graphs, designs, outcomes, estimators as E


def extrapolation_distance(g, design, labels, M=200, seed=7):
    """Distance (in design-sd units of the neighbour fraction) from the experimental exposure distribution to the
    two counterfactual corners frac=0 and frac=1, averaged over units; also the median over units."""
    rng = np.random.default_rng(seed)
    F = np.empty((M, g.n))
    for m in range(M):
        F[m] = g.W @ designs.draw(design, g, rng, labels)
    mu, sd = F.mean(0), np.maximum(F.std(0), 1e-3)
    d = 0.5 * ((1 - mu) / sd + mu / sd)
    return float(d.mean()), float(np.median(d))


def run_task(task):
    """task: dict(graph=dict(kind,n,deg,seed,kw), scenarios=[dict(design, outcome, est, graph_err, tag...)], reps, est, ...)"""
    import os
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    gcfg = task["graph"]
    g = graphs.build(gcfg["kind"], gcfg.get("n", 2000), gcfg.get("deg", 10), gcfg["seed"], **gcfg.get("kw", {}))
    lab_cache = {}

    def labels(res):
        if res == "planted":
            return g.blocks
        if res not in lab_cache:
            lab_cache[res] = g.louvain if res == 1.0 else graphs.louvain_labels(g, res, gcfg["seed"])
        return lab_cache[res]

    rows = []
    R = task["reps"]
    for si, sc in enumerate(task["scenarios"]):
        o = outcomes.Outcome(**sc["outcome"])
        world = outcomes.World(g, o, seed=int(np.random.SeedSequence([gcfg["seed"], 99]).generate_state(1)[0]))
        tau = world.tau()
        gerr = sc.get("graph_err")
        gh = graphs.perturb(g, gerr[0], gerr[1], gcfg["seed"] + 17) if gerr else g
        design = tuple(sc["design"])
        ep = None
        names = sc["est"]
        ext = extrapolation_distance(g, design, labels)
        if any(nm.startswith("ht") for nm in names):
            ep = E.ExposureProb(gh, lambda rng: designs.draw(design, g, rng, labels), M=sc.get("ht_M", 1500))
        chin = E.chin_gamma(gh, lambda rng: designs.draw(design, g, rng, labels)) if sc.get("chin") else None
        cl = labels(1.0)  # analyst's clusters for cluster-robust SEs
        ss = np.random.SeedSequence([gcfg["seed"], si, task.get("salt", 0)])
        for r, child in enumerate(ss.spawn(R)):
            rng = np.random.default_rng(child)
            z = designs.draw(design, g, rng, labels)
            if z.sum() == 0 or z.sum() == g.n:
                continue
            eps = rng.standard_normal(g.n)
            y, _ = world.sample(z, eps)
            folds = rng.integers(0, 5, g.n)
            res = E.run_estimators(names, gh=gh, z=z, y=y, x=world.x, world=world, gtrue=g, cl=cl,
                                   folds=folds, ep=ep, seed=int(child.generate_state(1)[0] % 2 ** 31),
                                   want_se=sc.get("se", True), want_cv=sc.get("cv", False), chin=chin)
            row = dict(tau=tau, graph_seed=gcfg["seed"], rep=r, scen=si, ext_dist=ext[0], ext_dist_med=ext[1])
            row.update(res)
            rows.append(row)
    df = pd.DataFrame(rows)
    meta = dict(task.get("meta", {}))
    for si, sc in enumerate(task["scenarios"]):
        pass
    # attach scenario descriptors
    sdesc = []
    for si, sc in enumerate(task["scenarios"]):
        d = dict(scen=si)
        d.update({f"o_{k}": v for k, v in asdict(outcomes.Outcome(**sc["outcome"])).items()})
        d["design"] = "_".join(str(a) for a in sc["design"])
        d["graph_err"] = "none" if not sc.get("graph_err") else f"{sc['graph_err'][0]}/{sc['graph_err'][1]}"
        d.update({f"s_{k}": v for k, v in sc.get("extra", {}).items()})
        sdesc.append(d)
    df = df.merge(pd.DataFrame(sdesc), on="scen")
    df["graph"] = gcfg["kind"]
    df["n"] = g.n
    df["dmean"] = float(g.deg.mean())
    df["dharm"] = float(1.0 / np.mean(1.0 / g.deg))
    for k, v in {**gcfg.get("kw", {}), **meta}.items():
        df["g_" + k] = v
    df["g_deg_target"] = gcfg.get("deg")
    return df
