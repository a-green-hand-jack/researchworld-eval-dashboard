#!/usr/bin/env python3
"""Exploratory follow-up aggregation (Brief rev. 8-10; experiment-repo#4, #5): everything here is post hoc and flagged exploratory.
The primary tidy files (aggregate.py) are not touched; this script writes separate files with the same family-bootstrap
conventions (same family universe and seeds as aggregate.py, so shared quantities agree with cells.csv / contrasts.csv).

  adapt_cells.csv         ADAPT and its three candidates (ESS ratio, MAE, tau-b), benchmark and group level, interp (S = all/100/30/10) and extrap
  adapt_choice.csv        share of partitions in which ADAPT picked each candidate, and agreement with the target-best candidate
  adapt_summary.csv       per cell: ESS of ADAPT and of the fixed rules, regret ratios, no-harm check
  adapt_noharm.csv        no-harm rule: share of interpolation cells with ADAPT ESS ratio < 1 and the cells below 1 - f, per level, group and k
  adapt_verdict.csv       the pre-fixed ADAPT decision rules per group (regret at the headline cell and at k = 50, S in {10, 30}; no-harm)
  contrasts_x2.csv        paired contrasts: ADAPT vs SRS / SRS_DIFF / SADE / BESTK, SADE vs SRS_DIFF (ESS units), KNN_ADJ random-vs-blocked
  b2_holm.csv             SADE vs BESTK (B2) at the two fixed cells, B = 2000, Holm over 2 cells x 3 groups x 2 metrics; BESTK vs SRS+cal tau
  hregime.csv             log ESS ratio of BESTK / SADE / SRS_DIFF against S and S/k (interp and extrap), per benchmark and group
  hregime_distbin.csv     extrapolation vs interpolation in the same accuracy-gap bin (BESTK / SADE / SRS_DIFF)
  hregime_tests.csv       the three falsifiers of H-regime (collapse onto S/k, non-decreasing in S, extrapolation below interpolation)
  sibling_split.csv       random split: share of targets with a source sibling; ESS and tau-b of KNN_ADJ / BESTK / ... by that indicator

usage: aggregate_adapt.py --raw DIR --adapt DIR --out DIR [--only adapt,b2,hreg,sibling,rvb]
"""
import argparse, os, sys, glob, json
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aggregate as AG
from bpred import analysis as A, data

CANDS = ("SRS_DIFF", "SADE", "BESTK")      # candidates of the choice rule (--cands); ANAME = name of the rule (--aname)
ANAME = "ADAPT"
SEQ = ("interp", "extrap")
SLEV = ("all", "100", "30", "10")
HEAD = AG.HEAD
ci, pval, sd = AG.ci, AG.pval, AG.sd
AG.FULLRANK = AG.FULLRANK | {"ADAPT", "ADAPT4", "KNN_ADJ"}


def sval(S):
    return int(S) if S != "all" else 10 ** 6


def load_cells(b, sp, S, raw, adapt):
    cl = A.Cells(b, sp, S, raw=raw)
    cl.adapt_ok = False
    if not adapt or sp not in SEQ or not len(cl):
        return cl
    ads = []
    for p in cl.parts:
        f = os.path.join(adapt, b, f"{sp}_S{S}_p{p['meta']['part']}.npz")
        if not os.path.exists(f):
            print(f"  ADAPT missing {f}: cell skipped", flush=True)
            return cl
        ads.append(np.load(f, allow_pickle=True))
    for p, z in zip(cl.parts, ads):
        p["adapt"] = dict(ks=[int(k) for k in z["ks"]], choice=z["choice"], score=z["score"])
        for ik, k in enumerate(p["adapt"]["ks"]):
            key = f"{CANDS[int(z['choice'][ik])]}__k{k}"
            if key in p["z"]:
                p["z"][f"{ANAME}__k{k}"] = p["z"][key]
    cl.adapt_ok = True
    return cl


def group_arr(sg, bl, m, k, met):
    ds = [sg[b].get((m, k)) for b in bl]
    if any(d is None or met not in d for d in ds) or len({len(d[met]) for d in ds}) != 1:
        return None
    arr = np.array([d[met] for d in ds])
    return np.exp(np.mean(np.log(arr), 0)) if met == "ESS_RATIO" else np.mean(arr, 0)


def mv(d, met):
    if met == "LOGESS":
        return np.log(d["ESS_RATIO"]) if "ESS_RATIO" in d else None
    return d.get(met)


def choice_rows(cl, b, g, sp, S, k):
    """share of partitions in which each candidate was chosen; agreement with the target-best candidate (pooled MSE of the
    partition's targets and draws; ties as in the choice, first candidate)."""
    cnt = np.zeros(len(CANDS))
    agree = 0
    n = 0
    for p in cl.parts:
        ad = p.get("adapt")
        if ad is None or k not in ad["ks"]:
            continue
        ik = ad["ks"].index(k)
        z = p["z"]
        tr = z["truth"].astype(np.float64)
        mse = []
        for c in CANDS:
            e = z[f"{c}__k{k}"].astype(np.float64) - tr[None, :]
            mse.append((e ** 2).mean())
        best = min(range(len(CANDS)), key=lambda i: (mse[i], i))
        ch = int(ad["choice"][ik])
        cnt[ch] += 1
        agree += int(ch == best)
        n += 1
    if n == 0:
        return None
    return dict(level="benchmark", benchmark_or_group=b, group=g, split=sp, S=S, k=k, n_partitions=n,
                **{f"share_{c}": cnt[i] / n for i, c in enumerate(CANDS)}, agreement=agree / n)


