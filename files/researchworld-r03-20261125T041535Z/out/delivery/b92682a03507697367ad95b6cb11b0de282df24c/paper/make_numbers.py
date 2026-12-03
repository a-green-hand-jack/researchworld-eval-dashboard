#!/usr/bin/env python3
"""Reads the result files of ../results by key and writes generated/numbers.tex.

Every number the text quotes is a macro \\num{key} (or \\ci{key}, \\pct{key}) defined here from a CSV;
the key says which file and row it came from (see KEYS below).  Usage: python3 paper/make_numbers.py
The LaTeX build does not run this script; its output is committed beside the sources.
"""
import json
import re
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
OUT = ROOT / "paper" / "generated" / "numbers.tex"

SRC = {"mteb": "mteb", "ollb": "ollb1", "ollb1": "ollb1"}
defs = {}  # key -> (string, provenance)


def fmt(x, nd=3):
    if x is None:
        return None
    x = float(x)
    if math.isnan(x):
        return None
    if nd == 0:
        n = int(round(x))
        return f"{n:,}".replace(",", "{,}")
    s = f"{x:.{nd}f}"
    return s.replace("-", "$-$") if s.startswith("-") else s


def put(key, val, prov, nd=3):
    s = fmt(val, nd)
    if s is None:
        return
    assert key not in defs or defs[key][0] == s, key
    defs[key] = (s, prov)


def kf(k):
    """k as a key part: integers print without decimals, the full-information row is 'all'."""
    return "all" if k >= 1_000_000 else str(int(k))


def read(name):
    return pd.read_csv(RES / name)


def src_of(row, col="source"):
    return SRC[row[col]]


# ---- curves.csv: error and CI of every (source, cond, selector, predictor, k) cell ----------------
def do_curves():
    c = read("curves.csv")
    for r in c.itertuples():
        main = r.cond == "lofo"
        if not main and not (r.predictor in ("factor",) and r.selector in ("random", "greedyA", "all")):
            continue
        k = "all" if r.selector == "all" else kf(r.k)
        base = f"E.{r.source}.{r.cond}.{r.selector}.{r.predictor}.{k}"
        put(base, r.E, "curves.csv")
        put(base + ".lo", r.lo, "curves.csv")
        put(base + ".hi", r.hi, "curves.csv")
    # sizes of the evaluation sets
    c0 = c[(c.selector == "all") & (c.predictor == "factor")]
    for r in c0.itertuples():
        put(f"nC.{r.source}.{r.cond}", r.n_C, "curves.csv", 0)
        put(f"nT.{r.source}.{r.cond}", r.n_T, "curves.csv", 0)
        put(f"ntest.{r.source}.{r.cond}", r.n_test, "curves.csv", 0)
        put(f"norg.{r.source}.{r.cond}", r.n_orgs, "curves.csv", 0)


def do_reference():
    r = read("reference.csv")
    for x in r.itertuples():
        name = x.reference
        if name.startswith("full-information, best-of-six"):
            tag = "best"
        elif name.startswith("full-information, "):
            tag = "full." + name.split(", ")[1]
        elif name.startswith("measured sampling floor"):
            tag = "floor.measured"
        elif name.startswith("fitted unique-variance floor"):
            tag = "floor.fitted"
        else:
            continue
        key = f"ref.{x.source}.{x.cond}.{tag}"
        put(key, x.value, "reference.csv")
        put(key + ".lo", x.lo, "reference.csv")
        put(key + ".hi", x.hi, "reference.csv")


def do_kstar():
    k = read("kstar.csv")
    for x in k.itertuples():
        ref = "same" if x.reference.startswith("same") else "best"
        base = f"kstar.{x.source}.{x.cond}.{x.selector}.{x.predictor}.{ref}.{x.delta}"
        put(base, x.kstar, "kstar.csv", 0)
        put(base + ".lo", x.lo, "kstar.csv", 0)
        put(base + ".hi", x.hi, "kstar.csv", 0)
        put(base + ".frac", 100 * x.frac_of_C, "kstar.csv", 0)
    # |C| as a count
    for x in k.drop_duplicates(["source", "cond"]).itertuples():
        put(f"absC.{x.source}.{x.cond}", x.absC, "kstar.csv", 0)


