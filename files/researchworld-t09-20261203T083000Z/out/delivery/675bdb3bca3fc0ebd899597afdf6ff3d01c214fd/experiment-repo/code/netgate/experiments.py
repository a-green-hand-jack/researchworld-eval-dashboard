"""Definitions of experiments E1-E7 (E8 = analysis of E1/E3 columns). Seeds >= 1000 are the
confirmatory seeds; seeds < 1000 were used only while developing the code."""
import itertools

SEED0 = 1000
BASE = dict(b=1.0, gamma=1.0, delta=0.0, sigma=1.0, cov_sd=1.0, comm_sd=0.5, smooth_sd=0.0)
EST_MAIN = ["dm", "reg_frac", "reg_cnt", "reg_int", "reg_quad", "reg_cubic", "reg_2hop", "reg_cov",
            "reg_deg", "reg_sel", "refex", "oracle", "ridge", "ht1.0", "ht0.75"]
EST_SMALL = ["dm", "reg_frac", "reg_int", "reg_sel", "oracle", "ridge", "ht1.0"]
BERN = ("bern", 0.5)


def O(**kw):
    d = dict(BASE); d.update(kw); return d


def sc(outcome, design=BERN, est=EST_MAIN, **kw):
    return dict(outcome=outcome, design=design, est=est, **kw)


GRAPHS5 = [dict(kind="er"), dict(kind="ba"), dict(kind="ws", kw=dict(beta=0.1)),
           dict(kind="sbm", kw=dict(K=10, mix=0.1)), dict(kind="rgg")]


def tasks(graph_cfgs, seeds, scenarios, reps, n=2000, deg=10, extra_meta=None):
    out = []
    for gc in graph_cfgs:
        for s in seeds:
            g = dict(n=n, deg=deg, seed=s); g.update(gc)
            if "n" in gc: g["n"] = gc["n"]
            out.append(dict(graph=g, scenarios=scenarios, reps=reps, meta=extra_meta or {}))
    return out


def E1(reps=60, nseeds=5):
    shapes = ["frac", "cnt", "twohop", "pow2", "pow3", "sqrt", "sat", "thresh"]
    S = [sc(O(shape=s), cv=True, chin=True) for s in shapes]
    S.append(sc(O(shape="frac", delta=0.5), cv=True, chin=True))
    for s in ["frac", "sat"]:
        for gm in [0.0, 0.5, 2.0]:
            S.append(sc(O(shape=s, gamma=gm), cv=True, chin=True))
    for T in (2, 4):                      # Eckles et al. (2017)-style dynamic linear-in-means
        for gm in (0.5, 0.9):
            S.append(sc(O(shape="dyn", gamma=gm, T=T), cv=True, chin=True))
    return tasks(GRAPHS5, range(SEED0, SEED0 + nseeds), S, reps)


def E2(reps=100, nseeds=3):
    T = []
    for kind in ["er", "ba", "ws"]:
        for n in [500, 1000, 2000, 4000, 8000]:
            for d in [4, 8, 16, 32, 64]:
                gcs = [dict(kind=kind, n=n, deg=d, kw=dict(beta=0.1) if kind == "ws" else {})]
                S = [sc(O(shape="frac", cov_sd=0, comm_sd=0), est=["dm", "reg_frac", "oracle"], extra=dict(base="iid")),
                     sc(O(shape="frac", cov_sd=0, comm_sd=0, smooth_sd=1.0), est=["dm", "reg_frac", "oracle"], extra=dict(base="smooth"))]
                for gc in gcs:
                    for s in range(SEED0, SEED0 + nseeds):
                        g = dict(seed=s); g.update(gc)
                        T.append(dict(graph=g, scenarios=S, reps=reps, meta={}))
    return T