def run_adapt(a, groups, inv, out):
    methods = [ANAME] + list(dict.fromkeys(("SRS",) + CANDS)) + ["SRS_CAL_ISO"]
    cell_rows, con_rows, ch_rows = [], [], []
    PAIRS = {f"{ANAME}_vs_{c}": (ANAME, c, ("LOGESS", "MAE", "TAU")) for c in CANDS if ANAME != "ADAPT"} if ANAME != "ADAPT" else {"X7_ADAPT_vs_SRS": ("ADAPT", "SRS", ("LOGESS", "MAE", "TAU")),
             "X8_SADE_vs_SRSDIFF": ("SADE", "SRS_DIFF", ("LOGESS", "MAE", "TAU")),
             "X9_ADAPT_vs_SRSDIFF": ("ADAPT", "SRS_DIFF", ("LOGESS", "MAE", "TAU")),
             "X10_ADAPT_vs_SADE": ("ADAPT", "SADE", ("LOGESS", "MAE", "TAU")),
             "X11_ADAPT_vs_BESTK": ("ADAPT", "BESTK", ("LOGESS", "MAE", "TAU"))}
    if ANAME != "ADAPT":
        PAIRS[f"{ANAME}_vs_SRS"] = (ANAME, "SRS", ("LOGESS", "MAE", "TAU"))
    for sp in SEQ:
        for S in SLEV:
            cellsd = {}
            for b in a.benches:
                if (b, sp, S) in inv:
                    cl = load_cells(b, sp, S, a.raw, a.adapt)
                    if cl.adapt_ok:
                        cellsd[b] = cl
            if not cellsd:
                continue
            print(f"adapt {sp} S={S}: {sorted(cellsd)}", flush=True)
            stats_b = {}
            Bn = a.B_head if (sp, S) == HEAD[:2] else a.B
            for b, cl in cellsd.items():
                fu = cl.fams()
                C = A.fam_counts(fu, Bn, seed=sd(b, sp, S))
                st, _ = AG.bench_stats(cl, [m for m in methods if m in cl.methods()], cl.ks(), C, {f: i for i, f in enumerate(fu)},
                                       full_rank_ks=(HEAD[2],) if (sp, S) == HEAD[:2] else ())
                stats_b[b] = st
                nfam = len(fu)
                for (m, k), d in st.items():
                    for met in ("ESS_RATIO", "MAE", "TAU"):
                        if met in d:
                            lo, hi = ci(d[met])
                            cell_rows.append(dict(level="benchmark", benchmark=b, group=data.GROUP[b], split=sp, S=S, k=k, method=m,
                                                  metric=met, value=float(d[met][0]), ci_lo=lo, ci_hi=hi, n_families=nfam,
                                                  n_partitions=len(cl), n_boot=len(d[met]) - 1))
                for k in cl.ks():
                    r = choice_rows(cl, b, data.GROUP[b], sp, S, k)
                    if r:
                        ch_rows.append(r)
                for cn, (mA, mB, mets) in PAIRS.items():
                    for k in cl.ks():
                        for met in mets:
                            dA, dB = st.get((mA, k)), st.get((mB, k))
                            if dA is None or dB is None or mv(dA, met) is None or mv(dB, met) is None:
                                continue
                            d = mv(dA, met) - mv(dB, met)
                            lo, hi = ci(d)
                            con_rows.append(dict(level="benchmark", benchmark_or_group=b, group=data.GROUP[b], split=sp, S=S, k=k,
                                                 contrast=cn, metric=met, diff=float(d[0]), ci_lo=lo, ci_hi=hi, p_raw=pval(d),
                                                 n_families=nfam, n_boot=len(d) - 1, exploratory=1))
            for g, bl in groups.items():
                bl = [b for b in bl if b in cellsd]
                if not bl:
                    continue
                fu = sorted({f for b in bl for f in cellsd[b].fams()})
                fi = {f: i for i, f in enumerate(fu)}
                C = A.fam_counts(fu, Bn, seed=sd(g, sp, S))
                sg = {}
                for b in bl:
                    cl = cellsd[b]
                    sg[b], _ = AG.bench_stats(cl, [m for m in methods if m in cl.methods()], cl.ks(), C, fi,
                                              full_rank_ks=(HEAD[2],) if (sp, S) == HEAD[:2] else ())
                ks = sorted({k for b in bl for (_, k) in sg[b]})
                for m in methods:
                    for k in ks:
                        for met in ("ESS_RATIO", "MAE", "TAU"):
                            arr = group_arr(sg, bl, m, k, met)
                            if arr is None:
                                continue
                            lo, hi = ci(arr)
                            cell_rows.append(dict(level="group", benchmark=g, group=g, split=sp, S=S, k=k, method=m, metric=met,
                                                  value=float(arr[0]), ci_lo=lo, ci_hi=hi, n_families=len(fu),
                                                  n_partitions=min(len(cellsd[b]) for b in bl), n_boot=len(arr) - 1))
                for cn, (mA, mB, mets) in PAIRS.items():
                    for k in ks:
                        for met in mets:
                            per = []
                            for b in bl:
                                dA, dB = sg[b].get((mA, k)), sg[b].get((mB, k))
                                if dA is None or dB is None or mv(dA, met) is None or mv(dB, met) is None:
                                    break
                                per.append(mv(dA, met) - mv(dB, met))
                            if len(per) != len(bl):
                                continue
                            d = np.mean(per, 0)
                            lo, hi = ci(d)
                            con_rows.append(dict(level="group", benchmark_or_group=g, group=g, split=sp, S=S, k=k, contrast=cn, metric=met,
                                                 diff=float(d[0]), ci_lo=lo, ci_hi=hi, p_raw=pval(d), n_families=len(fu),
                                                 n_boot=len(d) - 1, exploratory=1))
                for k in ks:
                    rs = [choice_rows(cellsd[b], b, g, sp, S, k) for b in bl]
                    rs = [r for r in rs if r]
                    if rs:
                        ch_rows.append(dict(level="group", benchmark_or_group=g, group=g, split=sp, S=S, k=k,
                                            n_partitions=min(r["n_partitions"] for r in rs),
                                            **{key: float(np.mean([r[key] for r in rs])) for key in
                                               tuple(f"share_{c}" for c in CANDS) + ("agreement",)}))
    cells = pd.DataFrame(cell_rows)
    con = pd.DataFrame(con_rows)
    ch = pd.DataFrame(ch_rows)
    # ---- summary: ESS of ADAPT and of the fixed rules, regret, no-harm
    sm = []
    if len(cells):
        e = cells[cells.metric == "ESS_RATIO"]
        key = ["level", "benchmark", "split", "S", "k"]
        pv = e.pivot_table(index=key, columns="method", values="value")
        lo = e.pivot_table(index=key, columns="method", values="ci_lo")
        hi = e.pivot_table(index=key, columns="method", values="ci_hi")
        for idx, r in pv.iterrows():
            if any(c not in r or not np.isfinite(r[c]) for c in (ANAME,) + CANDS):
                continue
            level, bench, sp, S, k = idx
            fixed = {c: float(r[c]) for c in CANDS}
            bestc = max(fixed, key=lambda c: fixed[c])
            f = 0.03 if level == "group" else 0.08
            crow = ch[(ch.level == level) & (ch.benchmark_or_group == bench) & (ch.split == sp) & (ch.S.astype(str) == str(S)) & (ch.k == k)]
            row = dict(level=level, benchmark_or_group=bench, split=sp, S=S, k=k,
                       rule=ANAME, ess_ADAPT=float(r[ANAME]), ess_ADAPT_lo=float(lo.loc[idx, ANAME]), ess_ADAPT_hi=float(hi.loc[idx, ANAME]),
                       **{f"ess_{c}": fixed[c] for c in CANDS}, best_fixed=bestc,
                       regret_ADAPT=float(r[ANAME]) / fixed[bestc], **{f"regret_{c}": fixed[c] / fixed[bestc] for c in CANDS},
                       noharm_floor=f, noharm_point_below_1=int(r[ANAME] < 1), noharm_fails_floor=int(r[ANAME] < 1 - f))
            if len(crow):
                for c in [f"share_{c}" for c in CANDS] + ["agreement"]:
                    row[c] = float(crow.iloc[0][c])
            sm.append(row)
    sm = pd.DataFrame(sm)
    ver = []
    if len(sm):
        gs = sm[sm.level == "group"]
        for g in sorted(gs.benchmark_or_group.unique()):
            d = gs[(gs.benchmark_or_group == g) & (gs.split == "interp")]
            ref = d[((d.S.astype(str) == "all") & (d.k == 50)) | ((d.S.astype(str).isin(["10", "30"])) & (d.k == 50))]
            reg_ok = bool((ref.regret_ADAPT >= 0.9).all()) if len(ref) else False
            fixed_below = bool(((ref[[f"regret_{c}" for c in CANDS]] < 0.9).any(axis=1)).any()) if len(ref) else False
            nh = d[d.noharm_fails_floor == 1]
            ver.append(dict(rule=ANAME, group=g, cells_ref=len(ref), regret_min_ADAPT=float(ref.regret_ADAPT.min()) if len(ref) else np.nan,
                            regret_ok=int(reg_ok), some_fixed_rule_below_0p9=int(fixed_below),
                            verdict=("useful" if reg_ok and fixed_below else ("unnecessary (a fixed rule suffices)" if reg_ok else "fails regret")),
                            noharm_cells=len(d), noharm_point_below_1=int(d.noharm_point_below_1.sum()),
                            noharm_fail_cells=len(nh), noharm_fail_list="; ".join(f"S={r.S},k={r.k}:{r.ess_ADAPT:.3f}" for r in nh.itertuples()),
                            agreement_headline_k50=float(d[(d.S.astype(str) == "all") & (d.k == 50)].agreement.mean())
                            if "agreement" in d else np.nan))
    nh = []
    if len(sm):
        d = sm[sm.split == "interp"]
        for (lvl, g), dd in d.assign(grp=d.benchmark_or_group.map(lambda x: data.GROUP.get(x, x))).groupby(["level", "grp"]):
            for k, d2 in list(dd.groupby("k")) + [("all", dd)]:
                f = d2.noharm_floor.iloc[0]
                bad = d2[d2.noharm_fails_floor == 1]
                nh.append(dict(level=lvl, group=g, k=k, floor_f=f, n_cells=len(d2), n_point_below_1=int(d2.noharm_point_below_1.sum()),
                               share_point_below_1=float(d2.noharm_point_below_1.mean()), n_fail_floor=len(bad),
                               min_ess_ratio=float(d2.ess_ADAPT.min()),
                               failing_cells="; ".join(f"{r.benchmark_or_group} S={r.S} k={r.k}: {r.ess_ADAPT:.3f}" for r in bad.itertuples())))
    return cells, con, ch, sm, pd.DataFrame(ver), pd.DataFrame(nh)


