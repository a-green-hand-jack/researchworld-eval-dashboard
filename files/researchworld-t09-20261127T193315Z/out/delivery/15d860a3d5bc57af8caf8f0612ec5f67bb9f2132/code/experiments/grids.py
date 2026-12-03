"""Experiment grids (cells).  Each function returns a list of spec dicts for netsim.bench.run_task.

Defaults: G=20 realised graphs x R=20 assignments (400 replicates) per cell; n=5000, d=20, p=0.5.
`labels` are copied into every output row.
"""
from itertools import product

G_REPS, R_REPS = 20, 20

# the mechanisms of the spine family (continuous knobs; names are only labels)
MECH = {
    "lin_s1":   dict(kappa=0.0, sigma=1.0),                 # correct model for L, idiosyncratic noise
    "nl_s0":    dict(kappa=0.8, sigma=0.0),                 # concave response, frozen noise = 0 (pure design variance)
    "nl_s1":    dict(kappa=0.8, sigma=1.0),
    "hop2_s1":  dict(kappa=0.0, w2=0.5, sigma=1.0),         # omitted 2-hop term
    "hop2_s0":  dict(kappa=0.0, w2=0.5, sigma=0.0),
}


def cell(graph, mech, p, ests, tag, labels=None, G=G_REPS, R=R_REPS, **kw):
    spec = dict(graph=graph, mech=mech, design=dict(type="bern", p=p), ests=ests, G=G, R=R, tag=tag,
                labels=dict(labels or {}, mech_name=kw.pop("mech_name", ""), tag=tag))
    spec.update(kw)
    return spec


def E1():
    """H1/H1b/H2: scaling in n, d, p; iid vs design variance; exact projection vs measured bias."""
    out = []
    ests = ["DM", "L", "O", "G"]
    kw = dict(se_for=["L", "O"], hac=True)
    for mn, m in MECH.items():
        for n in (1000, 2000, 5000, 10000, 20000):
            out.append(cell(dict(kind="er", n=n, d=20), m, 0.5, ests, "E1n", dict(n_=n, d_=20, p_=0.5), mech_name=mn, **kw))
        for d in (3, 5, 10, 20, 40, 80):
            if d != 20:
                out.append(cell(dict(kind="er", n=5000, d=d), m, 0.5, ests, "E1d", dict(n_=5000, d_=d, p_=0.5), mech_name=mn, **kw))
    for mn in ("lin_s1", "nl_s0", "nl_s1"):
        for p in (0.1, 0.3, 0.7, 0.9):
            out.append(cell(dict(kind="er", n=5000, d=20), MECH[mn], p, ests, "E1p", dict(n_=5000, d_=20, p_=p), mech_name=mn, **kw))
    return out


def E3():
    """H8: regression vs HT/Hajek (relaxed exposure) over d, curvature, noise, p."""
    out = []
    for d, p, kap, sg in product((3, 5, 8, 12, 20, 40), (0.3, 0.5), (0.0, 0.4, 0.8), (0.0, 1.0)):
        out.append(cell(dict(kind="er", n=5000, d=d), dict(kappa=kap, sigma=sg), p, ["DM", "L", "Q", "O"], "E3",
                        dict(n_=5000, d_=d, p_=p, kappa=kap, sigma=sg), ht_krs=[0.0, 0.1, 0.2, 0.3, 0.4], se_for=[]))
    return out


def E3b():
    """H8 with heterogeneous units (iid heterogeneity of direct and indirect effects): design-based estimators are no
    longer exact when the exposure map is right."""
    out = []
    for d, p, kap, sg in product((3, 5, 8, 12, 20, 40), (0.3, 0.5), (0.0, 0.4, 0.8), (0.0, 1.0)):
        out.append(cell(dict(kind="er", n=5000, d=d), dict(kappa=kap, sigma=sg, b_sd=0.5, g_sd=0.5), p, ["DM", "L", "Q", "O"], "E3b",
                        dict(n_=5000, d_=d, p_=p, kappa=kap, sigma=sg), ht_krs=[0.0, 0.1, 0.2, 0.3, 0.4], se_for=[]))
    return out


