"""Suites of cells. A cell spec is a dict understood by run.run_graph_draw.  Cell ids are deterministic and descriptive."""
from __future__ import annotations
import itertools

# response families used throughout: name -> response kwargs (before noise)
RESP = {
    "lin":   dict(kind="exp", par=0.0),                 # secant-linear: REG-L correctly specified
    "conc":  dict(kind="pow", par=0.5),                 # concave (sqrt) response
    "conv":  dict(kind="exp", par=3.0),                 # convex (exponential, kappa = 3)
    "conv6": dict(kind="exp", par=6.0),
    "pow2":  dict(kind="pow", par=2.0),
}


def resp(name, sig, **kw):
    r = dict(RESP[name]); r.update(beta=1.0, gamma=1.0, sigma_a=sig, sigma_e=sig)
    r.update(kw)
    return r


def cell(suite, tag, graph, rname, sig, p=0.5, est=None, R=300, ngraphs=3, design=None, **extra):
    d = dict(suite=suite, cell=f"{suite}.{tag}", graph=graph, resp=resp(rname, sig, **extra.pop("resp_kw", {})),
             design=design or dict(type="bern", p=p), R=R, ngraphs=ngraphs,
             est=est or ["DM", "L", "Q", "G", "O", "HT0", "HJ0", "HT25", "HJ25"],
             theory=["exact:L", "exact:Q", "mc:L", "mc:Q"], theory_R=400)
    d.update(extra)
    d["rname"], d["sig"] = rname, sig
    return d


# ---------------------------------------------------------------- pilot: decide the story cheaply
def pilot():
    out = []
    for rname, d, sig in itertools.product(["lin", "conc", "conv"], [8, 32], [0.0, 1.0]):
        out.append(cell("pilot", f"er.n4000.d{d}.{rname}.s{sig}", f"er:n=4000,d={d}", rname, sig, ngraphs=2, R=200,
                        est=["DM", "L", "Q", "O", "HJ25"]))
    return out


SUITES = {"pilot": pilot}


# ---------------------------------------------------------------- spine suites (Brief H1-H3, Outline C1-C4)
SPINE_EST = ["DM", "L", "Q", "G", "O", "HT0", "HJ0", "HT10", "HJ10", "HT25", "HJ25"]


def spineN():
    """C1/C2: scaling with n. ER, p=.5, d in {8,32}."""
    out = []
    for n, d, r, s in itertools.product([500, 1000, 2000, 4000, 8000, 16000], [8, 32], ["lin", "conc", "conv"], [0.0, 1.0]):
        out.append(cell("spineN", f"n{n}.d{d}.{r}.s{s}", f"er:n={n},d={d}", r, s, est=["DM", "L", "Q", "G", "O", "HJ25"]))
    return out


def spineD():
    """C1/C2/C4: scaling with degree d (ER, n=4000, p=.5), several noise levels, incl. HT/Hajek baselines."""
    out = []
    for d, r, s in itertools.product([4, 6, 8, 12, 16, 24, 32, 48, 64, 96], ["lin", "conc", "conv"], [0.0, 0.5, 1.0, 2.0]):
        out.append(cell("spineD", f"d{d}.{r}.s{s}", f"er:n=4000,d={d}", r, s, est=SPINE_EST))
    return out


def spineP():
    """C2/C5: treatment probability p (ER, n=4000)."""
    out = []
    for p, d, r in itertools.product([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9], [8, 32], ["lin", "conc", "conv"]):
        out.append(cell("spineP", f"p{p}.d{d}.{r}", f"er:n=4000,d={d}", r, 1.0, p=p, est=SPINE_EST))
    return out


def spineK():
    """C2: curvature sweep for both families (exp kappa, pow q)."""
    out = []
    shapes = [("exp", k) for k in [-6, -4, -2, -1, 0, 1, 2, 4, 6]] + [("pow", q) for q in [0.25, 0.5, 0.75, 1.5, 2.0, 3.0]]
    for (kind, par), d, s in itertools.product(shapes, [8, 32], [0.0, 1.0]):
        c = cell("spineK", f"{kind}{par}.d{d}.s{s}", f"er:n=4000,d={d}", "lin", s, est=["DM", "L", "Q", "O"])
        c["resp"].update(kind=kind, par=float(par))
        c["rname"] = f"{kind}{par}"
        out.append(c)
    return out


