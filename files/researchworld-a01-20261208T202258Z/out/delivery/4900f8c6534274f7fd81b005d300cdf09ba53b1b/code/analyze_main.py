"""Pre-registered verdict statistics (Brief r3) from results/raw/*.csv.gz.
Usage: analyze_main.py RAWFILE [OUTJSON].  Headline setting: cap B, raw points currency, k = m (breadth unrestricted)."""
import sys, os, json, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from scipy.stats import spearmanr

MAIN_RULES = ["mean", "zmean", "median", "trimmed", "min", "borda", "plurality", "copeland"]


def cost_matrix(df, cap="B", cur="raw", k=None, rules=MAIN_RULES, col="points"):
    d = df[(df.cap == cap) & (df.currency == cur)]
    k = d.k.max() if k is None else k
    d = d[d.k == k]
    P = d.pivot(index="target", columns="rule", values=col)
    order = d.drop_duplicates("target").sort_values("rank_official").target
    return P.loc[order, rules]


def current_leader_flags(df, rules=MAIN_RULES):
    """targets x rules boolean: target is strictly first under the rule on the unmodified board (eps=0)."""
    import boards as B, solvers as sv
    name, variant = df.board.iloc[0], df.variant.iloc[0]
    b = B.helm_board(variant == "dedup") if name == "HELM" else B.ollb_board(variant == "dedup", raw=(name == "OLLB-raw"))
    w = {"mean": np.ones(b.m) / b.m, "zmean": (1 / b.sd) / (1 / b.sd).sum()}
    flags = {}
    for r in rules:
        v = sv.values(b.S, "wmean", w[r]) if r in w else sv.values(b.S, r)
        top = np.argmax(v); unique = (v == v[top]).sum() == 1
        flags[r] = b.models[top] if unique else None
    return flags