# ------------------------------------------------------------------------------------------------ random vs blocked: KNN_ADJ
def run_rvb(a, groups, inv):
    rows = []
    for g, bl in groups.items():
        bl2 = [b for b in bl if (b, "interp", "all") in inv and (b, "interp_random", "all") in inv]
        if not bl2:
            continue
        cl = {(b, sp): A.Cells(b, sp, "all", raw=a.raw) for b in bl2 for sp in ("interp", "interp_random")}
        fu = sorted({f for c in cl.values() for f in c.fams()})
        fi = {f: i for i, f in enumerate(fu)}
        C = A.fam_counts(fu, a.B_rvb, seed=sd(g, "rvb", "all"))
        st = {key: AG.bench_stats(c, ["KNN_ADJ"], [10, 50], C, fi, full_rank_ks=(50,))[0] for key, c in cl.items()}
        for k in (10, 50):
            for met in ("MAE", "TAU", "LOGESS"):
                per = {}
                for b in bl2:
                    dr, db = st[(b, "interp_random")].get(("KNN_ADJ", k)), st[(b, "interp")].get(("KNN_ADJ", k))
                    if dr is None or db is None or mv(dr, met) is None or mv(db, met) is None:
                        continue
                    per[b] = mv(dr, met) - mv(db, met)
                    lo, hi = ci(per[b])
                    rows.append(dict(level="benchmark", benchmark_or_group=b, group=g, split="interp_random_minus_interp", S="all", k=k,
                                     contrast="R_KNN_ADJ_random_minus_blocked", metric=met, diff=float(per[b][0]), ci_lo=lo, ci_hi=hi,
                                     p_raw=pval(per[b]), n_families=len(fu), n_boot=len(per[b]) - 1, exploratory=1))
                if len(per) == len(bl2) and per:
                    d = np.mean([per[b] for b in bl2], 0)
                    lo, hi = ci(d)
                    rows.append(dict(level="group", benchmark_or_group=g, group=g, split="interp_random_minus_interp", S="all", k=k,
                                     contrast="R_KNN_ADJ_random_minus_blocked", metric=met, diff=float(d[0]), ci_lo=lo, ci_hi=hi,
                                     p_raw=pval(d), n_families=len(fu), n_boot=len(d) - 1, exploratory=1))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------ B2 at the two fixed cells