def collapse():
    """C3: graph families x degree x p; real graphs as held-out."""
    out = []
    fams = []
    for d in [6, 12, 24, 48]:
        fams += [(f"er{d}", f"er:n=4000,d={d}", 3), (f"sbm{d}", f"sbm:n=4000,k=40,d={d},r=10", 3),
                 (f"rgg{d}", f"rgg:n=4000,d={d}", 3), (f"ws{d}", f"ws:n=4000,k={d},b=0.1", 3)]
    for m in [3, 6, 12, 24]:
        fams.append((f"ba{m}", f"ba:n=4000,m={m}", 3))
    for nm, spec, ng in fams:
        for p, r, s in itertools.product([0.3, 0.5, 0.7], ["conc", "conv"], [0.0, 1.0]):
            out.append(cell("collapse", f"{nm}.p{p}.{r}.s{s}", spec, r, s, p=p, ngraphs=ng, est=["DM", "L", "Q", "O", "HJ25"]))
    real = [("stan-full", "stanford3", 1), ("stan8000", "stanford3:n=8000", 3), ("stan4000", "stanford3:n=4000", 3),
            ("stan2000", "stanford3:n=2000", 3), ("ego-full", "ego", 1), ("ego2000", "ego:n=2000", 3)]
    for nm, spec, ng in real:
        for p, r, s in itertools.product([0.3, 0.5, 0.7], ["conc", "conv"], [0.0, 1.0]):
            out.append(cell("collapse", f"{nm}.p{p}.{r}.s{s}", spec, r, s, p=p, ngraphs=ng, est=["DM", "L", "Q", "O", "HJ25"]))
    return out


def gcr():
    """C5: graph cluster randomisation, resolution sweep, community strength sweep."""
    out = []
    ests = ["DM", "L", "Q", "O", "HT0", "HJ0", "HJ25"]
    for r_io in [1, 3, 10, 30]:
        for res, r, s in itertools.product([None, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0], ["lin", "conc", "conv"], [1.0]):
            des = dict(type="bern", p=0.5) if res is None else dict(type="gcr", p=0.5, res=res)
            tag = f"sbm.r{r_io}.{'bern' if res is None else 'res' + str(res)}.{r}"
            out.append(cell("gcr", tag, f"sbm:n=4000,k=40,d=16,r={r_io}", r, s, design=des, est=ests))
    for gname, spec, ng in [("stan4000", "stanford3:n=4000", 3), ("stan-full", "stanford3", 1), ("rgg16", "rgg:n=4000,d=16", 3),
                            ("ws16", "ws:n=4000,k=16,b=0.1", 3), ("er16", "er:n=4000,d=16", 3), ("ego-full", "ego", 1)]:
        for res, r in itertools.product([None, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0], ["lin", "conc", "conv"]):
            des = dict(type="bern", p=0.5) if res is None else dict(type="gcr", p=0.5, res=res)
            out.append(cell("gcr", f"{gname}.{'bern' if res is None else 'res' + str(res)}.{r}", spec, r, 1.0, design=des,
                            ngraphs=ng, est=ests))
    return out


def gcr2():
    """C5 extension (post hoc, deviation 11): the planted SBM of `gcr` is only weakly clusterable (in-share of edges 2.5%..43% for
    p_in/p_out = 1..30 with k=40, n=4000, d=16); stronger communities (in-share 71%, 88%, 96%) so that H5 is tested where it should bite."""
    out = []
    ests = ["DM", "L", "Q", "O", "HT0", "HJ0", "HJ25"]
    for r_io in [100, 300, 1000]:
        for res, r in itertools.product([None, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0], ["lin", "conc", "conv"]):
            des = dict(type="bern", p=0.5) if res is None else dict(type="gcr", p=0.5, res=res)
            tag = f"sbm.r{r_io}.{'bern' if res is None else 'res' + str(res)}.{r}"
            out.append(cell("gcr2", tag, f"sbm:n=4000,k=40,d=16,r={r_io}", r, 1.0, design=des, est=ests))
    return out