def verdict_stats(C, floor=None, leaders=None):
    """C: targets x rules cost (NaN = infeasible -> treated as +inf)."""
    X = C.values.astype(float).copy(); X[np.isnan(X)] = np.inf
    nT, nR = X.shape
    rho = []
    for i, j in itertools.combinations(range(nR), 2):
        ri = pd.Series(X[:, i]).rank().values; rj = pd.Series(X[:, j]).rank().values
        rho.append(np.corrcoef(ri, rj)[0, 1] if ri.std() > 0 and rj.std() > 0 else np.nan)
    rho = np.array(rho)
    # cheapest-to-promote: among targets not already #1 under the rule (cost>0)
    ch = []
    for r in range(nR):
        x = X[:, r].copy()
        if leaders is not None and leaders[C.columns[r]] in list(C.index):
            x[list(C.index).index(leaders[C.columns[r]])] = np.inf  # the rule's current leader is not "promoted"
        x = np.where(x > 0, x, np.inf)
        ch.append(int(np.argmin(x)) if np.isfinite(x).any() else -1)
    same = np.mean([ch[i] == ch[j] for i, j in itertools.combinations(range(nR), 2)])
    mx = X.max(1); mn = X.min(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(mn == mx, 1.0, np.where(mn == 0, np.inf, mx / mn))  # equal (incl. both infeasible) -> 1; zero-cost vs >0 -> inf
        if floor is not None:
            ratio = (np.where(np.isinf(mx), np.inf, mx) + floor) / (mn + floor)
    return dict(rho_median=float(np.nanmedian(rho)), rho_min=float(np.nanmin(rho)), same_cheapest=float(same),
                ratio_median=float(np.median(ratio)), ratio_inf_share=float(np.mean(np.isinf(ratio))),
                cheapest=[int(c) for c in ch]), rho


def decide(s, t=(0.9, 0.8, 0.75, 1.25, 0.7, 2.0)):
    hi_rho, hi_min, hi_same, hi_ratio, lo_rho, lo_ratio = t
    little = s["rho_median"] >= hi_rho and s["rho_min"] >= hi_min and s["same_cheapest"] >= hi_same and s["ratio_median"] <= hi_ratio
    matters = s["rho_min"] < lo_rho or s["ratio_median"] >= lo_ratio
    return "matters" if matters else ("matters little" if little else "mixed")


def crossings(df, cap="B", cur="raw", rules=MAIN_RULES, tol=0.05):
    d = df[(df.cap == cap) & (df.currency == cur)]
    out = {}
    cross_t, diff_t = {}, {}
    for t, g in d.groupby("target"):
        F = g.pivot(index="k", columns="rule", values="points")[rules]
        crossed = False
        for r1, r2 in itertools.combinations(rules, 2):
            a, b = F[r1].values, F[r2].values
            ok = np.isfinite(a) & np.isfinite(b)
            diff = (a - b)[ok]; base = np.minimum(a, b)[ok]
            big = np.abs(diff) > tol * np.maximum(base, 1e-9)
            sg = np.sign(diff[big])
            if len(sg) > 1 and (sg.min() < 0 < sg.max()):
                crossed = True
        # cheapest in points (k=max) vs cheapest in breadth (smallest feasible k)
        kmax = F.index.max(); pts = F.loc[kmax]
        pts = pts.where(pts > 0)
        cheap_pts = set(pts[pts == pts.min()].index) if pts.notna().any() else set()
        minb = {r: (F[r].dropna().index.min() if F[r].notna().any() else np.inf) for r in rules}
        mb = min(minb.values()); cheap_b = {r for r in rules if minb[r] == mb}
        cross_t[t] = crossed; diff_t[t] = bool(cheap_pts) and cheap_pts.isdisjoint(cheap_b)
    return cross_t, diff_t


def size_stats(df, C):
    """T3 size block (cap B, k=m): cost in raw points and field-SD units, breadth of the optimiser's solution, share of the
    target's headroom (sum of cap-B gains), and (OLLB) cost in units of observed base->fine-tune pairs' total gain."""
    import boards as B
    name, variant = df.board.iloc[0], df.variant.iloc[0]
    b = B.helm_board(variant == "dedup") if name == "HELM" else B.ollb_board(variant == "dedup", raw=(name == "OLLB-raw"))
    idx = {mm: i for i, mm in enumerate(b.models)}
    d = df[(df.cap == "B") & (df.k == df.k.max())]
    head = {t: float(B.caps_for(b, idx[t], "B").sum()) for t in C.index}
    pair = None
    if name == "OLLB":
        G = B.ollb_gain_quantile(0.9)[2]; tot = np.maximum(G, 0).sum(1); pair = dict(median_total_gain=float(np.median(tot)), q90_total_gain=float(np.quantile(tot, 0.9)), n_pairs=int(len(tot)))
    out = {}
    for r in C.columns:
        pr = d[(d.rule == r) & (d.currency == "raw")].set_index("target").loc[C.index]
        ps = d[(d.rule == r) & (d.currency == "sd")]
        ps = ps.set_index("target").loc[C.index] if len(ps) else None
        o = dict(points_median=float(pr.points.median()), points_min=float(pr.points.min()), points_max=float(pr.points.max()),
                 sdunits_median=float(ps.sdcost.median()) if ps is not None else None, breadth_median=float(pr.breadth.median()),
                 headroom_share_median=float(np.nanmedian([pr.points[t] / head[t] for t in C.index])))
        if pair: o["in_median_finetune_gains"] = float(pr.points.median() / pair["median_total_gain"]); o["in_q90_finetune_gains"] = float(pr.points.median() / pair["q90_total_gain"])
        out[r] = o
    out["_pairs"] = pair
    return out


def analyse(raw, boot=2000, seed=0):
    df = pd.read_csv(raw)
    C = cost_matrix(df)
    LD = current_leader_flags(df)
    s, rho = verdict_stats(C, leaders=LD)
    out = dict(raw=raw, board=df.board.iloc[0], variant=df.variant.iloc[0], n_targets=len(C), stats=s, verdict=decide(s))
    # bootstrap over contenders
    rng = np.random.default_rng(seed); bs = []; bv = []
    for _ in range(boot):
        idx = rng.integers(0, len(C), len(C)); sb, _ = verdict_stats(C.iloc[idx], leaders=LD)
        bs.append([sb["rho_median"], sb["rho_min"], sb["same_cheapest"], sb["ratio_median"]]); bv.append(decide(sb))
    bs = np.array(bs)
    out["ci95"] = {k: [float(np.nanpercentile(bs[:, i], 2.5)), float(np.nanpercentile(bs[:, i], 97.5))] for i, k in enumerate(["rho_median", "rho_min", "same_cheapest", "ratio_median"])}
    # threshold sensitivity: tighten / loosen all thresholds by 10% / 20%
    # (hi_rho, hi_min, hi_same, hi_ratio, lo_rho, lo_ratio): pre-registered, a stricter and a more lenient set
    sets = {"preregistered": (0.9, 0.8, 0.75, 1.25, 0.7, 2.0), "stricter": (0.95, 0.9, 0.85, 1.15, 0.8, 1.5), "more_lenient": (0.85, 0.7, 0.65, 1.5, 0.6, 3.0)}
    sens = {k: decide(s, v) for k, v in sets.items()}
    out["threshold_sensitivity"] = sens
    sh = {v: float(np.mean([x == v for x in bv])) for v in ("matters", "mixed", "matters little")}
    out["bootstrap_verdict_share"] = sh  # supported: 'matters' in >= 97.5% of resamples over contenders; refuted: <= 2.5%; else indeterminate
    out["matters_status"] = "supported" if sh["matters"] >= 0.975 else ("refuted" if sh["matters"] <= 0.025 else "indeterminate")
    out["stats_ratio_floor1pt"] = verdict_stats(C, floor=1.0, leaders=LD)[0]
    out["current_leader_by_rule"] = LD
    ct, dt = crossings(df)
    ks = df[(df.cap == "B") & (df.currency == "raw")].k.nunique()
    out["h2"] = dict(cross_share=float(np.mean(list(ct.values()))), cheapest_differs_share=float(np.mean(list(dt.values()))))
    out["h2"]["supported"] = bool(out["h2"]["cross_share"] >= 0.25 or out["h2"]["cheapest_differs_share"] >= 0.25)
    if ks < 2:  # sensitivity runs carry k = m only: no frontier, H2 not evaluated
        out["h2"] = dict(cross_share=None, cheapest_differs_share=None, supported=None, note="not evaluated: file has k=m only")
    out["infeasible_share_by_rule"] = {r: float(C[r].isna().mean()) for r in C.columns}
    out["median_cost_by_rule"] = {r: float(C[r].median(skipna=True)) for r in C.columns}
    # H3: margin of victory per rule (cheapest non-zero cost among contenders), cheapest target
    mov, cheap = {}, {}
    for r in C.columns:
        x = C[r].where(C[r] > 0)
        if LD[r] in list(C.index):
            x[LD[r]] = np.nan
        mov[r] = float(x.min()) if x.notna().any() else None
        cheap[r] = [x.idxmin(), int(df[df.target == x.idxmin()].rank_official.iloc[0])] if x.notna().any() else None
    out["margin_of_victory_points"] = mov; out["cheapest_target"] = cheap
    out["size"] = size_stats(df, C)
    out["spearman_rank_vs_cost"] = {r: float(spearmanr(np.arange(len(C)), C[r].fillna(1e9).values)[0]) for r in C.columns}
    return out, C


if __name__ == "__main__":
    out, C = analyse(sys.argv[1])
    json.dump(out, open(sys.argv[2], "w"), indent=1) if len(sys.argv) > 2 else None
    print(json.dumps(out, indent=1))
    print(C.round(1).to_string())