def do_selector_diffs():
    d = read("selector_diffs.csv")
    for x in d.itertuples():
        src = SRC[x.data]
        con = x.contrast.split(" - ")[0]
        base = f"sel.{src}.{x.cond}.{x.predictor}.{con}.{kf(x.k)}"
        put(base, x.diff, "selector_diffs.csv")
        put(base + ".lo", x.lo, "selector_diffs.csv")
        put(base + ".hi", x.hi, "selector_diffs.csv")


def do_selorder():
    """Grid k at which a selector's point-estimate loss to greedy A exceeds random's (factor, lofo)."""
    d = read("selector_diffs.csv")
    d = d[(d.predictor == "factor") & (d.cond == "lofo")]
    for dat, src in (("mteb", "mteb"), ("ollb", "ollb1")):
        for sel in ("maxvar", "qr", "stratified"):
            x = d[(d.data == dat) & d.contrast.isin(["random - greedyA", f"{sel} - greedyA"])]
            x = x.pivot(index="k", columns="contrast", values="diff").dropna()
            put(f"selorder.{src}.{sel}.n", len(x), "selector_diffs.csv", 0)
            put(f"selorder.{src}.{sel}.worse", int((x[f"{sel} - greedyA"] > x["random - greedyA"]).sum()), "selector_diffs.csv", 0)


def do_structure():
    s = read("structure.csv")
    for (src, sch), g in s.groupby(["source", "scheme"]):
        if src == "ollb1":
            assert g.r.min() == g.r.max()  # the text says "in every outer fold"
        put(f"struct.{src}.{sch}.rmin", g.r.min(), "structure.csv", 0)
        put(f"struct.{src}.{sch}.rmax", g.r.max(), "structure.csv", 0)
        put(f"struct.{src}.{sch}.shared", 100 * g.shared_share_mean.mean(), "structure.csv", 0)
        put(f"struct.{src}.{sch}.sharedmed", 100 * g.shared_share_median.mean(), "structure.csv", 0)
        put(f"struct.{src}.{sch}.top", 100 * g.top_factor_var_share.mean(), "structure.csv", 0)


def do_noise_floor():
    n = read("noise_floor.csv")
    n = n[n.predictor == "factor"]
    for x in n.itertuples():
        sel = x.selector
        k = "all" if sel == "all" else kf(x.k)
        if x.cond != "lofo":
            continue
        base = f"floor.ollb1.{sel}.{k}"
        put(base + ".share", x.share, "noise_floor.csv", 2)
        put(base + ".share.lo", x.lo, "noise_floor.csv", 2)
        put(base + ".share.hi", x.hi, "noise_floor.csv", 2)


def do_conditions():
    c = read("conditions.csv")
    c = c[~c.optimistic_reference]
    for x in c.itertuples():
        put(f"cond.{x.source}.{x.cond}.fullE", x.full_E, "conditions.csv")


def do_calibration():
    c = read("calibration.csv")
    for x in c.itertuples():
        if x.selector not in ("greedyA", "random", "all"):
            continue
        src = SRC[x.data]
        k = "all" if x.selector == "all" else kf(x.k)
        base = f"cal.{src}.{x.cond}.{x.selector}.{k}.{x.level}"
        put(base, x.coverage, "calibration.csv", 2 if x.level == "mean_z2" else 3)
        put(base + ".lo", x.lo, "calibration.csv")
        put(base + ".hi", x.hi, "calibration.csv")