SUITES.update(spineN=spineN, spineD=spineD, spineP=spineP, spineK=spineK, collapse=collapse, gcr=gcr, gcr2=gcr2)


# ---------------------------------------------------------------- H3: where design-based estimators win
def cross():
    """C4: crossover map vs the design-based baselines.  (a) low degree, small heterogeneity: Hajek/HT (full or partial exposure)
    vs REG-L as the noise level sigma (baseline heterogeneity and idiosyncratic noise) shrinks; (b) dense graphs, small n: DM vs
    REG-L as the leverage (1+d)/n grows."""
    out = []
    for d, r, s in itertools.product([4, 6, 8, 12], ["conc", "conv"], [0.05, 0.1, 0.2, 0.3, 0.5]):
        out.append(cell("cross", f"lo.d{d}.{r}.s{s}", f"er:n=4000,d={d}", r, s, est=SPINE_EST))
    for n, d, r, s in itertools.product([500, 1000, 2000], [64, 96, 128], ["conc", "conv"], [1.0, 2.0]):
        out.append(cell("cross", f"hi.n{n}.d{d}.{r}.s{s}", f"er:n={n},d={d}", r, s, est=["DM", "L", "Q", "O"]))
    return out


SUITES.update(cross=cross)


# ---------------------------------------------------------------- H9: tangent averaging / staggered rollout
def tangent():
    out = []
    for d, r, s, kind, T in itertools.product([8, 32], ["conc", "conv"], [0.5, 1.0],
                                              ["bern_one", "bern_rep", "bern_pvar", "stag", "bern_het"], [6, 11]):
        if kind in ("bern_one", "bern_het") and T == 11:
            continue
        c = cell("tangent", f"d{d}.{r}.s{s}.{kind}.T{T}", f"er:n=4000,d={d}", r, s, est=["L", "Q", "O"])
        c["panel"] = dict(kind=kind, T=T, p=0.5, lo=0.05, hi=0.95)
        c["theory"] = []
        out.append(c)
    return out


SUITES["tangent"] = tangent


def tangent2():
    """Post hoc (deviation 10): the per-period tangent-average estimators on the same grid. Cell ids keep the `tangent.` prefix, so the
    assignment draws (seeded by cell id and graph draw) are those of suite `tangent` and the pooled REG-L column reproduces it."""
    out = []
    for c in tangent():
        c = dict(c, suite="tangent2", est=["L", "TAN", "TANs"])
        out.append(c)
    return out


SUITES["tangent2"] = tangent2


# ---------------------------------------------------------------- C6 / H4: stress tests
STRESS_G = [("er16", "er:n=4000,d=16"), ("sbm16", "sbm:n=4000,k=40,d=16,r=10"), ("ba8", "ba:n=4000,m=8"),
            ("stan4000", "stanford3:n=4000")]
STRESS_EST = ["DM", "L", "Q", "G", "O", "HJ25"]


def stress():
    out = []
    mech = [("thresh", dict(kind="thresh", par=0.0)), ("cnt", dict(kind="cnt", par=0.0)), ("cntsat", dict(kind="cntsat", par=0.0)),
            ("inter", dict(kind="inter", par=0.0)), ("peer", dict(kind="peer", par=0.0, rho=0.5)),
            ("peer8", dict(kind="peer", par=0.0, rho=0.8)),
            ("hdir_conc", dict(kind="pow", par=0.5, hdir=True)), ("hdir_conv", dict(kind="exp", par=3.0, hdir=True)),
            ("hdeg_conc", dict(kind="pow", par=0.5, hdeg=True)), ("hdeg_conv", dict(kind="exp", par=3.0, hdeg=True)),
            ("tau0_lin", dict(kind="exp", par=0.0, beta=-1.0)), ("tau0_conc", dict(kind="pow", par=0.5, beta=-1.0)),
            ("tau0_conv", dict(kind="exp", par=3.0, beta=-1.0)),
            ("compete_conc", dict(kind="pow", par=0.5, gamma=-1.0)), ("compete_conv", dict(kind="exp", par=3.0, gamma=-1.0))]
    for (gn, gs), (mn, kw), s in itertools.product(STRESS_G, mech, [0.5, 1.0]):
        out.append(cell("stress", f"mech.{gn}.{mn}.s{s}", gs, "lin", s, est=STRESS_EST, resp_kw=kw))
    # 2-D map: omitted interference range (w2) x graph misobservation (rewired fraction)
    for (gn, gs), r, w2, q in itertools.product(STRESS_G, ["conc", "conv"], [0.0, 0.25, 0.5, 1.0], [0.0, 0.05, 0.1, 0.2, 0.4]):
        c = cell("stress", f"map.{gn}.{r}.w{w2}.q{q}", gs, r, 1.0, est=STRESS_EST, resp_kw=dict(w2=w2))
        c["obs_rewire"] = q
        out.append(c)
    return out