def run_b2(a, groups, inv):
    rows = []
    for g, bl in groups.items():
        for S in ("all", "10"):
            bl2 = [b for b in bl if (b, "interp", S) in inv]
            if not bl2:
                continue
            cells = {b: A.Cells(b, "interp", S, raw=a.raw) for b in bl2}
            fu = sorted({f for c in cells.values() for f in c.fams()})
            fi = {f: i for i, f in enumerate(fu)}
            C = A.fam_counts(fu, a.B_b2, seed=sd(g, "interp", S, "b2"))
            sg = {b: AG.bench_stats(c, ["SADE", "BESTK", "SRS_CAL_ISO", "SRS"], [50], C, fi, brank=a.B_b2, full_rank_ks=(50,))[0] for b, c in cells.items()}
            for cn, (mA, mB, mets) in {"X1_SADE_vs_BESTK": ("SADE", "BESTK", ("MAE", "TAU", "LOGESS")),
                                       "X3_BESTK_vs_SRSCAL": ("BESTK", "SRS_CAL_ISO", ("TAU",)),
                                       "X12_SADE_vs_SRSCAL": ("SADE", "SRS_CAL_ISO", ("TAU",))}.items():
                for met in mets:
                    per = []
                    for b in bl2:
                        dA, dB = sg[b].get((mA, 50)), sg[b].get((mB, 50))
                        if dA is None or dB is None or mv(dA, met) is None or mv(dB, met) is None:
                            break
                        per.append(mv(dA, met) - mv(dB, met))
                    if len(per) != len(bl2):
                        continue
                    d = np.mean(per, 0)
                    lo, hi = ci(d)
                    rows.append(dict(group=g, split="interp", S=S, k=50, contrast=cn, metric=met, diff=float(d[0]), ci_lo=lo, ci_hi=hi,
                                     p_raw=pval(d), n_families=len(fu), n_benchmarks=len(bl2), n_boot=len(d) - 1, exploratory=1))
    df = pd.DataFrame(rows)
    if len(df):
        m = (df.contrast == "X1_SADE_vs_BESTK") & df.metric.isin(["MAE", "TAU"])
        df["p_holm_b2"] = np.nan
        df.loc[m, "p_holm_b2"] = AG.holm(df.loc[m, "p_raw"].values)
        df["holm_family"] = np.where(m, "B2: 2 cells x 3 groups x 2 metrics (MAE, tau-b)", "")
        t = df.contrast.isin(["X3_BESTK_vs_SRSCAL", "X12_SADE_vs_SRSCAL"])
        df["ranking_rule_met"] = np.where(t, ((df.ci_lo > 0) & (df["diff"] >= 0.05)).astype(int), np.nan)
    return df