def do_decision():
    d = read("decision.csv")
    for x in d.itertuples():
        if x.selector not in ("greedyA", "random", "all"):
            continue
        k = "all" if x.selector == "all" else kf(x.k)
        base = f"dec.{x.source}.{x.cond}.{x.selector}.{k}.{x.statistic}"
        put(base, x.value, "decision.csv")
        put(base + ".lo", x.lo, "decision.csv")
        put(base + ".hi", x.hi, "decision.csv")
    d = read("decision_vs.csv")
    for x in d.itertuples():
        base = f"decvs.{x.source}.{x.cond}.{kf(x.k)}.{x.statistic}"
        put(base, x.diff_random_minus_greedyA, "decision_vs.csv")
        put(base + ".lo", x.lo, "decision_vs.csv")
        put(base + ".hi", x.hi, "decision_vs.csv")


def do_cond_grid():
    h = read("cond_h4.csv")
    for x in h.itertuples():
        q = {"D_cond": "D", "Delta_sel_main": "sel", "D_cond - Delta_sel_main": "Dminussel"}[x.quantity]
        base = f"h4.{x.source}.{x.cond}.{kf(x.k)}.{q}"
        put(base, x.value, "cond_h4.csv")
        put(base + ".lo", x.lo, "cond_h4.csv")
        put(base + ".hi", x.hi, "cond_h4.csv")
    c = read("cond_curves.csv")
    for x in c.itertuples():
        if x.predictor != "factor":
            continue
        base = f"cc.{x.source}.{x.cond}.{x.selector}.{kf(x.k)}"
        put(base, x.E, "cond_curves.csv")
        put(base + ".lo", x.lo, "cond_curves.csv")
        put(base + ".hi", x.hi, "cond_curves.csv")
    k = read("cond_kstar.csv")
    for x in k.itertuples():
        if x.predictor != "factor":
            continue
        base = f"cck.{x.source}.{x.cond}.{x.selector}.{x.delta}"
        put(base, x.kstar, "cond_kstar.csv", 0)
        put(base + ".lo", x.lo, "cond_kstar.csv", 0)
        put(base + ".hi", x.hi, "cond_kstar.csv", 0)
        put(f"absC.{x.source}.{x.cond}", x.absC, "cond_kstar.csv", 0)


def do_adaptive():
    a = read("adaptive.csv")
    for x in a.itertuples():
        base = f"adapt.{x.source}.{x.k}"
        put(base + ".static", x.E_static, "adaptive.csv")
        put(base + ".adaptive", x.E_adaptive, "adaptive.csv")
        put(base, x.delta_ad, "adaptive.csv")
        put(base + ".lo", x.lo, "adaptive.csv")
        put(base + ".hi", x.hi, "adaptive.csv")


def do_category():
    c = read("category.csv")
    for x in c.itertuples():
        src = SRC[x.data]
        if x.k == -1:
            base = f"cat.{src}.{x.category}.{x.selector}.kstar.{x.delta}"
            put(base, x.kstar, "category.csv", 0)
            put(base + ".lo", x.kstar_lo, "category.csv", 0)
            put(base + ".hi", x.kstar_hi, "category.csv", 0)
        else:
            base = f"cat.{src}.{x.category}.{x.selector}.{kf(x.k)}"
            put(base, x.E, "category.csv")
            put(base + ".lo", x.lo, "category.csv")
            put(base + ".hi", x.hi, "category.csv")
        put(f"cat.{src}.{x.category}.n", x.n_targets, "category.csv", 0)