# ---------------------------------------------------------------- C7a / H6: diagnostic evaluation
DIAG_G = [("er8", "er:n=4000,d=8"), ("er32", "er:n=4000,d=32"), ("er16n1500", "er:n=1500,d=16"), ("sbm16", "sbm:n=4000,k=40,d=16,r=10"),
          ("ba8", "ba:n=4000,m=8"), ("stan4000", "stanford3:n=4000")]
DIAG_RESP = [("lin", dict()), ("conc", dict()), ("conv", dict()), ("conv6", dict()), ("pow2", dict()),
             ("thresh", dict(kind="thresh", par=0.0)), ("conc_w2", dict(w2=0.5)), ("cnt", dict(kind="cnt", par=0.0))]


def diag():
    out = []
    for (gn, gs), (rn, kw), p, s in itertools.product(DIAG_G, DIAG_RESP, [0.3, 0.5, 0.7], [0.5, 1.0]):
        base = rn if rn in RESP else ("conc" if rn == "conc_w2" else "lin")
        out.append(cell("diag", f"{gn}.{rn}.p{p}.s{s}", gs, base, s, p=p, R=100, ngraphs=2, est=["L", "Q", "O", "DIAG"], resp_kw=kw))
    return out


# ---------------------------------------------------------------- C7b / H7: intervals
def cover():
    out = []
    ci = ["L", "boot_L"]
    for (gn, gf), d, n, r, s in itertools.product([("er", "er:n={n},d={d}"), ("sbm", "sbm:n={n},k={k},d={d},r=10")], [8, 32],
                                                 [1000, 4000, 16000], ["lin", "conc", "conv"], [0.5, 1.0, 2.0]):
        spec = gf.format(n=n, d=d, k=max(10, n // 100))
        c = cell("cover", f"{gn}.n{n}.d{d}.{r}.s{s}", spec, r, s, ngraphs=2, R=300, est=["L", "O", "DIAG"], ci=ci, boot=True)
        c["ci"] = ["L", "boot_L", "O"]
        c["theory"] = ["exact:L", "mc:L"] if gn == "er" else ["mc:L"]
        out.append(c)
    for (gn, gs), r, s in itertools.product([("stan4000", "stanford3:n=4000"), ("stan-full", "stanford3"), ("ego-full", "ego")],
                                            ["lin", "conc", "conv"], [0.5, 1.0, 2.0]):
        c = cell("cover", f"{gn}.{r}.s{s}", gs, r, s, ngraphs=1 if "full" in gn else 2, R=300, est=["L", "O", "DIAG"], boot=True)
        c["ci"] = ["L", "boot_L", "O"]
        c["theory"] = ["mc:L"]
        out.append(c)
    return out


SUITES.update(stress=stress, diag=diag, cover=cover)


# ---------------------------------------------------------------- H10: learners and selection
def learners():
    out = []
    est = ["DM", "L", "Q", "O", "GBM", "RF", "GCN1", "GCN2", "SEL_aic", "SEL_bic", "SEL_lasso", "SEL_bic_split", "SEL_lasso_split"]
    for (gn, gs), (rn, kw), s in itertools.product([("er16", "er:n=2000,d=16"), ("sbm16", "sbm:n=2000,k=20,d=16,r=10"),
                                                    ("ba8", "ba:n=2000,m=8")],
                                                   [("lin", {}), ("conc", {}), ("conv", {}), ("thresh", dict(kind="thresh", par=0.0)),
                                                    ("conc_w2", dict(w2=0.5))], [0.5, 1.0]):
        base = "conc" if rn == "conc_w2" else (rn if rn in RESP else "lin")
        c = cell("learners", f"{gn}.{rn}.s{s}", gs, base, s, R=50, ngraphs=2, est=est, resp_kw=kw)
        c["theory"] = ["mc:L"]
        out.append(c)
    return out


SUITES["learners"] = learners


def learners2():
    """Top-up of `learners` (deviation 12): the same 30 cells with two fresh graph draws (seed = 1), so that the pooled cell has 4 graph
    draws x 50 = 200 assignment replicates, as the plan requires. Tables pool the two suites (`analysis.load("learners+learners2")`)."""
    out = []
    for c in learners():
        c = dict(c, suite="learners2", cell=c["cell"].replace("learners.", "learners2.", 1), seed=1)
        out.append(c)
    return out


SUITES["learners2"] = learners2


# ================================================================ Brief rev. 5: H3' held-out test and H9' cluster-level p design
# Protocols declared (docs/analysis_plan.md, section "Brief rev. 5 protocols") before any of these suites was run.
H3_EST = ["DM", "L", "Q", "O", "HT0", "HJ0", "HJx10", "HJx25", "HJx40"]
H3_KAPPAS = [0.0, 0.10, 0.25, 0.40]


def _h3(tag, graph, rname, sig, p, ng=3, R=300, **kw):
    c = cell("h3ho", tag, graph, rname, sig, p=p, est=H3_EST, ngraphs=ng, R=R, resp_kw=kw)
    c["theory"] = ["exact:L", "mc:L"]
    c["theory_R"] = 600
    c["ht_pred"] = H3_KAPPAS
    c["seed"] = 2                 # graph and response draws are new (the earlier suites used seed 0)
    c["tier"] = "heldout"
    return c


def h3ho():
    """H3' held-out grid: Bernoulli(p) at p in {.35, .65} (earlier suites: .1-.9 in steps of .1 at n = 4000 and p = .5); noise in {.15, .5, 1.5}
    (earlier: 0, .05-.5 and 1, 2); n in {1500, 6000}; degree / m / k not on the earlier grids; families ER, BA, RGG, WS, SBM, Stanford3."""
    out = []
    resp = ["lin", "conc", "conv"]
    sig = [0.15, 0.5, 1.5]
    for n, d, p, r, s in itertools.product([1500, 6000], [3, 5, 8, 12, 18], [0.35, 0.65], resp, sig):
        out.append(_h3(f"er.n{n}.d{d}.p{p}.{r}.s{s}", f"er:n={n},d={d}", r, s, p))
    for (fam, spec), p, r, s in itertools.product(
            [("ba2", "ba:n=3000,m=2"), ("ba3", "ba:n=3000,m=3"), ("ba5", "ba:n=3000,m=5"),
             ("rgg5", "rgg:n=3000,d=5"), ("rgg9", "rgg:n=3000,d=9"), ("rgg14", "rgg:n=3000,d=14"),
             ("sbm5", "sbm:n=3000,k=30,d=5,r=10"), ("sbm9", "sbm:n=3000,k=30,d=9,r=10"), ("sbm14", "sbm:n=3000,k=30,d=14,r=10"),
             ("ws4", "ws:n=3000,k=4,b=0.1"), ("ws8", "ws:n=3000,k=8,b=0.1"), ("ws12", "ws:n=3000,k=12,b=0.1")],
            [0.35, 0.65], ["conc", "conv"], sig):
        out.append(_h3(f"{fam}.p{p}.{r}.s{s}", spec, r, s, p))
    for p, r, s in itertools.product([0.35, 0.65], ["conc", "conv"], [0.5, 1.5]):
        out.append(_h3(f"stan2000.p{p}.{r}.s{s}", "stanford3:n=2000", r, s, p))
    return out


SUITES["h3ho"] = h3ho


# ---------------------------------------------------------------- H9': cluster-level treatment probabilities
H9_SBM = "sbm:n=4000,k=40,d=16,r=300"          # strong communities: 88% of the edges inside the planted blocks (deviation 11)
H9_G = [("sbm", H9_SBM, 3), ("rgg", "rgg:n=4000,d=16", 3), ("stan4000", "stanford3:n=4000", 3)]
H9_DES = {"bern": dict(type="bern", p=0.5), "narrow": dict(type="cbern", a=0.2, b=0.8), "wide": dict(type="cbern", a=0.05, b=0.95)}
H9_RESP = ["lin", "conc", "conv", "thresh"]


def _resp_kw(rname):
    return dict(kind="thresh", par=0.0) if rname == "thresh" else {}


def _h9(tier, tag, gspec, rname, sig, des, ng=3, R=300, est=("L", "Q"), ci=None, theory=("mc:L", "mcb:L", "mc:Q"), **extra):
    base = "lin" if rname == "thresh" else rname
    c = cell("h9", tag, gspec, base, sig, est=list(est), ngraphs=ng, R=R, design=des, resp_kw=_resp_kw(rname))
    c["rname"] = rname
    c["theory"] = list(theory)
    c["theory_R"] = 2000
    c["tier"] = tier
    c["seed"] = 3
    if ci:
        c["ci"] = ci
        c["boot"] = True
    c.update(extra)
    return c


def _desname(dn, res=1.0):
    return dn if dn == "bern" else f"{dn}.res{res}"


def h9():
    """H9' declared grids A-C (tier 'declared'); suite h9x holds the comparators and the coverage grid D.  Cell ids:
    h9.<grid>.<graph>.<design>.<response>.s<sigma>."""
    out, seen = [], set()

    def add(c):
        key = (c["graph"], repr(c["design"]), c["rname"], c["sig"], tuple(c["est"]))
        if c["cell"] not in seen and key not in seen:
            seen.add(c["cell"]); seen.add(key); out.append(c)

    # A: main grid. graphs x responses x {Bernoulli(.5), narrow, wide} x Louvain resolution 1, sigma = 1; REG-O as the reference
    for (gn, gs, ng), r, dn in itertools.product(H9_G, H9_RESP, H9_DES):
        add(_h9("declared", f"{gn}.{_desname(dn)}.{r}.s1.0", gs, r, 1.0, H9_DES[dn], ng, est=("L", "Q", "O", "CURV")))
    for (gn, gs, ng), r in itertools.product(H9_G, H9_RESP):
        add(_h9("declared", f"{gn}.gcr.res1.0.{r}.s1.0", gs, r, 1.0, dict(type="gcr", p=0.5, res=1.0), ng, est=("L", "Q", "CURV"),
                theory=("mc:L", "mc:Q")))
    for r, dn in itertools.product(H9_RESP, list(H9_DES) + ["gcr"]):      # the whole Stanford3 graph (one graph, assignment-only replicates)
        des = dict(type="gcr", p=0.5, res=1.0) if dn == "gcr" else H9_DES[dn]
        add(_h9("declared", f"stanfull.{_desname(dn)}.{r}.s1.0", "stanford3", r, 1.0, des, 1, R=900, est=("L", "Q", "O", "CURV") if dn != "gcr" else ("L", "Q", "CURV"),
                theory=("mc:L", "mc:Q") if dn == "gcr" else ("mc:L", "mcb:L", "mc:Q")))
    # B: number of clusters K. SBM: planted blocks k in {10,20,40,80,160}; RGG and Stanford3: Louvain resolution in {.25,.5,1,2,4,8}
    for k, r, dn in itertools.product([10, 20, 40, 80, 160], ["conc", "thresh"], H9_DES):
        gs = f"sbm:n=4000,k={k},d=16,r=300"
        add(_h9("declared", f"sbmk{k}.{_desname(dn)}.{r}.s1.0", gs, r, 1.0, H9_DES[dn], 3, est=("L", "Q", "CURV")))
        if dn == "bern":
            add(_h9("declared", f"sbmk{k}.gcr.res1.0.{r}.s1.0", gs, r, 1.0, dict(type="gcr", p=0.5, res=1.0), 3, est=("L", "Q", "CURV"),
                    theory=("mc:L", "mc:Q")))
    for (gn, gs, ng), res, r, dn in itertools.product(H9_G[1:], [0.25, 0.5, 1.0, 2.0, 4.0, 8.0], ["conc", "thresh"], ["narrow", "wide", "gcr"]):
        des = dict(type="gcr", p=0.5, res=res) if dn == "gcr" else dict(H9_DES[dn], res=res)
        add(_h9("declared", f"{gn}.{_desname(dn, res)}.{r}.s1.0", gs, r, 1.0, des, ng, est=("L", "Q", "CURV"),
                theory=("mc:L", "mc:Q") if dn == "gcr" else ("mc:L", "mcb:L", "mc:Q")))
    # C: regime map. SBM with blocks of 100 units (k = n/100), n in {2000, 4000, 16000}, sigma in {.25, .5, 1, 2}
    for n, s, r, dn in itertools.product([2000, 4000, 16000], [0.25, 0.5, 1.0, 2.0], ["conc", "thresh"], H9_DES):
        gs = f"sbm:n={n},k={n // 100},d=16,r=300"
        add(_h9("declared", f"sbmn{n}.{_desname(dn)}.{r}.s{s}", gs, r, s, H9_DES[dn], 3, est=("L", "Q", "CURV"), theory=("mc:L", "mc:Q")))
    return out


SUITES["h9"] = h9


def h9x():
    """H9' comparators and interval coverage.  (a) pooled two-period Bernoulli(p1), Bernoulli(p2) with matched supports (.2, .8) and (.05, .95):
    two measurements per unit, labelled as extra measurement cost; (b) grid D: coverage of the H7 intervals (iid, HC0, block bootstrap, bias-aware with
    the data-only curvature rule of H7, unchanged) under Bernoulli(.5), narrow and wide cluster-level p, sigma in {.3, 1}."""
    out = []
    for (gn, gs, ng), r, ps in itertools.product(H9_G, H9_RESP, [(0.2, 0.8), (0.05, 0.95)]):
        base = "lin" if r == "thresh" else r
        c = cell("h9x", f"{gn}.two{ps[0]}-{ps[1]}.{r}.s1.0", gs, base, 1.0, est=["L", "Q", "O"], ngraphs=ng, resp_kw=_resp_kw(r))
        c["rname"] = r
        c["panel"] = dict(kind="bern_two", T=2, ps=list(ps))
        c["theory"] = []
        c["tier"] = "declared"
        c["seed"] = 3
        out.append(c)
    for (gn, gs, ng), r, dn, s in itertools.product(H9_G, ["conc", "conv", "thresh"], H9_DES, [0.3, 1.0]):
        out.append(_h9("declared", f"cov.{gn}.{_desname(dn)}.{r}.s{s}", gs, r, s, H9_DES[dn], 3, est=("L", "O", "CURV"), ci=["L", "boot_L", "O"],
                       theory=("mc:L",)))
        out[-1]["cell"] = out[-1]["cell"].replace("h9.", "h9x.", 1)
        out[-1]["suite"] = "h9x"
    return out


SUITES["h9x"] = h9x


# ---------------------------------------------------------------- H9' follow-up added after the declaration (Brief rev. 6 items 1a-c)
def h9y():
    """Added after the declaration of H9' (requested in Brief rev. 6): (a) conditioning of (z, g) and the direct / spillover coefficients, (b) two-point
    law p_c in {a, b} next to U[a, b], (c) cluster-robust and block-bootstrap s.e. against the MC sd over the design.  Strong-community SBM and RGG,
    Bernoulli(.5), narrow and wide, U and two-point, sigma = 1.  Cell ids h9y.<graph>.<design>.<response>.s<sigma>; all `exploratory`."""
    out = []
    des = {"bern": H9_DES["bern"], "narrow": H9_DES["narrow"], "wide": H9_DES["wide"],
           "narrow2": dict(type="ctwo", a=0.2, b=0.8), "wide2": dict(type="ctwo", a=0.05, b=0.95)}
    for (gn, gs, ng), r, dn in itertools.product(H9_G[:2], ["lin", "conc", "conv", "thresh"], des):
        c = _h9("added", f"{gn}.{_desname(dn)}.{r}.s1.0", gs, r, 1.0, des[dn], ng, est=("L", "Q", "CLR"), ci=["L", "boot_L"], theory=("mc:L", "mc:Q"))
        c["theory_R"] = 1000
        c["cell"] = c["cell"].replace("h9.", "h9y.", 1); c["suite"] = "h9y"
        out.append(c)
    for k, r, dn in itertools.product([10, 20, 80, 160], ["conc", "thresh"], ["bern", "wide", "wide2"]):
        c = _h9("added", f"sbmk{k}.{_desname(dn)}.{r}.s1.0", f"sbm:n=4000,k={k},d=16,r=300", r, 1.0, des[dn], 3, est=("L", "Q", "CLR"), ci=["L", "boot_L"],
                theory=("mc:L", "mc:Q"))
        c["theory_R"] = 1000
        c["cell"] = c["cell"].replace("h9.", "h9y.", 1); c["suite"] = "h9y"
        out.append(c)
    return out


SUITES["h9y"] = h9y


# ---------------------------------------------------------------- p* (Brief rev. 6 item 4, optional): sign change of the bias in p
PSTAR_RESP = [("pow", 0.5), ("pow", 3.0), ("exp", -3.0), ("thresh", 0.0)]
PSTAR_P = [round(0.1 + 0.05 * k, 2) for k in range(17)]


def pstar():
    """Optional item (Brief rev. 6): REG-L bias against the treatment probability p on responses that are not the spine's concave/convex pair
    (sqrt, cubic, exponential kappa = -3, logistic threshold with two sign changes), ER n = 4000, d = 16, sigma = 1.  The predicted p* (zero of the
    exact projection bias in p, no fitting) is written by tables.pstar_pred before these cells are run."""
    out = []
    for (kind, par), p in itertools.product(PSTAR_RESP, PSTAR_P):
        c = cell("pstar", f"{kind}{par}.p{p}", "er:n=4000,d=16", "lin", 1.0, p=p, est=["L"], theory=["exact:L"], R=300, ngraphs=3)
        c["resp"].update(kind=kind, par=float(par))
        c["rname"] = f"{kind}{par}"
        c["tier"] = "added"
        out.append(c)
    return out


SUITES["pstar"] = pstar


# ---------------------------------------------------------------- H9'' (Brief rev. 8): corner mass, held-out cells
H9Z_G = [("ego", "ego", 3), ("er10", "er:n=4000,d=10", 3),
         ("sbmr20", "sbm:n=4000,k=50,d=16,r=20", 3), ("sbmr60", "sbm:n=4000,k=50,d=16,r=60", 3), ("sbmr150", "sbm:n=4000,k=50,d=16,r=150", 3),
         ("sbmk80r60", "sbm:n=4000,k=80,d=16,r=60", 3)]
H9Z_DES = {"bern": H9_DES["bern"], "wide": H9_DES["wide"], "wide2": dict(type="ctwo", a=0.05, b=0.95), "gcr": dict(type="gcr", p=0.5, res=1.0)}


def h9z():
    """H9'' held-out cells (requested in Brief rev. 8; declared in docs/analysis_plan.md before the runs).  Graphs not used in h9 / h9y / gcr: ego-Facebook,
    ER (n = 4000, d = 10), an SBM mixing grid (n = 4000, planted blocks k = 50 with p_in/p_out in {20, 60, 150}, and k = 80 at 60), responses conc, conv, thresh,
    sigma in {.25, 1}, designs Bernoulli(.5), U[.05, .95] cluster-level p, two-point {.05, .95}, GCR; REG-L, REG-Q, cluster-robust (CR1) and block-bootstrap s.e.
    Cell ids h9z.<graph>.<design>.<response>.s<sigma>."""
    out = []
    for (gn, gs, ng), r, s, dn in itertools.product(H9Z_G, ["conc", "conv", "thresh"], [0.25, 1.0], H9Z_DES):
        c = _h9("heldout", f"{gn}.{_desname(dn)}.{r}.s{s}", gs, r, s, H9Z_DES[dn], ng, est=("L", "Q", "CLR"), ci=["L", "boot_L"], theory=("mc:L", "mc:Q"),
                seed=5)
        c["theory_R"] = 1000
        c["cell"] = c["cell"].replace("h9.", "h9z.", 1); c["suite"] = "h9z"
        out.append(c)
    return out


SUITES["h9z"] = h9z