# ------------------------------------------------------------------------------------------------ H-regime
HMETH = ("BESTK", "SADE", "SRS_DIFF")


def run_hreg(a, groups, inv):
    rows, tests = [], []
    for g, bl in groups.items():
        cellsd = {}
        for b in bl:
            for sp in SEQ:
                for S in SLEV + ("58",):
                    if S == "58":
                        if sp == "interp" and glob.glob(os.path.join(a.raw_s58, b, "interp_S58_p*.npz")):
                            cellsd[(b, sp, S)] = A.Cells(b, sp, S, raw=a.raw_s58)
                    elif (b, sp, S) in inv:
                        cellsd[(b, sp, S)] = A.Cells(b, sp, S, raw=a.raw)
        if not cellsd:
            continue
        fu_g = sorted({f for c in cellsd.values() for f in c.fams()})
        Cg = A.fam_counts(fu_g, a.B_h, seed=sd(g, "hreg"))
        arr = {}   # (level, name, sp, S, k, m) -> log ESS-ratio replicates ; S_eff
        Seff = {}
        for (b, sp, S), cl in cellsd.items():
            fu_b = sorted({f for (bb, _, _), c in cellsd.items() if bb == b for f in c.fams()})
            Cb = A.fam_counts(fu_b, a.B_h, seed=sd(b, "hreg"))
            for lvl, fu, C, name in (("benchmark", fu_b, Cb, b), ("group", fu_g, Cg, None)):
                fi = {f: i for i, f in enumerate(fu)}
                W = A.weights_for(cl, fi, C)
                for k in cl.ks():
                    for m in HMETH:
                        if f"{m}__k{k}" not in cl.parts[0]["z"]:
                            continue
                        e = A.pooled_error_metrics(cl, m, k, W)
                        la = np.log(np.minimum(e["ESS_RATIO"], cl.N / k))
                        arr[(lvl, name if lvl == "benchmark" else (g, b), sp, S, k, m)] = la
            Seff[(b, sp, S)] = float(np.mean([p["meta"]["n_src"] for p in cl.parts]))
        # benchmark rows
        for (lvl, name, sp, S, k, m), la in sorted(arr.items(), key=lambda x: str(x[0])):
            if lvl == "benchmark":
                se = Seff[(name, sp, S)]
                lo, hi = ci(la)
                rows.append(dict(level="benchmark", benchmark_or_group=name, group=g, split=sp, S=S, S_eff=se, k=k, S_over_k=se / k, method=m,
                                 log_ess_ratio=float(la[0]), ci_lo=lo, ci_hi=hi, ess_ratio=float(np.exp(la[0])), n_boot=len(la) - 1))
        # group rows: geometric mean over the group's benchmarks that have the cell
        def garr(sp, S, k, m):
            ls = [arr.get(("group", (g, b), sp, S, k, m)) for b in bl if (b, sp, S) in cellsd]
            ls = [x for x in ls if x is not None]
            if not ls or len(ls) != len([b for b in bl if (b, sp, S) in cellsd]):
                return None, None
            se = float(np.mean([Seff[(b, sp, S)] for b in bl if (b, sp, S) in cellsd]))
            return np.mean(ls, 0), se
        cellkeys = sorted({(sp, S, k) for (lvl, nm, sp, S, k, m) in arr if lvl == "group" and nm[0] == g})
        G = {}
        for sp, S, k in cellkeys:
            for m in HMETH:
                la, se = garr(sp, S, k, m)
                if la is None:
                    continue
                G[(sp, S, k, m)] = (la, se)
                lo, hi = ci(la)
                rows.append(dict(level="group", benchmark_or_group=g, group=g, split=sp, S=S, S_eff=se, k=k, S_over_k=se / k, method=m,
                                 log_ess_ratio=float(la[0]), ci_lo=lo, ci_hi=hi, ess_ratio=float(np.exp(la[0])), n_boot=len(la) - 1))

        def test_rows(level, name, getter):
            keys = sorted({(sp, S, k, m) for (sp, S, k, m) in getter.keys()})
            for m in HMETH:
                # 1. collapse: interp pairs with S/k within a factor 1.5, different S
                ik = [(S, k) for (sp, S, k, mm) in keys if sp == "interp" and mm == m]
                for i, (S1, k1) in enumerate(ik):
                    for (S2, k2) in ik[i + 1:]:
                        if S1 == S2:
                            continue
                        l1, s1 = getter[("interp", S1, k1, m)]
                        l2, s2 = getter[("interp", S2, k2, m)]
                        r = (s1 / k1) / (s2 / k2)
                        if not (1 / 1.5 <= r <= 1.5):
                            continue
                        d = l1 - l2
                        lo, hi = ci(d)
                        if lo >= -0.05 and hi <= 0.05:
                            v = "collapses"
                        elif lo < 0 < hi:
                            v = "not distinguishable"
                        else:
                            v = "differs"
                        tests.append(dict(test="collapse_S_over_k", level=level, benchmark_or_group=name, group=g, method=m,
                                          cell_A=f"S={S1},k={k1}", cell_B=f"S={S2},k={k2}", S_over_k_A=s1 / k1, S_over_k_B=s2 / k2, diff=float(d[0]),
                                          ci_lo=lo, ci_hi=hi, half_width=(hi - lo) / 2, verdict=v, n_boot=len(d) - 1))
                # 2. non-decreasing in S at fixed k: adjacent S levels by S_eff
                for k in sorted({k for (sp, S, kk, mm) in keys if sp == "interp" and mm == m for k in (kk,)}):
                    lv = sorted([(getter[("interp", S, k, m)][1], S) for (sp, S, kk, mm) in keys if sp == "interp" and kk == k and mm == m])
                    for (sa, Sa), (sb, Sb) in zip(lv[:-1], lv[1:]):
                        d = getter[("interp", Sb, k, m)][0] - getter[("interp", Sa, k, m)][0]
                        lo, hi = ci(d)
                        tests.append(dict(test="nondecreasing_in_S", level=level, benchmark_or_group=name, group=g, method=m,
                                          cell_A=f"S={Sa},k={k}", cell_B=f"S={Sb},k={k}", S_over_k_A=sa / k, S_over_k_B=sb / k, diff=float(d[0]),
                                          ci_lo=lo, ci_hi=hi, half_width=(hi - lo) / 2, verdict=("falsified (CI below 0)" if hi < 0 else "ok"),
                                          n_boot=len(d) - 1))
                # 3. extrapolation below interpolation (same S, k)
                for (sp, S, k, mm) in keys:
                    if sp == "extrap" and mm == m and ("interp", S, k, m) in getter:
                        d = getter[("extrap", S, k, m)][0] - getter[("interp", S, k, m)][0]
                        lo, hi = ci(d)
                        tests.append(dict(test="extrap_below_interp", level=level, benchmark_or_group=name, group=g, method=m,
                                          cell_A=f"extrap S={S},k={k}", cell_B=f"interp S={S},k={k}", S_over_k_A=getter[(sp, S, k, m)][1] / k,
                                          S_over_k_B=getter[("interp", S, k, m)][1] / k, diff=float(d[0]), ci_lo=lo, ci_hi=hi,
                                          half_width=(hi - lo) / 2, verdict=("ok (CI below 0)" if hi < 0 else "not below"), n_boot=len(d) - 1))

        test_rows("group", g, G)
        for b in bl:
            Gb = {}
            for (lvl, nm, sp, S, k, m), la in arr.items():
                if lvl == "benchmark" and nm == b:
                    Gb[(sp, S, k, m)] = (la, Seff[(b, sp, S)])
            if Gb:
                test_rows("benchmark", b, Gb)
    return pd.DataFrame(rows), pd.DataFrame(tests)