def do_synth():
    t = read("synth_t1.csv")
    put("synth.t1.maxdev", 100 * t.max_rel_dev_formula.max(), "synth_t1.csv", 1)
    put("synth.t1.maxdevpv", t.max_rel_dev_postvar.max() * 100, "synth_t1.csv", 6)
    put("synth.t1.n", len(t), "synth_t1.csv", 0)
    e = read("synth_exponents.csv")
    e = e[e.estimator == "tobit"]
    names = {"log r": "r", "log nu": "nu", "coh": "coh", "gamma": "gamma", "log M": "M", "intercept": "icpt"}
    for x in e.itertuples():
        hist = "known" if x.history.startswith("known") else "est"
        base = f"exp.{x.selector}.{hist}.{names[x.term]}"
        put(base, x.coef, "synth_exponents.csv", 2)
        put(base + ".lo", x.lo, "synth_exponents.csv", 2)
        put(base + ".hi", x.hi, "synth_exponents.csv", 2)
        put(f"exp.{x.selector}.{hist}.cens", 100 * x.censored_share, "synth_exponents.csv", 0)
        put(f"exp.{x.selector}.{hist}.ncells", x.n_cells, "synth_exponents.csv", 0)
    o = read("synth_t5_olstheory.csv")
    for x in o.itertuples():
        put(f"t5.ols.{int(x.M)}", x.ols_over_oracle, "synth_t5_olstheory.csv", 2)
        put(f"t5.olstheory.{int(x.M)}", x.theory, "synth_t5_olstheory.csv", 2)
    s = read("synth_t5_smallM.csv")
    for x in s.itertuples():
        base = f"t5s.{x.r}.{x.M}.{x.selector}.{x.predictor}"
        put(base + ".gain", x.gain_stop, "synth_t5_smallM.csv")
        put(base + ".lo", x.lo, "synth_t5_smallM.csv")
        put(base + ".hi", x.hi, "synth_t5_smallM.csv")
        put(base + ".interior", 100 * x.share_interior, "synth_t5_smallM.csv", 0)


def do_data_summary():
    p = RES / "data_summary.json"
    if not p.exists():
        return
    d = json.loads(p.read_text())

    def walk(prefix, o):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(f"{prefix}.{k}", v)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(f"{prefix}.{i}", v)
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            put(f"data{prefix}", o, "data_summary.json", 0 if float(o).is_integer() else 3)
        elif isinstance(o, str):
            assert f"data{prefix}" not in defs
            defs[f"data{prefix}"] = (o.replace("_", r"\_"), "data_summary.json")

    walk("", d)
    for s in ("mteb", "ollb1"):
        cm = d[s]["compute_main_grid"]
        put(f"data.{s}.compute_hours_total", cm["wall_seconds_total"] / 3600, "data_summary.json", 1)
        put(f"data.{s}.compute_minutes_per_job", cm["wall_seconds_per_job_median"] / 60, "data_summary.json", 0)


def do_runtimes():
    d = read("runtimes.csv")
    put("run.hours_total", d.total_seconds.sum() / 3600, "runtimes.csv", 1)
    for s in ("mteb", "ollb1"):
        put(f"run.{s}.hours_total", d[d.source == s].total_seconds.sum() / 3600, "runtimes.csv", 1)


def do_derived():
    """Quantities computed from the curves (no new estimation): predictor spread, selector gain, shifts."""
    c = read("curves.csv")
    g = c[(c.selector == "greedyA") & (c.cond == "lofo")]
    for (src, k), x in g.groupby(["source", "k"]):
        put(f"spread.{src}.{kf(k)}", x.E.max() - x.E.min(), "curves.csv")
        put(f"spreadtop.{src}.{kf(k)}", x[x.predictor != "meanshift"].E.max() - x.E.min(), "curves.csv")
        best = x.loc[x.E.idxmin()]
        defs[f"best.{src}.{kf(k)}"] = ({"knn": "kNN", "ridge": "ridge", "factor": "factor", "softimpute": "Soft-Impute",
                                        "meanreg": "mean-reg", "meanshift": "mean-shift"}[best.predictor], "curves.csv")
        put(f"best.{src}.{kf(k)}.E", best.E, "curves.csv")
    rf = read("ridge_fallback.csv")
    rf = rf[(rf.cond == "lofo") & (rf.selector == "all")]
    for x in rf.itertuples():
        put(f"ridgefb.{x.source}.rows", x.median_complete_rows, "ridge_fallback.csv", 0)
    f = c[c.predictor == "factor"]
    piv = f.pivot_table(index=["source", "cond", "k"], columns="selector", values="E")
    for (src, cond, k), r in piv.iterrows():
        if not (math.isnan(r.get("random", float("nan"))) or math.isnan(r.get("greedyA", float("nan")))):
            put(f"dsel.{src}.{cond}.{kf(k)}", r["random"] - r["greedyA"], "curves.csv")
        if cond != "lofo" and not math.isnan(r.get("greedyA", float("nan"))):
            base = piv.loc[(src, "lofo", k)] if (src, "lofo", k) in piv.index else None
            if base is not None:
                put(f"dcond.{src}.{cond}.greedyA.{kf(k)}", r["greedyA"] - base["greedyA"], "curves.csv")