def E3(reps=40, nseeds=3):
    T = []
    est = ["dm", "reg_frac", "reg_quad", "reg_cubic", "reg_2hop", "reg_sel", "refex", "ridge", "gbm", "oracle"]
    shapes = [("pow", 1.0), ("pow", 1.5), ("pow", 2.0), ("pow", 3.0), ("pow", 4.0), ("sat", None), ("thresh", None), ("twohop", None)]
    def scen(sh):
        kw = dict(shape=sh[0]);
        if sh[1] is not None: kw["q"] = sh[1]
        return sc(O(**kw), est=est, cv=True, se=False)
    S = [scen(s) for s in shapes]
    # (a) bias vs n
    for kind in ["er", "sbm"]:
        for n in [500, 1000, 2000, 4000, 8000, 16000]:
            for s in range(SEED0, SEED0 + nseeds):
                g = dict(kind=kind, n=n, deg=10, seed=s)
                if kind == "sbm": g["kw"] = dict(K=max(5, n // 200), mix=0.1)
                T.append(dict(graph=g, scenarios=S, reps=reps, meta=dict(sweep="n")))
    # (b) bias vs degree at n=4000
    for kind in ["er", "sbm"]:
        for d in [4, 8, 16, 32, 64]:
            for s in range(SEED0, SEED0 + nseeds):
                g = dict(kind=kind, n=4000, deg=d, seed=s)
                if kind == "sbm": g["kw"] = dict(K=20, mix=0.1)
                T.append(dict(graph=g, scenarios=S, reps=reps, meta=dict(sweep="deg")))
    return T


def E4(reps=60, nseeds=5):
    T = []
    est = ["dm", "reg_frac", "reg_quad", "reg_sel", "refex", "ridge", "oracle", "ht1.0", "ht0.75"]
    outs = [O(shape="frac"), O(shape="sat"), O(shape="pow3"), O(shape="twohop")]
    designs = [("bern", 0.5), ("bern", 0.2), ("clus", 0.5, 0.5), ("clus", 0.5, 1.0), ("clus", 0.5, 2.0), ("clus", 0.5, 4.0), ("clus", 0.2, 1.0)]
    S = [sc(o, design=dsg, est=est, cv=False) for o in outs for dsg in designs]
    gs = [dict(kind="sbm", kw=dict(K=10, mix=m)) for m in (0.02, 0.1, 0.3)] + \
         [dict(kind="er"), dict(kind="ba"), dict(kind="ws", kw=dict(beta=0.1)), dict(kind="rgg")]
    return tasks(gs, range(SEED0, SEED0 + nseeds), S, reps)


def E5(reps=60, nseeds=5):
    est = ["dm", "reg_frac", "reg_cov", "reg_sel", "oracle", "ht1.0"]
    T = []
    # (a) community strength & small-world rewiring & degree heterogeneity are graph params; (b) baseline smoothness
    base_outs = [O(shape="frac"), O(shape="sat")]
    S = [sc(o, design=dsg, est=est) for o in base_outs for dsg in [("bern", 0.5), ("clus", 0.5, 1.0)]]
    gs = [dict(kind="sbm", kw=dict(K=10, mix=m)) for m in (0.02, 0.05, 0.1, 0.2, 0.5, 0.9)] + \
         [dict(kind="ws", kw=dict(beta=b)) for b in (0.0, 0.01, 0.1, 0.3, 1.0)] + \
         [dict(kind="ba", deg=d) for d in (4, 10, 20)]
    T += tasks(gs, range(SEED0, SEED0 + nseeds), S, reps, extra_meta=dict(part="graph"))
    # baseline smoothness / community baseline strength
    S2 = []
    for comm in (0.0, 0.5, 1.0, 2.0):
        for sm in (0.0, 1.0, 2.0):
            S2.append(sc(O(shape="frac", comm_sd=comm, smooth_sd=sm), design=("bern", 0.5), est=est,
                         extra=dict(comm=comm, smooth=sm)))
            S2.append(sc(O(shape="frac", comm_sd=comm, smooth_sd=sm), design=("clus", 0.5, 1.0), est=est,
                         extra=dict(comm=comm, smooth=sm)))
    T += tasks([dict(kind="sbm", kw=dict(K=10, mix=0.1)), dict(kind="er")], range(SEED0, SEED0 + nseeds), S2, reps,
               extra_meta=dict(part="baseline"))
    return T


def E6(reps=60, nseeds=5):
    est = ["dm", "reg_frac", "reg_int", "reg_sel", "ridge", "oracle"]
    S = []
    for shape in ["frac", "sat"]:
        for gm in (0.5, 1.0, 2.0):
            for ge in [None, (0.1, 0), (0.2, 0), (0.4, 0), (0.6, 0), (0, 0.1), (0, 0.25), (0, 0.5), (0.2, 0.2)]:
                S.append(sc(O(shape=shape, gamma=gm), est=est, graph_err=ge))
    return tasks([dict(kind="er"), dict(kind="sbm", kw=dict(K=10, mix=0.1)), dict(kind="ba")],
                 range(SEED0, SEED0 + nseeds), S, reps)


def E7(reps=100):
    est = EST_MAIN
    S = []
    for dsg in [BERN, ("clus", 0.5, 1.0)]:
        for sh, kw in [("frac", {}), ("sat", {}), ("pow3", {}), ("twohop", {}), ("frac", dict(delta=0.5)), ("frac", dict(gamma=0.0))]:
            S.append(sc(O(shape=sh, **kw), design=dsg, est=est, cv=True))
    T = []
    for kind in ["egofb", "stanford3"]:
        for part in range(5):   # 5 independent tasks (salt) so jobs run in parallel
            T.append(dict(graph=dict(kind=kind, seed=SEED0), scenarios=S, reps=reps // 5 if kind == "egofb" else reps // 5,
                          salt=part, meta={}))
    return T


def E9(reps=100, nseeds=3):
    """Diagnostic for the degree exponent of the SD in E2 (0.90 for ws beta=0.1 with a smooth baseline): same graph and
    outcome as E2 at fixed n=2000, degree 4..64, with the Watts-Strogatz rewiring beta in (0.1, 0.5, 1.0) and ER as the
    unclustered reference."""
    T = []
    S = [sc(O(shape="frac", cov_sd=0, comm_sd=0), est=["dm", "reg_frac", "oracle"], extra=dict(base="iid")),
         sc(O(shape="frac", cov_sd=0, comm_sd=0, smooth_sd=1.0), est=["dm", "reg_frac", "oracle"], extra=dict(base="smooth"))]
    gcs = [dict(kind="ws", kw=dict(beta=b)) for b in (0.1, 0.5, 1.0)] + [dict(kind="er")]
    for gc in gcs:
        for d in [4, 8, 16, 32, 64]:
            for sd in range(SEED0, SEED0 + nseeds):
                g = dict(n=2000, deg=d, seed=sd); g.update(gc)
                T.append(dict(graph=g, scenarios=S, reps=reps, meta={}))
    return T


EXPS = dict(E1=E1, E2=E2, E3=E3, E4=E4, E5=E5, E6=E6, E7=E7, E9=E9)