# ------------------------------------------------------------------------------------------------ extrapolation vs interpolation, same distance bin
def run_distbin(a, groups, inv):
    """BESTK / SADE / SRS_DIFF log ESS ratio in the same accuracy-gap bin (target accuracy minus median source accuracy) on
    the extrapolation and the family-blocked interpolation split at S = all; CI of (extrap - interp) by the family bootstrap."""
    rows = []
    edges = list(zip(AG.DIST_EDGES[:-1], AG.DIST_EDGES[1:]))
    for g, bl in groups.items():
        bl2 = [b for b in bl if (b, "interp", "all") in inv and (b, "extrap", "all") in inv]
        if not bl2:
            continue
        cl = {(b, sp): A.Cells(b, sp, "all", raw=a.raw) for b in bl2 for sp in SEQ}
        fu = sorted({f for c in cl.values() for f in c.fams()})
        fi = {f: i for i, f in enumerate(fu)}
        C = A.fam_counts(fu, a.B_h, seed=sd(g, "distbin"))
        ds = {}
        for b in bl2:
            accs = data.load(b)["X"].mean(1)
            for sp in SEQ:
                st = AG.dist_stats(cl[(b, sp)], accs, C, fi)
                ds[(b, sp)] = {kk: v for kk, v in st.items() if kk[1] in HMETH}
        ks = sorted({kk[0] for v in ds.values() for kk in v})
        for k in ks:
            for m in HMETH:
                for lo_e, hi_e in edges:
                    per = {}
                    for b in bl2:
                        e, i = ds[(b, "extrap")].get((k, m, lo_e, hi_e)), ds[(b, "interp")].get((k, m, lo_e, hi_e))
                        if e is None or i is None or e[0] < 10 or i[0] < 10:
                            continue
                        per[b] = (np.log(e[2]) - np.log(i[2]), e[0], i[0])
                    for b, (d, ne, ni) in per.items():
                        lo, hi = ci(d)
                        rows.append(dict(level="benchmark", benchmark_or_group=b, group=g, k=k, method=m, bin_lo=lo_e, bin_hi=hi_e,
                                         n_targets_extrap=ne, n_targets_interp=ni, diff_log_ess=float(d[0]), ci_lo=lo, ci_hi=hi,
                                         verdict=("extrap below interp (CI<0)" if hi < 0 else "not below"), n_boot=len(d) - 1))
                    if per and len(per) == len(bl2):
                        d = np.mean([v[0] for v in per.values()], 0)
                        lo, hi = ci(d)
                        rows.append(dict(level="group", benchmark_or_group=g, group=g, k=k, method=m, bin_lo=lo_e, bin_hi=hi_e,
                                         n_targets_extrap=sum(v[1] for v in per.values()), n_targets_interp=sum(v[2] for v in per.values()),
                                         diff_log_ess=float(d[0]), ci_lo=lo, ci_hi=hi,
                                         verdict=("extrap below interp (CI<0)" if hi < 0 else "not below"), n_boot=len(d) - 1))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------ sibling split
