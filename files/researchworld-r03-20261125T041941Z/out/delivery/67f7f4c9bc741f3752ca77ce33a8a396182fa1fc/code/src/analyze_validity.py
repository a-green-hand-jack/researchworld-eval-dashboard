"""Tab 2: per board x claim, does the claim hold / weaken / fail, under which condition.  The status is a rule applied to the result tables, fixed here
before the final tables were read; evidence_ref names the files and rows (k) used.  Splits judged: LOFO and temporal (LOMO only for C0).
K = the k values the rules look at (3, 5, 10; 2, 3, 4 on N = 6 boards).  "ci" = 95 % family-cluster paired bootstrap interval.
  C0 LOMO flatters:      rmse(LOFO or temporal) - rmse(LOMO) on common rows, methods Aout|fa and random|fa; holds = ci_lo > 0 at >= 2 of 3 K for every available
                         comparison; weakens = ci_lo > 0 at some k of some comparison; fails otherwise; untested = no LOMO run.
  C1 structure/plateau:  (a) min_r CV-rmse(r)/CV-rmse(0) <= 0.6 (holds), <= 0.85 (weakens); (b) skill(Aout|fa) gains < 0.05 from k=ceil(kmax/2) to kmax.
                         holds = a and b; weakens = one of them; fails = none.
  C2 selection matters:  judged on the common cells (target_confound.csv, rival = random, imp = fa: Aout and random scored on the cells both leave unobserved);
                         holds = common-cell CI above 0 (verdict 'holds') at all K; weakens = at some K; fails = at none (split by split, worst split decides).
                         The own-target gap (contrasts.csv C1_design_vs_random) is quoted next to it in the condition text but does not set the status.
  C3 factor model:       Aout|fa vs Aout|fa1 (ci_lo > 0 at >= 2 of 3 K) and no single imputer of {ridge, knn, kernel, softimpute} better than fa with ci_lo > 0 at any K.
                         holds = both; weakens = one; fails = neither.  (the ensemble `ens` contains fa, so it is reported but not a test.)
  C4 theory on real:     realised / predicted error (Aout|fa), pooled test rows, at K: holds = every ratio in [0.8, 1.25]; weakens = in [0.5, 2]; fails otherwise.
  C5 stopping:           split-conformal rule (alpha = 0.2, nominal 0.8): empirical coverage >= nominal - 0.05 for >= 75 % of tolerance levels with stop rate > 0:
                         holds = LOFO and temporal; weakens = one of them; fails = none.  Model-based rule coverage is reported in the condition text.
python3 src/analyze_validity.py        -> results/figtab/validity.csv
"""
import os, math
import numpy as np, pandas as pd

T, FT = "results/tables", "results/figtab"


def rd(n):
    p = f"{T}/{n}"
    return pd.read_csv(p) if os.path.exists(p) else None


con, gap, cv, fit, sk, tr = rd("contrasts.csv"), rd("protocol_gap.csv"), rd("structure_cv.csv"), rd("structure_fit.csv"), rd("skill.csv"), rd("theory_real.csv")
stop = rd("stopping_Aout_fa_a20.csv")
tc = rd("target_confound.csv")
con = con[con.tag == "z"]
sk = sk[sk.tag == "z"]
boards = sorted(set(sk.board))
ORD = {"holds": 0, "weakens": 1, "fails": 2}
rows = []


def Ks(b):
    ks = sorted(sk[sk.board == b].k.unique())
    return [3, 5, 10] if 10 in ks else [2, 3, 4]


def add(b, claim, status, cond, ref):
    rows.append(dict(board=b, claim=claim, status=status, condition=cond, evidence_ref=ref))


def worst(ss):
    return max(ss, key=lambda s: ORD[s])