def E3c():
    """H8 along n: where does exposure-based estimation (full / relaxed exposure) overtake regression as n grows."""
    out = []
    for d, n, kap in product((3, 5, 8, 12), (2000, 5000, 20000, 100000, 400000), (0.4, 0.8)):
        if n >= 400000 and d > 8:
            continue
        out.append(cell(dict(kind="er", n=n, d=d), dict(kappa=kap, sigma=1.0, b_sd=0.5, g_sd=0.5), 0.5, ["DM", "L", "Q", "O"],
                        "E3c", dict(n_=n, d_=d, p_=0.5, kappa=kap, sigma=1.0), ht_krs=[0.0, 0.1, 0.2, 0.3], se_for=[],
                        G=(6 if n >= 100000 else 12), R=(8 if n >= 100000 else 15)))
    return out


def E4():
    """H1': graph families at matched density, treatment probabilities; collapse in Z."""
    out = []
    ests = ["DM", "L", "Q", "C"]
    fam = []
    for d in (5, 10, 20, 40, 80):
        fam += [dict(kind="er", n=5000, d=d), dict(kind="sbm", n=5000, d=d, k=10, rho=0.7),
                dict(kind="ws", n=5000, k=2 * (d // 2), beta=0.1)]
    for m in (2, 3, 5, 10, 20):
        fam.append(dict(kind="ba", n=5000, m=m))
    fam += [dict(kind="stanford3"), dict(kind="egofb")]
    for gs in fam:
        real = gs["kind"] in ("stanford3", "egofb")
        for p in (0.2, 0.35, 0.5, 0.65, 0.8):
            for sg in (0.0, 1.0):
                if sg == 1.0 and p != 0.5:
                    continue
                out.append(cell(gs, dict(kappa=0.8, sigma=sg), p, ests, "E4", dict(fam=gs["kind"], sigma=sg),
                                se_for=["L"], hac=not real, G=(8 if real else G_REPS), R=(20 if real else R_REPS)))
    return out


def E5():
    """H3: flexibility vs extrapolation across response shapes."""
    out = []
    shapes = {"linear": dict(kappa=0.0), "concave": dict(kappa=0.8, shape="sat", lam=4.0),
              "convex": dict(kappa=0.8, shape="sat", lam=-4.0), "threshold": dict(kappa=1.0, shape="sig", theta=0.6, width=0.08)}
    for gs_, n in product((("er", 5), ("er", 10), ("er", 20), ("er", 40), ("ba", 3), ("ba", 10)), (5000, 20000)):
        kind, v = gs_
        g = dict(kind="er", n=n, d=v) if kind == "er" else dict(kind="ba", n=n, m=v)
        for sn, sh in shapes.items():
            out.append(cell(g, dict(sh, sigma=0.5), 0.5, ["DM", "L", "Q", "C", "G", "O", "ML"], "E5",
                            dict(fam=kind, v=v, n_=n, shape=sn), mech_name=sn, se_for=[], G=12, R=10))
    return out


def E6():
    """H5: graph cluster randomisation, cluster scale (ball radius) and HT/Hajek."""
    out = []
    gfam = {"er": dict(kind="er", n=5000, d=20), "sbm": dict(kind="sbm", n=5000, d=20, k=20, rho=0.7),
            "ws": dict(kind="ws", n=5000, k=20, beta=0.05)}
    for (gn, gs), rad, sg in product(gfam.items(), (0, 1, 2, 3, 4), (0.0, 1.0)):
        spec = cell(gs, dict(kappa=0.8, sigma=sg), 0.5, ["DM", "L", "Q", "C", "O"], "E6",
                    dict(fam=gn, radius=rad, sigma=sg), ht_krs=[0.0, 0.2, 0.4], se_for=["L"], G=12, R=15)
        spec["design"] = dict(type="gcr", p=0.5, radius=rad)
        out.append(spec)
    return out


SHAPES7 = {
    "concave":  dict(kappa=0.8, shape="sat", lam=4.0),
    "convex":   dict(kappa=0.8, shape="sat", lam=-4.0),
    "sig_in":   dict(kappa=1.0, shape="sig", theta=0.5, width=0.10),    # threshold inside the observed support
    "sig_out":  dict(kappa=1.0, shape="sig", theta=0.85, width=0.05),   # threshold beyond the observed support
    "hop2":     dict(kappa=0.0, w2=0.5),                                # omitted 2-hop term
    "linear":   dict(kappa=0.0),
}


def E7():
    """H6/H7: data-only diagnostic and bias-aware interval, evaluation grid."""
    out = []
    gs = [dict(kind="er", n=5000, d=d) for d in (5, 10, 20, 40)] + [dict(kind="ba", n=5000, m=m) for m in (3, 10)] + \
         [dict(kind="sbm", n=5000, d=20, k=10, rho=0.7)]
    for g, p, (sn, sh), sg in product(gs, (0.3, 0.5), SHAPES7.items(), (0.0, 1.0)):
        out.append(cell(g, dict(sh, sigma=sg), p, ["DM", "L", "Q", "C"], "E7", dict(fam=g["kind"], v=g.get("d", g.get("m")),
                        p_=p, shape=sn, sigma=sg), se_for=["L", "Q"], diag=True, diag_q=[0.1, 0.2, 0.3], hac=True, G=20, R=15))
    return out


def CAL():
    """Calibration grid for the bias-aware interval weight w (disjoint parameter values and seeds from E7)."""
    out = []
    shapes = {"concave": dict(kappa=0.6, shape="sat", lam=2.5), "convex": dict(kappa=0.6, shape="sat", lam=-2.5),
              "sig_in": dict(kappa=1.0, shape="sat" if False else "sig", theta=0.55, width=0.12), "linear": dict(kappa=0.0)}
    gs = [dict(kind="er", n=3000, d=d) for d in (7, 15, 30)] + [dict(kind="ba", n=3000, m=4)]
    for g, p, (sn, sh), sg in product(gs, (0.4, 0.6), shapes.items(), (0.5, 1.5)):
        out.append(cell(g, dict(sh, sigma=sg), p, ["DM", "L", "Q", "C"], "CAL", dict(fam=g["kind"], v=g.get("d", g.get("m")),
                        p_=p, shape=sn, sigma=sg), se_for=["L", "Q"], diag=True, diag_q=[0.1, 0.2, 0.3], hac=True, G=12, R=10, seed=1000))
    return out


def E10():
    """Stress mechanisms on heterogeneous-degree graphs: degree-multiplicative interference (count), direct effect and
    baseline varying with degree, omitted 2-hop; synthetic and real topologies."""
    out = []
    mech = {"frac_lin": dict(kappa=0.0), "count": dict(indirect="count"), "het_b": dict(kappa=0.0, het_b=0.5),
            "conf_het": dict(kappa=0.0, het_b=0.5, conf_a=1.0), "count_het": dict(indirect="count", het_b=0.5, conf_a=1.0),
            "hop2": dict(kappa=0.0, w2=0.5)}
    gs = [dict(kind="er", n=5000, d=20), dict(kind="ba", n=5000, m=5), dict(kind="sbm", n=5000, d=20, k=10, rho=0.7),
          dict(kind="stanford3"), dict(kind="egofb")]
    for g, (mn, m) in product(gs, mech.items()):
        real = g["kind"] in ("stanford3", "egofb")
        spec = cell(g, dict(m, sigma=1.0), 0.5, ["DM", "L", "Lc", "LD", "Lcd", "Q", "O"] + ([] if real else ["G"]), "E10",
                    dict(fam=g["kind"], shape=mn), mech_name=mn, se_for=["L"], hac=not real, G=(8 if real else 15), R=15)
        out.append(spec)
    return out


def E11():
    """Selection (REG-G with Lasso selection, sample-split or not) vs fixed feature set."""
    out = []
    shapes = {"concave": dict(kappa=0.8, shape="sat", lam=4.0), "hop2": dict(kappa=0.0, w2=0.5),
              "threshold": dict(kappa=1.0, shape="sig", theta=0.6, width=0.08), "linear": dict(kappa=0.0)}
    for (kind, v), (sn, sh) in product((("er", 10), ("er", 20), ("er", 40), ("ba", 5)), shapes.items()):
        g = dict(kind="er", n=5000, d=v) if kind == "er" else dict(kind="ba", n=5000, m=v)
        out.append(cell(g, dict(sh, sigma=1.0), 0.5, ["DM", "L", "G", "GL", "GLS"], "E11", dict(fam=kind, v=v, shape=sn),
                        mech_name=sn, se_for=[], G=12, R=12))
    return out


def E8():
    """H4: misspecified observed graph (missing / false edges) x interference range (w2)."""
    out = []
    pert = [(0, 0), (0.1, 0), (0.2, 0), (0.4, 0), (0.6, 0), (0, 0.2), (0, 0.5), (0, 1.0), (0.2, 0.2)]
    for gs, (miss, fa), w2 in product((dict(kind="er", n=5000, d=20), dict(kind="ba", n=5000, m=8)), pert, (0.0, 0.5, 1.0)):
        out.append(cell(gs, dict(kappa=0.8, sigma=1.0, w2=w2), 0.5, ["DM", "L", "Q", "G"], "E8",
                        dict(fam=gs["kind"], miss=miss, false=fa, w2=w2), se_for=[], hac=False, gobs=dict(miss=miss, false=fa)))
    return out


def E9():
    """H3 learned regressors (GBM, GCN) and staggered rollout (extra measurements) on a common bench."""
    out = []
    for d in (5, 10, 20, 40):
        out.append(cell(dict(kind="er", n=5000, d=d), dict(kappa=0.8, sigma=1.0), 0.5, ["DM", "L", "C", "ML", "GCN", "GNN"], "E9",
                        dict(fam="er", d_=d), se_for=[], G=10, R=6,
                        stag=[(2, 2), (3, 3), (5, 2), (5, 3), (5, 5), (10, 3)], stag_fresh=1.0))
    return out


def E12():
    """REG-G (fixed rich feature set, matrix-free 2-hop exposure) and Lasso selection on the two real topologies."""
    out = []
    shapes = {k: SHAPES7[k] for k in ("linear", "concave", "sig_in", "hop2")}
    for g, (sn, sh) in product((dict(kind="stanford3"), dict(kind="egofb")), shapes.items()):
        out.append(cell(g, dict(sh, sigma=1.0), 0.5, ["DM", "L", "Q", "G", "O", "GL"], "E12", dict(fam=g["kind"], shape=sn),
                        mech_name=sn, se_for=[], hac=False, G=8, R=15))
    return out


U9 = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
U3 = [0.3, 0.5, 0.7]
UEXT = [0.0, 0.25, 0.5, 0.75, 1.0]      # own extension: includes the corner saturations (declared as such)


def H9():
    """H9 (idea-repo Brief rev. 5): mixed-saturation designs (cluster saturations drawn from a spread, unit-level treatment
    Bernoulli(s_c)) against Bernoulli(.5), same n; REG-L/Q/C/G/O with and without the unit's own saturation (Lp, Qp, Cp);
    staggered rollout at the same n as the extra-measurement comparison; the curvature-rule interval uses se_hac / curv_Q
    computed with the cluster-aware dependence kernel."""
    out = []
    shapes = {k: SHAPES7[k] for k in ("concave", "sig_in", "sig_out", "hop2", "linear")}
    designs_er = [("bern", dict(type="bern", p=0.5)), ("unit_U9", dict(type="mix", p=0.5, unit="unit", levels=U9)),
                  ("ball1_U9", dict(type="mix", p=0.5, unit="ball1", levels=U9)),
                  ("ball1_U3", dict(type="mix", p=0.5, unit="ball1", levels=U3)),
                  ("ball2_U9", dict(type="mix", p=0.5, unit="ball2", levels=U9))]
    designs_sbm = [("bern", dict(type="bern", p=0.5)), ("unit_U9", dict(type="mix", p=0.5, unit="unit", levels=U9)),
                   ("ball1_U9", dict(type="mix", p=0.5, unit="ball1", levels=U9)),
                   ("planted_U9", dict(type="mix", p=0.5, unit="planted", levels=U9)),
                   ("planted_U3", dict(type="mix", p=0.5, unit="planted", levels=U3)),
                   ("planted_Uext", dict(type="mix", p=0.5, unit="planted", levels=UEXT))]
    designs_real = [("bern", dict(type="bern", p=0.5)), ("unit_U9", dict(type="mix", p=0.5, unit="unit", levels=U9)),
                    ("ball1_U9", dict(type="mix", p=0.5, unit="ball1", levels=U9)),
                    ("ball2_U9", dict(type="mix", p=0.5, unit="ball2", levels=U9)),
                    ("louvain_U9", dict(type="mix", p=0.5, unit="louvain1.0", levels=U9)),
                    ("louvain_Uext", dict(type="mix", p=0.5, unit="louvain1.0", levels=UEXT))]

    def add(g, dname, dz, sn, sg, fam, v, G, R, real=False):
        mixed = dz["type"] == "mix"
        ests = ["DM", "L", "Q", "C", "O"] + ([] if real else ["G"]) + (["Lp", "Qp", "Cp"] if mixed else [])
        spec = cell(g, dict(SHAPES7[sn], sigma=sg), 0.5, ests, "H9", dict(fam=fam, v=v, design=dname, shape=sn, sigma=sg),
                    se_for=["L", "Q"] + (["Lp", "Qp"] if mixed else []), hac=True, gstats=True, G=G, R=R,
                    stag=[(5, 3)], stag_fresh=1.0)
        spec["design"] = dz
        out.append(spec)

    for d in (5, 10, 20, 40):
        for (dn, dz), (sn, _), sg in product(designs_er, shapes.items(), (0.0, 1.0)):
            add(dict(kind="er", n=5000, d=d), dn, dz, sn, sg, "er", d, 10, 20)
    for rho in (0.7, 0.95):
        for (dn, dz), (sn, _), sg in product(designs_sbm, shapes.items(), (0.0, 1.0)):
            add(dict(kind="sbm", n=5000, d=20, k=10, rho=rho), dn, dz, sn, sg, "sbm", rho, 10, 20)
    for (dn, dz), sn in product(designs_real, ("concave", "sig_in", "hop2")):
        add(dict(kind="egofb"), dn, dz, sn, 1.0, "egofb", 0, 6, 20, real=True)
    return out


def H9C():
    """H9 at cluster level (idea-repo Brief rev. 6, Preregistration rev. 6): cluster saturations p_k from {.1..9} or {.3,.5,.7}
    (and the own extension with the corner saturations), Bernoulli(p_k) within the cluster, against Bernoulli(.5), GCR at p=.5 on
    the same partition and STAG (extra measurements); SBM planted blocks rho x K x d, Louvain on ER, Stanford3 and ego-Facebook.
    Unit-level mixing is the control predicted to fail.  Variance columns: se_hac (cluster-aware kernel), se_blk (same-cluster
    kernel, post hoc), se_hc (post hoc), as in H9."""
    out = []
    shapes = {k: SHAPES7[k] for k in ("concave", "sig_in", "hop2")}

    def add(g, dname, dz, sn, sg, fam, v, G, R, real=False, hac=True, stag_=False):
        mixed = dz["type"] == "mix"
        ests = ["DM", "L", "Q", "C", "O"] + ([] if real else ["G"]) + (["Lp", "Qp"] if mixed else [])
        spec = cell(g, dict(SHAPES7[sn], sigma=sg), 0.5, ests, "H9C", dict(fam=fam, v=v, design=dname, shape=sn, sigma=sg, **{k_ + "_nom": v_ for k_, v_ in g.items() if k_ in ("k", "rho", "d")}),
                    se_for=["L", "Q"] + (["Lp", "Qp"] if mixed else []), hac=hac, kernels=["blk"], gstats=True, G=G, R=R,
                    cluster_kernel=True, **(dict(stag=[(5, 3)], stag_fresh=1.0) if stag_ else {}))
        spec["design"] = dz
        out.append(spec)

    def designs(part, extra_unit):
        lab = dict(unit="planted") if part == "planted" else dict(unit=part)
        ds = [("bern", dict(type="bern", p=0.5)),
              ("gcr", dict(type="gcr", p=0.5, planted=True) if part == "planted" else dict(type="gcr", p=0.5, louvain_res=1.0)),
              (f"{part}_U9", dict(type="mix", p=0.5, levels=U9, **lab)), (f"{part}_U3", dict(type="mix", p=0.5, levels=U3, **lab)),
              (f"{part}_Uext", dict(type="mix", p=0.5, levels=UEXT, **lab))]
        if extra_unit:
            ds.append(("unit_U9", dict(type="mix", p=0.5, unit="unit", levels=U9)))
        return ds

    for rho, K, d in product((0.5, 0.8, 0.95), (10, 30, 100), (5, 10, 20, 40)):
        g = dict(kind="sbm", n=5000, d=d, k=K, rho=rho)
        for (dn, dz), sn, sg in product(designs("planted", K == 30 and rho in (0.5, 0.95)), shapes, (0.0, 1.0)):
            add(g, dn, dz, sn, sg, "sbm", d, 8, 16, stag_=(dn == "bern"))
    for d in (5, 10, 20, 40):
        for (dn, dz), sn, sg in product(designs("louvain1.0", True), shapes, (0.0, 1.0)):
            add(dict(kind="er", n=5000, d=d), dn, dz, sn, sg, "er_louvain", d, 8, 16, stag_=(dn == "bern"))
    for kind in ("egofb", "stanford3"):
        for (dn, dz), sn in product(designs("louvain1.0", True), shapes):
            add(dict(kind=kind), dn, dz, sn, 1.0, kind, 0, 6, 12, real=True, hac=(kind == "egofb"), stag_=(dn == "bern"))
    return out


def H10():
    """H10 (Brief rev. 6): are specification errors diagnosable from the data?  Feature families F_frac = L (z, g), F_cnt = Lc (z, count),
    F_g2 = Lg2 (z, g, g2), F_cnt2 = Lc2 (z, count, count2) and the encompassing Lgc (z, g, count); Wald tests of the added terms
    under HC and under the distance-2 and distance-4 kernels (the reach of the 2-hop features), spread of tau_hat over the families."""
    out = []
    mech = {"frac_lin": dict(kappa=0.0), "count": dict(indirect="count"), "count_het": dict(indirect="count", het_b=0.5, conf_a=1.0),
            "het_b": dict(kappa=0.0, het_b=0.5), "hop2": dict(kappa=0.0, w2=0.5), "concave": SHAPES7["concave"],
            "sig_in": SHAPES7["sig_in"], "sig_out": SHAPES7["sig_out"]}
    gs = [dict(kind="er", n=5000, d=d) for d in (5, 10, 20, 40)] + [dict(kind="ba", n=5000, m=5), dict(kind="sbm", n=5000, d=20, k=10, rho=0.7),
          dict(kind="egofb"), dict(kind="stanford3")]
    for g, (mn, m), sg in product(gs, mech.items(), (0.5, 1.0)):
        real = g["kind"] in ("stanford3", "egofb")
        spec = cell(g, dict(m, sigma=sg), 0.5, ["DM", "L", "Lc", "Lg2", "Lc2", "Lgc", "Q", "C", "O"], "H10",
                    dict(fam=g["kind"], v=g.get("d", g.get("m", 0)), shape=mn, sigma=sg), mech_name=mn,
                    se_for=["L", "Lc", "Lg2", "Lc2", "Lgc"], hac=g["kind"] != "stanford3",
                    kernels=[] if g["kind"] == "stanford3" else ["k4"], wald={"Lg2": [3], "Lc2": [3], "Lgc": [2, 3]},
                    G=(8 if real else 15), R=15)
        out.append(spec)
    return out


def H9D():
    """H9 at K >= 30 with the registered additions (Preregistration rev. 7): corner-reaching spread as a primary design, oracle-p Bernoulli
    controls (p in .1..9, the oracle is chosen in analysis from the exact projection), a community-heterogeneous shape (direct effect and
    curvature differ across planted communities), cluster-robust variance (se_blk), g1-g2 correlation (g12_corr)."""
    out = []
    shapes = {"concave": SHAPES7["concave"], "sig_in": SHAPES7["sig_in"],
              "comm_concave": dict(SHAPES7["concave"], comm_het=0.5), "comm_sig_in": dict(SHAPES7["sig_in"], comm_het=0.5)}
    pl = dict(unit="planted")
    for rho, K, d in product((0.8, 0.95), (30, 100), (10, 20, 40)):
        g = dict(kind="sbm", n=5000, d=d, k=K, rho=rho)
        ds = [("bern", dict(type="bern", p=0.5)), ("gcr", dict(type="gcr", p=0.5, planted=True)),
              ("planted_U3", dict(type="mix", p=0.5, levels=U3, **pl)), ("planted_U9", dict(type="mix", p=0.5, levels=U9, **pl)),
              ("planted_Uext", dict(type="mix", p=0.5, levels=UEXT, **pl))] + [(f"bern_p{int(q * 10)}", dict(type="bern", p=q)) for q in U9 if q != 0.5]
        for (dn, dz), (sn, sm), sg in product(ds, shapes.items(), (0.0, 1.0)):
            bp = dn.startswith("bern")
            spec = cell(g, dict(sm, sigma=sg), 0.5, ["DM", "L", "Q", "C", "O"] + ([] if bp and dn != "bern" else ["G"]) + (["Lp", "Qp"] if dz["type"] == "mix" else []),
                        "H9D", dict(fam="sbm", v=d, design=dn, shape=sn, sigma=sg, k_nom=K, rho_nom=rho, d_nom=d), se_for=["L", "Q"] + (["Lp", "Qp"] if dz["type"] == "mix" else []),
                        hac=not bp, kernels=[] if bp and dn != "bern" else ["blk"], gstats=True, G=8, R=16, cluster_kernel=not (bp and dn != "bern"))
            spec["design"] = dz
            out.append(spec)
    return out


def H9M():
    """H9 with mirrored shapes (idea-repo#4 request 1, Preregistration rev. 8): the four H9D shapes with the curvature at high g
    (s(g) -> 1 - s(1-g)), same designs, Bernoulli(p) grid and cells, REG-L/Q/O (+ own-saturation Lp/Qp on the mixed designs), SBM rho .8/.95,
    K 30/100, d 10/20/40, sigma 0/1.  Tests whether the truth-free best Bernoulli p (.3 on the H9D shapes, which all bend at low g) belongs to the
    shape family or to the network."""
    out = []
    shapes = {"concave_m": dict(SHAPES7["concave"], mirror=True), "sig_in_m": dict(SHAPES7["sig_in"], theta=0.5, mirror=True),
              "comm_concave_m": dict(SHAPES7["concave"], comm_het=0.5, mirror=True), "comm_sig_in_m": dict(SHAPES7["sig_in"], comm_het=0.5, mirror=True)}
    pl = dict(unit="planted")
    for rho, K, d in product((0.8, 0.95), (30, 100), (10, 20, 40)):
        g = dict(kind="sbm", n=5000, d=d, k=K, rho=rho)
        ds = [("bern", dict(type="bern", p=0.5)), ("gcr", dict(type="gcr", p=0.5, planted=True)),
              ("planted_U3", dict(type="mix", p=0.5, levels=U3, **pl)), ("planted_U9", dict(type="mix", p=0.5, levels=U9, **pl)),
              ("planted_Uext", dict(type="mix", p=0.5, levels=UEXT, **pl))] + [(f"bern_p{int(q * 10)}", dict(type="bern", p=q)) for q in U9 if q != 0.5]
        for (dn, dz), (sn, sm), sg in product(ds, shapes.items(), (0.0, 1.0)):
            bp = dn.startswith("bern")
            spec = cell(g, dict(sm, sigma=sg), 0.5, ["DM", "L", "Q", "O"] + (["Lp", "Qp"] if dz["type"] == "mix" else []),
                        "H9M", dict(fam="sbm", v=d, design=dn, shape=sn, sigma=sg, k_nom=K, rho_nom=rho, d_nom=d), se_for=["L"] + (["Lp"] if dz["type"] == "mix" else []),
                        hac=not bp, kernels=[] if bp and dn != "bern" else ["blk"], gstats=True, G=8, R=16, cluster_kernel=not (bp and dn != "bern"))
            spec["design"] = dz
            out.append(spec)
    return out


def H10C():
    """H10 under clustered designs (Brief rev. 7): power of the nested 2-hop Wald test and the family spread under D_C versus Bernoulli
    (collinearity of g1 and g2), SBM planted blocks."""
    out = []
    pl = dict(unit="planted")
    mech = {"frac_lin": dict(kappa=0.0), "count": dict(indirect="count"), "hop2": dict(kappa=0.0, w2=0.5)}
    for rho, sg in product((0.8, 0.95), (0.5, 1.0)):
        g = dict(kind="sbm", n=5000, d=20, k=30, rho=rho)
        ds = [("bern", dict(type="bern", p=0.5)), ("gcr", dict(type="gcr", p=0.5, planted=True)),
              ("planted_U9", dict(type="mix", p=0.5, levels=U9, **pl)), ("planted_Uext", dict(type="mix", p=0.5, levels=UEXT, **pl))]
        for (dn, dz), (mn, m) in product(ds, mech.items()):
            spec = cell(g, dict(m, sigma=sg), 0.5, ["DM", "L", "Lc", "Lg2", "Lc2", "Lgc", "Q", "C"], "H10C",
                        dict(fam="sbm", v=20, design=dn, shape=mn, sigma=sg, k_nom=30, rho_nom=rho), mech_name=mn,
                        se_for=["L", "Lc", "Lg2", "Lc2", "Lgc"], hac=True, kernels=["blk"], wald={"Lg2": [3], "Lc2": [3], "Lgc": [2, 3]},
                        gstats=True, G=15, R=15, cluster_kernel=True)
            spec["design"] = dz
            out.append(spec)
    return out


GRIDS = dict(H9M=H9M, H9D=H9D, H10C=H10C, H10=H10, H9C=H9C, H9=H9, E12=E12, E3c=E3c, E10=E10, E11=E11, E3b=E3b, E8=E8, E9=E9, E7=E7, CAL=CAL, E1=E1, E3=E3, E4=E4, E5=E5, E6=E6)