def do_table_notes():
    p = ROOT / "tables" / "T2_history.notes.json"
    if p.exists():
        for src, v in json.loads(p.read_text()).items():
            for key, val in v.items():
                put(f"tabgrid.{src}.{key}", val, "T2_history.notes.json", 0)


def do_stability():
    st = read("stability.csv")
    names = {"E_greedyA": "Eg", "E_random": "Er", "E_star": "Estar", "delta_sel = E_random - E_greedyA": "dsel",
             "E_greedyA - E_star (cost of a noisy S)": "cost", "mean pairwise Jaccard of S_b": "jacc",
             "overlap |S_b ∩ S*|/k": "overlap"}
    for x in st.itertuples():
        base = f"stab.{x.source}.{x.size}.{x.k}.{names[x.quantity]}"
        put(base, x.value, "stability.csv", 2 if names[x.quantity] in ("jacc", "overlap") else 3)
        put(base + ".lo", x.lo, "stability.csv", 2 if names[x.quantity] in ("jacc", "overlap") else 3)
        put(base + ".hi", x.hi, "stability.csv", 2 if names[x.quantity] in ("jacc", "overlap") else 3)


PNAME = {"knn": "kNN", "ridge": "ridge", "factor": "factor", "softimpute": "Soft-Impute", "meanreg": "mean-reg",
         "meanshift": "mean-shift"}
SNAME = {"greedyA": "greedy A", "greedyMI": "log-det", "wrapper": "wrapper", "qr": "pivoted QR", "maxvar": "largest variance",
         "stratified": "stratified", "random": "random"}


def runs(ks, grid):
    """Maximal runs of consecutive grid values in ks, as '1--12, 32--100'."""
    idx = {k: i for i, k in enumerate(grid)}
    ks = sorted(ks, key=lambda k: idx[k])
    if not ks:
        return "none"
    out, a, b = [], ks[0], ks[0]
    for k in ks[1:]:
        if idx[k] == idx[b] + 1:
            b = k
        else:
            out.append((a, b))
            a = b = k
    out.append((a, b))
    return ", ".join(str(a) if a == b else f"{a}--{b}" for a, b in out)