for b in boards:
    K = Ks(b)
    # ---------------------------------------------------------------------------------------------------- C0
    g = gap[(gap.board == b) & gap.sel.isin(["Aout", "random"]) & (gap.imp == "fa") & gap.k.isin(K)] if gap is not None else None
    if g is None or len(g) == 0:
        add(b, "C0", "untested", "no LOMO run on this board", "protocol_gap.csv")
    else:
        sts, txt = [], []
        for (sb, sel), gg in g.groupby(["split_b", "sel"]):
            gg = gg[gg.split_a == "lomo"]
            if len(gg) == 0:
                continue
            npos = int((gg.rmse_lo > 0).sum())
            sts.append("holds" if npos >= 2 else "weakens" if npos >= 1 else "fails")
            txt.append(f"{sb}-lomo {sel}: " + ",".join(f"k{int(r.k)} {r.rmse_gap:+.3f}[{r.rmse_lo:+.3f},{r.rmse_hi:+.3f}]" for r in gg.sort_values("k").itertuples()))
        st = worst(sts) if sts else "untested"
        add(b, "C0", st, "RMSE_z gap vs LOMO: " + "; ".join(txt), "protocol_gap.csv (split_a=lomo, imp=fa)")
    # ---------------------------------------------------------------------------------------------------- C1
    c = cv[(cv.board == b) & (cv["transform"] == "z")].sort_values("rank")
    ratio = float(np.sqrt(c.cv_mse.min() / c.cv_mse.iloc[0]))
    sa = "holds" if ratio <= 0.6 else "weakens" if ratio <= 0.85 else "fails"
    sg = sk[(sk.board == b) & (sk.sel == "Aout") & (sk.imp == "fa") & (sk.split == "lofo")].sort_values("k")
    if len(sg):
        kmax = int(sg.k.max())
        kh = int(min(sg.k[sg.k >= math.ceil(kmax / 2)]))
        gain = float(sg.skill[sg.k == kmax].iloc[0] - sg.skill[sg.k == kh].iloc[0])
        sb_ = "holds" if gain < 0.05 else "fails"
        r_eff = float(fit[fit.board == b].r_eff.iloc[0])
        n = (sa == "holds") + (sb_ == "holds")
        add(b, "C1", "holds" if n == 2 else "weakens" if n == 1 else "fails",
            f"CV-RMSE ratio min/rank0 = {ratio:.2f} ({sa}); r_eff = {r_eff:.1f}; skill gain k={kh}->{kmax} = {gain:+.3f} ({sb_})", "structure_cv.csv; structure_fit.csv; skill.csv")
    # ---------------------------------------------------------------------------------------------------- C2, C3
    sts2, txt2, sts3, txt3 = [], [], [], []
    for sp in ("lofo", "temporal"):
        g = con[(con.board == b) & (con.split == sp)]
        d = g[(g.contrast == "C1_design_vs_random") & (g.a == "Aout|fa") & (g.b == "random|fa") & g.k.isin(K)].sort_values("k")
        cc = tc[(tc.board == b) & (tc.split == sp) & (tc.rival == "random") & (tc["imp"] == "fa") & tc.k.isin(K)].sort_values("k") if tc is not None else []
        if len(cc):
            npos = int((cc.verdict == "holds").sum())
            sts2.append("holds" if npos == len(K) else "weakens" if npos else "fails")
            own = {int(r.k): r for r in d.itertuples()}
            txt2.append(f"{sp}: " + ",".join(f"k{int(r.k)} common {r.common_d:+.3f}[{r.common_lo:+.3f},{r.common_hi:+.3f}] ({r.verdict}) / own {r.own_d:+.3f}" for r in cc.itertuples()))
        f1 = g[(g.contrast == "C2_fa_vs_fa1") & (g.a == "Aout|fa") & g.k.isin(K)].sort_values("k")
        oth = g[g.contrast.isin([f"C3_{i}_vs_fa" for i in ("ridge", "knn", "kernel", "softimpute")]) & g.k.isin(K)]
        if len(f1):
            ok1 = int((f1.lo > 0).sum()) >= 2
            worse = oth[oth.lo > 0]
            ok2 = len(worse) == 0
            sts3.append("holds" if ok1 and ok2 else "weakens" if ok1 or ok2 else "fails")
            txt3.append(f"{sp}: fa-fa1 " + ",".join(f"k{int(r.k)} {r.diff:+.3f}[{r.lo:+.3f},{r.hi:+.3f}]" for r in f1.itertuples())
                        + ("; better single imputers: " + ",".join(sorted({x.split('_')[1] for x in worse.contrast})) if not ok2 else "; no single imputer beats fa"))
    if sts2:
        add(b, "C2", worst(sts2), "Aout-random skill on common cells / own targets: " + "; ".join(txt2), "target_confound.csv (rival=random, imp=fa; common-cell verdict); own gap from contrasts.csv C1_design_vs_random")
    if sts3:
        add(b, "C3", worst(sts3), "; ".join(txt3), "contrasts.csv (C2_fa_vs_fa1, C3_*_vs_fa)")
    # ---------------------------------------------------------------------------------------------------- C4
    if tr is not None:
        g = tr[(tr.board == b) & (tr.sel == "Aout") & tr.k.isin(K)]
        if len(g):
            sts, txt = [], []
            for sp, gg in g.groupby("split"):
                r = gg.ratio.values
                sts.append("holds" if ((r >= 0.8) & (r <= 1.25)).all() else "weakens" if ((r >= 0.5) & (r <= 2)).all() else "fails")
                txt.append(f"{sp}: " + ",".join(f"k{int(x.k)} {x.ratio:.2f}" for x in gg.sort_values("k").itertuples()))
            add(b, "C4", worst(sts), "realised/predicted error " + "; ".join(txt), "theory_real.csv (Aout|fa)")
    # ---------------------------------------------------------------------------------------------------- C5
    if stop is not None and b in set(stop.board):
        sts, txt = [], []
        for sp in ("lofo", "temporal"):
            g = stop[(stop.board == b) & (stop.split == sp) & (stop.rule == "conformal") & (stop.stop_rate > 0)]
            m = stop[(stop.board == b) & (stop.split == sp) & (stop.rule == "model") & (stop.stop_rate > 0)]
            if len(g) == 0:
                continue
            frac = float((g.coverage >= 0.8 - 0.05).mean())
            sts.append("holds" if frac >= 0.75 else "fails")
            txt.append(f"{sp}: conformal coverage >= 0.75 at {100 * frac:.0f}% of tolerances (median {g.coverage.median():.2f}); model-based median coverage {m.coverage.median():.2f}")
        if sts:
            st = "holds" if all(s == "holds" for s in sts) else "weakens" if any(s == "holds" for s in sts) else "fails"
            add(b, "C5", st, "; ".join(txt), "stopping_Aout_fa_a20.csv")
d = pd.DataFrame(rows)
os.makedirs(FT, exist_ok=True)
d.to_csv(f"{FT}/validity.csv", index=False)
print(d[["board", "claim", "status"]].pivot(index="board", columns="claim", values="status").to_string())