def run_sibling(a, groups, inv):
    rows = []
    METH = ("SRS", "SRS_CAL_ISO", "SADE", "BESTK", "KNN_ADJ", "KNN_PLAIN")
    for g, bl in groups.items():
        bl2 = [b for b in bl if (b, "interp_random", "all") in inv]
        cells = {b: A.Cells(b, "interp_random", "all", raw=a.raw) for b in bl2}
        if not cells:
            continue
        fu = sorted({f for c in cells.values() for f in c.fams()})
        fi = {f: i for i, f in enumerate(fu)}
        C = A.fam_counts(fu, a.B, seed=sd(g, "sibling"))
        sib = {}
        for b, cl in cells.items():
            sib[b] = [np.isin(p["z"]["fam_t"], np.unique(p["z"]["fam_s"])) for p in cl.parts]
            share = float(np.mean([s.mean() for s in sib[b]]))
            nt = int(sum(len(s) for s in sib[b]))
            rows.append(dict(level="benchmark", benchmark_or_group=b, group=g, k=np.nan, method="", sibling="all", metric="SHARE_WITH_SIBLING",
                             value=share, ci_lo=np.nan, ci_hi=np.nan, n_targets=nt, n_boot=0))
        per = {}
        for b, cl in cells.items():
            W = A.weights_for(cl, fi, C)
            for k in (10, 50):
                for m in METH:
                    if f"{m}__k{k}" not in cl.parts[0]["z"]:
                        continue
                    res = {}
                    for lab, flag in (("with_sibling", True), ("no_sibling", False)):
                        msk = [(s == flag) for s in sib[b]]
                        ntg = int(sum(x.sum() for x in msk))
                        if ntg < 10:
                            continue
                        Wm = [w * x[:, None] for w, x in zip(W, msk)]
                        e = A.pooled_error_metrics(cl, m, k, Wm)
                        ess = np.minimum(e["ESS_RATIO"], cl.N / k)
                        W5 = [w * x[:, None] * (x.sum() >= 5) for w, x in zip(W, msk)]
                        r = A.rank_metrics(cl, m, k, W5, min_T=10, acc_metrics=False) if m != "SRC_MEAN" else None
                        tau = r["TAU"] if r is not None else None
                        res[lab] = (ess, tau, ntg)
                    for lab, (ess, tau, ntg) in res.items():
                        lo, hi = ci(ess)
                        rows.append(dict(level="benchmark", benchmark_or_group=b, group=g, k=k, method=m, sibling=lab, metric="ESS_RATIO",
                                         value=float(ess[0]), ci_lo=lo, ci_hi=hi, n_targets=ntg, n_boot=len(ess) - 1))
                        if tau is not None and np.isfinite(tau[0]):
                            lo, hi = ci(tau)
                            rows.append(dict(level="benchmark", benchmark_or_group=b, group=g, k=k, method=m, sibling=lab, metric="TAU",
                                             value=float(tau[0]), ci_lo=lo, ci_hi=hi, n_targets=ntg, n_boot=len(tau) - 1))
                    if len(res) == 2:
                        per[(b, k, m)] = res
                        d = np.log(res["with_sibling"][0]) - np.log(res["no_sibling"][0])
                        lo, hi = ci(d)
                        rows.append(dict(level="benchmark", benchmark_or_group=b, group=g, k=k, method=m, sibling="with_minus_no", metric="LOGESS",
                                         value=float(d[0]), ci_lo=lo, ci_hi=hi, n_targets=res["with_sibling"][2] + res["no_sibling"][2],
                                         n_boot=len(d) - 1))
                        t1, t0 = res["with_sibling"][1], res["no_sibling"][1]
                        if t1 is not None and t0 is not None and np.isfinite(t1[0]) and np.isfinite(t0[0]):
                            d = t1 - t0
                            lo, hi = ci(d)
                            rows.append(dict(level="benchmark", benchmark_or_group=b, group=g, k=k, method=m, sibling="with_minus_no", metric="TAU",
                                             value=float(d[0]), ci_lo=lo, ci_hi=hi, n_targets=res["with_sibling"][2] + res["no_sibling"][2],
                                             n_boot=len(d) - 1))
        # group level over the benchmarks where both subsets exist
        for k in (10, 50):
            for m in METH:
                bs = [b for b in cells if (b, k, m) in per]
                if not bs:
                    continue
                shares = np.mean([np.mean([s.mean() for s in sib[b]]) for b in bs])
                nts = {lab: int(sum(per[(b, k, m)][lab][2] for b in bs)) for lab in ("with_sibling", "no_sibling")}
                for lab in ("with_sibling", "no_sibling"):
                    ess = np.exp(np.mean([np.log(per[(b, k, m)][lab][0]) for b in bs], 0))
                    lo, hi = ci(ess)
                    rows.append(dict(level="group", benchmark_or_group=g, group=g, k=k, method=m, sibling=lab, metric="ESS_RATIO",
                                     value=float(ess[0]), ci_lo=lo, ci_hi=hi, n_targets=nts[lab], n_boot=len(ess) - 1, n_benchmarks=len(bs),
                                     share_with_sibling=float(shares)))
                    ts = [per[(b, k, m)][lab][1] for b in bs]
                    if all(t is not None and np.isfinite(t[0]) for t in ts):
                        tau = np.mean(ts, 0)
                        lo, hi = ci(tau)
                        rows.append(dict(level="group", benchmark_or_group=g, group=g, k=k, method=m, sibling=lab, metric="TAU",
                                         value=float(tau[0]), ci_lo=lo, ci_hi=hi, n_targets=nts[lab], n_boot=len(tau) - 1,
                                         n_benchmarks=len(bs), share_with_sibling=float(shares)))
                d = np.mean([np.log(per[(b, k, m)]["with_sibling"][0]) - np.log(per[(b, k, m)]["no_sibling"][0]) for b in bs], 0)
                lo, hi = ci(d)
                rows.append(dict(level="group", benchmark_or_group=g, group=g, k=k, method=m, sibling="with_minus_no", metric="LOGESS",
                                 value=float(d[0]), ci_lo=lo, ci_hi=hi, n_targets=sum(nts.values()), n_boot=len(d) - 1, n_benchmarks=len(bs),
                                 share_with_sibling=float(shares)))
                ts = [(per[(b, k, m)]["with_sibling"][1], per[(b, k, m)]["no_sibling"][1]) for b in bs]
                if all(x is not None and y is not None and np.isfinite(x[0]) and np.isfinite(y[0]) for x, y in ts):
                    d = np.mean([x - y for x, y in ts], 0)
                    lo, hi = ci(d)
                    rows.append(dict(level="group", benchmark_or_group=g, group=g, k=k, method=m, sibling="with_minus_no", metric="TAU",
                                     value=float(d[0]), ci_lo=lo, ci_hi=hi, n_targets=sum(nts.values()), n_boot=len(d) - 1, n_benchmarks=len(bs),
                                     share_with_sibling=float(shares)))
        rows.append(dict(level="group", benchmark_or_group=g, group=g, k=np.nan, method="", sibling="all", metric="SHARE_WITH_SIBLING",
                         value=float(np.mean([np.mean([s.mean() for s in sib[b]]) for b in cells])), ci_lo=np.nan, ci_hi=np.nan,
                         n_targets=int(sum(len(s) for b in cells for s in sib[b])), n_boot=0, n_benchmarks=len(cells)))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=A.RAW)
    ap.add_argument("--adapt", default="/hutian/results_adapt")
    ap.add_argument("--raw_s58", default="/hutian/results_s58", help="interp S=58 cells (SRS, SRS_DIFF, SADE, BESTK, SRS_CAL_ISO only), for the H-regime matched-S/k test")
    ap.add_argument("--out", default="results/tidy")
    ap.add_argument("--B", type=int, default=300)
    ap.add_argument("--B_head", type=int, default=2000)
    ap.add_argument("--B_rvb", type=int, default=1000)
    ap.add_argument("--B_b2", type=int, default=2000)
    ap.add_argument("--B_h", type=int, default=1000)
    ap.add_argument("--benches", nargs="*", default=data.ALL)
    ap.add_argument("--only", default="adapt,rvb,b2,hreg,sibling")
    ap.add_argument("--cands", default="SRS_DIFF,SADE,BESTK", help="candidates of the choice rule, in tie order")
    ap.add_argument("--aname", default="ADAPT", help="method name of the rule in the output (ADAPT4 for the four-candidate rule)")
    ap.add_argument("--prefix", default="adapt", help="file prefix of the choice-rule outputs")
    a = ap.parse_args()
    global CANDS, ANAME
    CANDS, ANAME = tuple(a.cands.split(",")), a.aname
    only = set(a.only.split(","))
    os.makedirs(a.out, exist_ok=True)
    inv = {}
    for b in a.benches:
        for f in glob.glob(os.path.join(a.raw, b, "*_p*.npz")):
            base = os.path.basename(f)
            if base.endswith(".tmp.npz"):
                continue
            sp, S = base.rsplit("_p", 1)[0].split("_S")
            inv.setdefault((b, sp, S), []).append(f)
    groups = {}
    for b in a.benches:
        groups.setdefault(data.GROUP[b], []).append(b)

    def save(df, name):
        if len(df):
            df.insert(0, "status", "final")
            df.to_csv(os.path.join(a.out, name + ".csv"), index=False)
        print(name, len(df), flush=True)

    con_parts = []
    if "adapt" in only:
        cells, con, ch, sm, ver, nh = run_adapt(a, groups, inv, a.out)
        pf = a.prefix
        save(cells, f"{pf}_cells"); save(ch, f"{pf}_choice"); save(sm, f"{pf}_summary"); save(ver, f"{pf}_verdict"); save(nh, f"{pf}_noharm")
        if ANAME == "ADAPT":
            con_parts.append(con)
        else:
            save(con, f"{pf}_contrasts")
    if "rvb" in only:
        con_parts.append(run_rvb(a, groups, inv))
    if con_parts and "adapt" in only or "rvb" in only:
        save(pd.concat([c for c in con_parts if len(c)], ignore_index=True), "contrasts_x2")
    if "b2" in only:
        save(run_b2(a, groups, inv), "b2_holm")
    if "hreg" in only:
        h, t = run_hreg(a, groups, inv)
        save(h, "hregime"); save(t, "hregime_tests")
        save(run_distbin(a, groups, inv), "hregime_distbin")
    if "sibling" in only:
        save(run_sibling(a, groups, inv), "sibling_split")


if __name__ == "__main__":
    main()