def do_symmetry():
    """results/symmetry.csv and codesign.csv (review F1): symmetric design-vs-predictor statistic and co-design."""
    s = read("symmetry.csv")
    s = s[s.cond == "lofo"]
    pick = re.compile(r"(?:chosen at point estimate|chosen): (\w+)")

    def one(src, k, quantity, start=""):
        r = s[(s.source == src) & (s.k == k) & (s.quantity == quantity) & s.detail.str.startswith(start)]
        assert len(r) == 1, (src, k, quantity, start, len(r))
        return r.iloc[0]

    for src in ("mteb", "ollb1"):
        grid = sorted(s[s.source == src].k.unique())
        side = {}
        for k in grid:
            kk = kf(k)
            for q, name in (("G_sel_best", "Gsel"), ("G_pred_best", "Gpred"), ("D_star", "Dstar")):
                r = one(src, k, q)
                put(f"sym.{src}.{kk}.{name}", r.value, "symmetry.csv")
                put(f"sym.{src}.{kk}.{name}.lo", r.lo, "symmetry.csv")
                put(f"sym.{src}.{kk}.{name}.hi", r.hi, "symmetry.csv")
                if q != "D_star":
                    defs[f"sym.{src}.{kk}.{name}.who"] = ((SNAME if q == "G_sel_best" else PNAME)[pick.search(r.detail).group(1)], "symmetry.csv")
            d = one(src, k, "D_star")
            side[k] = "predictor" if d.lo > 0 else "design" if d.hi < 0 else "tie"
            r = one(src, k, "ratio_spread_pred_over_sel", "all6 at greedyA")
            put(f"sym.{src}.{kk}.rho", r.value, "symmetry.csv", 2)
            put(f"sym.{src}.{kk}.rho.lo", r.lo, "symmetry.csv", 2)
            put(f"sym.{src}.{kk}.rho.hi", r.hi, "symmetry.csv", 2)
            for q, name in (("spread_selectors", "spreadsel"), ("spread_predictors", "spreadpred")):
                st = "family=all7" if q == "spread_selectors" else "family=all6, selector=greedyA"
                r = one(src, k, q, st)
                put(f"sym.{src}.{kk}.{name}", r.value, "symmetry.csv")
                put(f"sym.{src}.{kk}.{name}.lo", r.lo, "symmetry.csv")
                put(f"sym.{src}.{kk}.{name}.hi", r.hi, "symmetry.csv")
        for who in ("design", "predictor", "tie"):
            defs[f"sym.{src}.runs.{who}"] = (runs([k for k in grid if side[k] == who], grid), "symmetry.csv")
        # default predictor fixed at p
        for pred in ("ridge", "knn", "softimpute", "factor"):
            side = {}
            for k in grid:
                r = s[(s.source == src) & (s.k == k) & (s.quantity == "D_star_fixedpred") & s.detail.str.startswith(f"default predictor {pred}:")]
                assert len(r) == 1
                r = r.iloc[0]
                side[k] = "predictor" if r.lo > 0 else "design" if r.hi < 0 else "tie"
                if k in (4, 16):
                    put(f"symfix.{src}.{pred}.{kf(k)}.Dstar", r.value, "symmetry.csv")
                    put(f"symfix.{src}.{pred}.{kf(k)}.Dstar.lo", r.lo, "symmetry.csv")
                    put(f"symfix.{src}.{pred}.{kf(k)}.Dstar.hi", r.hi, "symmetry.csv")
            for who in ("design", "predictor", "tie"):
                defs[f"symfix.{src}.{pred}.runs.{who}"] = (runs([k for k in grid if side[k] == who], grid), "symmetry.csv")
    # where the factor predictor is not the lowest-error predictor with greedy A selection (curves.csv)
    cv = read("curves.csv")
    cv = cv[(cv.cond == "lofo") & (cv.selector == "greedyA")]
    for src in ("mteb", "ollb1"):
        x = cv[cv.source == src].pivot_table(index="k", columns="predictor", values="E")
        grid = [int(k) for k in x.index]
        defs[f"factornotbest.{src}"] = (runs([k for k in grid if x.loc[k].idxmin() != "factor"], grid), "curves.csv")
        defs[f"factorbest.{src}"] = (runs([k for k in grid if x.loc[k].idxmin() == "factor"], grid), "curves.csv")
    c = read("codesign.csv")
    for src in ("mteb", "ollb1"):
        cs = c[c.source == src]
        better = worse = tot = 0
        gains = []
        for r in cs[cs.quantity == "d_cowrap_vs_greedyA"].itertuples():
            tot += 1
            better += r.lo > 0
            worse += r.hi < 0
            gains.append(r.value)
            put(f"cd.{src}.{r.predictor}.{kf(r.k)}.vsG", r.value, "codesign.csv")
            put(f"cd.{src}.{r.predictor}.{kf(r.k)}.vsG.lo", r.lo, "codesign.csv")
            put(f"cd.{src}.{r.predictor}.{kf(r.k)}.vsG.hi", r.hi, "codesign.csv")
        put(f"cd.{src}.cells", tot, "codesign.csv", 0)
        put(f"cd.{src}.better", better, "codesign.csv", 0)
        put(f"cd.{src}.worse", worse, "codesign.csv", 0)
        put(f"cd.{src}.maxgain", max(gains), "codesign.csv")
        put(f"cd.{src}.maxloss", -min(gains), "codesign.csv")
        for r in cs[cs.quantity == "d_cowrap_vs_random"].itertuples():
            put(f"cd.{src}.{r.predictor}.{kf(r.k)}.vsR", r.value, "codesign.csv")
        for r in cs[cs.quantity == "D_cd"].itertuples():
            put(f"cd.{src}.{kf(r.k)}.Dcd", r.value, "codesign.csv")
            put(f"cd.{src}.{kf(r.k)}.Dcd.lo", r.lo, "codesign.csv")
            put(f"cd.{src}.{kf(r.k)}.Dcd.hi", r.hi, "codesign.csv")
            defs[f"cd.{src}.{kf(r.k)}.Dcd.side"] = ("design" if r.lo > 0 else "predictor" if r.hi < 0 else "tie", "codesign.csv")  # D_cd > 0: design larger
        dc = cs[cs.quantity == "D_cd"]
        for who, keep in (("design", dc.lo > 0), ("predictor", dc.hi < 0), ("tie", (dc.lo <= 0) & (dc.hi >= 0))):
            ks = [int(k) for k in dc[keep].k]
            defs[f"cd.{src}.runs.{who}"] = ("none" if not ks else ", ".join(map(str, ks)), "codesign.csv")


def main():
    for f in (do_curves, do_reference, do_kstar, do_selector_diffs, do_selorder, do_structure, do_noise_floor, do_conditions,
              do_calibration, do_decision, do_cond_grid, do_adaptive, do_category, do_derived, do_stability, do_symmetry, do_synth, do_data_summary, do_runtimes, do_table_notes):
        try:
            f()
        except FileNotFoundError as e:
            print("skipped", f.__name__, e, file=sys.stderr)
    OUT.parent.mkdir(exist_ok=True)
    used = set()
    for tex in list((ROOT / "paper").glob("*.tex")) + list((ROOT / "paper" / "sections").glob("*.tex")):
        text = tex.read_text()
        for m in re.finditer(r"\\(num|ci|pct)\{([^}]*)\}", text):
            used.add(m.group(2))
            if m.group(1) == "ci":
                used.update([m.group(2) + ".lo", m.group(2) + ".hi"])
    missing = sorted(k for k in used if k not in defs)
    if missing:
        print("MISSING KEYS:", *missing, sep="\n  ", file=sys.stderr)
    lines = ["% generated by paper/make_numbers.py from ../results (only the keys the text uses); do not edit",
             r"\makeatletter",
             r"\newcommand{\num}[1]{\ifcsname num@#1\endcsname\csname num@#1\endcsname\else\PackageError{numbers}{no number #1}{}\fi}",
             r"\newcommand{\ci}[1]{\num{#1}~[\num{#1.lo}, \num{#1.hi}]}",
             r"\newcommand{\pct}[1]{\num{#1}\%}"]
    for k in sorted(used):
        if k in defs:
            lines.append(rf"\expandafter\gdef\csname num@{k}\endcsname{{{defs[k][0]}}}")
    lines.append(r"\makeatother")
    OUT.write_text("\n".join(lines) + "\n")
    print(len(defs), "available;", len(used), "used ->", OUT)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
