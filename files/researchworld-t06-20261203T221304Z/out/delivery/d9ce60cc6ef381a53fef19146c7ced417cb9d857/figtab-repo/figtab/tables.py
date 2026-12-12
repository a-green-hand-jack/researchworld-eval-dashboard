"""Tables 1-3 as booktabs LaTeX fragments in tables/. Inputs: datasets.csv, claims.csv, kstar.csv, hypotheses.csv."""
import os
import json
import numpy as np
import pandas as pd
from . import data

OUT = os.environ.get("FIGTAB_TABLES", "tables")


def esc(s):
    if "$" in str(s):      # contains maths: written in LaTeX by this module
        return str(s)
    return str(s).replace("_", r"\_").replace("%", r"\%").replace("&", r"\&")


def tex(df, cols, header, fmt, name):
    rows = [" & ".join(esc(fmt.get(c, str)(r[c])) if pd.notna(r[c]) else "--" for c in cols) + r" \\"
            for _, r in df.iterrows()]
    body = "{\\setlength{\\tabcolsep}{3pt}\\footnotesize\\begin{tabular}{" + "l" * len(cols) + "}\n\\toprule\n" + " & ".join(header) + " \\\\\n\\midrule\n" \
        + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}}\n"
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w") as f:
        f.write(body)
    return name


def table1():
    """Datasets (experiment-repo contract/datasets). NBA: one row for the 69 regular seasons, ranges over seasons."""
    d = data.contract("datasets", ["dataset", "design", "source", "N", "players", "tie_rate", "graph_density", "n_pair_claims",
                                   "n_claims_z_ge_2", "Neff_model_min", "Neff_model_median", "Neff_model_max", "rho_vote_median", "n_clusters"])
    rows = []
    for des, name in [("crowd", "Arena-55k (crowd)"), ("expert", "MT human (expert)"), ("llm_judge", "MT GPT-4 (LLM)")]:
        r = d[d.design == des].iloc[0]
        rows.append((name, r.source, f"{r.N:,.0f}", f"{r.players:.0f}", f"{r.tie_rate:.2f}", f"{r.graph_density:.2f}",
                     f"{r.n_claims_z_ge_2:.0f}/{r.n_pair_claims:.0f}", f"{r.Neff_model_median:.0f} [{r.Neff_model_min:.0f}--{r.Neff_model_max:.0f}]",
                     f"{r.rho_vote_median:.2f}", f"{r.n_clusters:,.0f}"))
    n = d[d.design == "sports"]
    nn = n.dropna(subset=["Neff_model_median"])
    src = n.source.iloc[0]
    rows.append(("NBA (sports)", f"{len(n)} regular seasons 1947--2015, {src}", f"{n.N.min():,.0f}--{n.N.max():,.0f}",
                 f"{n.players.min():.0f}--{n.players.max():.0f}", f"{n.tie_rate.max():.2f}", f"{n.graph_density.min():.2f}--{n.graph_density.max():.2f}",
                 f"{n.n_claims_z_ge_2.sum():.0f}/{n.n_pair_claims.sum():.0f}", f"{nn.Neff_model_min.min():.0f}--{nn.Neff_model_max.max():.0f}",
                 f"{nn.rho_vote_median.min():.2f}--{nn.rho_vote_median.max():.2f}", "--"))
    hdr = ["Dataset", "$N$", "Players", "Ties", "Density", "Claims", "$N_{\\mathrm{eff,m}}$", "$\\rho$"]
    cols = [0, 2, 3, 4, 5, 6, 7, 8]
    body = []
    for r in rows:
        body.append(" & ".join(esc(r[i]) for i in cols) + r" \\")
        body.append(r"\multicolumn{8}{p{5.2in}}{\hspace{1em}\textit{" + esc(r[1]) + (f"; {r[9]} clusters" if r[9] != "--" else "") + r"}} \\")
    out = "{\\setlength{\\tabcolsep}{3pt}\\footnotesize\\begin{tabular}{lrrrrrrr}\n\\toprule\n" + " & ".join(hdr) + " \\\\\n\\midrule\n" \
        + "\n".join(body) + "\n\\bottomrule\n\\end{tabular}}\n"
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "table1_datasets.tex"), "w") as f:
        f.write(out)
    return "table1_datasets.tex"


CLAIMS = [("pair", "pair"), ("top1", "top-1"), ("topk", "top-3/5 set"), ("published_rank", "published rank")]
DESIGN_NAME = {"crowd": "Arena", "expert": "MT human", "llm_judge": "MT GPT-4", "sports": "NBA"}


def table2(zmin=2.0, unit="vote"):
    """k* (an upper bound, exact-refit verified) per design x claim type, removal and pooled flip, claims with z >= zmin
    (z of a joint claim = min over its boundary pairs): n, censored, median [range]; and the gap between the searches:
    one-shot/best and greedy/best (best = min of the two) for removal, cell-count search/best where the analysis ran it (MT-Bench)."""
    rows = []
    for des in data.DESIGNS:
        for ct, lab in CLAIMS:
            r = data.kstar_rows("removal", ct, zmin, unit)
            r = r[r.design == des]
            f = data.kstar_rows("flip_pooled", ct, zmin, unit)
            f = f[f.design == des]
            if r.empty:
                continue
            fmt = lambda x: f"{x.k_best.median():.0f} [{x.k_best.min():.0f}--{x.k_best.max():.0f}]"
            rr = lambda col: (r[col] / r.k_best).median() if r[col].notna().any() else float("nan")
            rows.append(dict(design=DESIGN_NAME[des], claim=lab, n=len(r), cens=int(r.censored.sum()), rem=fmt(r), flip=fmt(f) if len(f) else "--",
                             os=rr("k_oneshot"), gr=rr("k_greedy"), se=rr("k_search")))
    s = pd.DataFrame(rows)
    return tex(s, ["design", "claim", "n", "cens", "rem", "flip", "os", "gr", "se"],
               ["Design", "Claim", "$n$", "Cens.", "Removal $k^*\\le$", "Flip $k^*\\le$", "$k_{\\mathrm{os}}/k^*$", "$k_{\\mathrm{gr}}/k^*$", "$k_{\\mathrm{sr}}/k^*$"],
               {"os": "{:.2f}".format, "gr": "{:.2f}".format, "se": "{:.2f}".format}, "table2_kstar.tex")


# short labels of the analysis' statistics (hypotheses.csv `statistic`), matched on the leading text; an unknown statistic is an error.
# (label, pre-set rule); the order is the table's order
STAT = [("max/min over designs of median tau/tau_PB (z- and k/N-matched", ("max/min over designs of median $\\tau/\\tau_{\\mathrm{PB}}$, matched on $z$ and $k/N$", "$\\le 3$")),
        ("max/min over designs of median tau/tau_PB (z-matched", ("same, matched on $z$ only", "$\\le 3$")),
        ("max/min over designs of median raw tau_N", ("raw $\\tau$, $z\\in[2,8)$ (v1 rule, descriptive)", "$\\le 3$")),
        ("exp(SD of dataset intercept", ("$\\exp(\\mathrm{SD})$ of dataset intercepts of $\\log\\kappa_{\\mathrm{m}}$ (67 datasets, 64 NBA seasons: within-sport)", "upper $\\le 2$")),
        ("exp(SD of 4 design means", ("$\\exp(\\mathrm{SD})$ of the four design means", "upper $\\le 2$")),
        ("max/min design mean", ("max/min design mean of $\\kappa_{\\mathrm{m}}$ (v1, descriptive)", "$\\le 2$")),
        ("share of out-of-sample", ("share of claims with $k_{\\mathrm{exact}}/k_{\\mathrm{lin}}\\in[\\frac{1}{1.5},1.5]$ below $\\rho^*$", "$\\ge 0.90$"))]
DESIGN_LEVEL = (4, 5)  # indices in STAT of the H2 rows over the four design means
H3_AT = (0.1, 0.3, 0.5)  # fixed thresholds on k/N_eff,m besides the pilot-fitted one (story's request, experiment-repo h3_threshold.csv)
MOVE = {"remove": "removal", "flip_pooled": "flip"}


def table3():
    """Hypothesis scorecard from experiment-repo's hypotheses.csv (one row per statistic, removal and flip side by side);
    claim counts and censored shares from hypotheses_detail.json. A dagger marks a threshold or statistic fixed or changed after
    the real tables existed (the `threshold_changed_after_seeing` column of the analysis)."""
    d = data.load("hypotheses.csv", ["H", "family", "statistic", "value", "lo", "hi", "verdict", "threshold_changed_after_seeing"])
    det = json.load(open(os.path.join(data.RESULTS, "hypotheses_detail.json")))

    def key(s):
        for i, (k, v) in enumerate(STAT):
            if s.startswith(k):
                return i
        raise KeyError(f"hypotheses.csv: unknown statistic {s!r}")
    d = d.assign(i=d.statistic.map(key))
    short_v = lambda v: "refuted" if v.startswith("refuted") else v

    def est(r):
        f = "{:.3f}" if r.H == "H3" else "{:.2f}"
        out = f.format(r.value)
        return out + (" [" + f.format(r.lo) + ", " + f.format(r.hi) + "]" if pd.notna(r.lo) else "")
    def verdict(g):
        a, b = short_v(g.loc["remove"].verdict), short_v(g.loc["flip_pooled"].verdict)
        return a if a == b else f"{a} / {b}"
    rows = []
    for i in sorted(d.i.unique()):
        g = d[d.i == i].set_index("family")
        lab, rule = STAT[i][1]
        dag = "$^\\dagger$" if bool(g.threshold_changed_after_seeing.any()) else ""
        vtxt = verdict(g)
        if i in DESIGN_LEVEL:  # intervals over claims within one dataset per design: dataset-level resampling cannot identify them
            vtxt, dag = "not identified", "$^{\\dagger\\ddagger}$" if dag else "$^\\ddagger$"
        rows.append(f"{g.H.iloc[0]} & \\parbox[t]{{1.18in}}{{\\raggedright {lab}}} & {rule} & {est(g.loc['remove'].iloc[0] if False else g.loc['remove'])} & {est(g.loc['flip_pooled'])} & "
                    f"\\parbox[t]{{0.62in}}{{\\raggedright {vtxt}{dag}}} \\\\")
    try:
        th = pd.read_csv(os.path.join(data.RESULTS, "h3_threshold.csv"))
        th = th[(th.scope == "out_of_sample")].set_index(["family", "k_over_Neff_threshold"])
        for t in H3_AT:
            cells, ver = [], []
            for f in ("remove", "flip_pooled"):
                r = th.loc[(f, t)]
                cells.append(f"\\begin{{tabular}}[t]{{@{{}}c@{{}}}}{r.frac_ok:.3f} [{r.lo:.3f}, {r.hi:.3f}]\\\\ {int(r.n_below)} cl. ({100 * r.share_of_claims_below:.0f}\\%), {int(r.n_datasets)} ds\\end{{tabular}}")
                ver.append("supported" if r.lo >= 0.90 else "refuted" if r.hi < 0.90 else "inconclusive")
            v = ver[0] if ver[0] == ver[1] else f"{ver[0]} / {ver[1]}"
            rows.append(f"H3 & \\parbox[t]{{1.18in}}{{\\raggedright same, $k/N_{{\\mathrm{{eff,m}}}}\\le {t:g}$ (fixed)}} & $\\ge 0.90$ & {cells[0]} & {cells[1]} & \\parbox[t]{{0.62in}}{{\\raggedright {v}$^\\S$}} \\\\")
    except (FileNotFoundError, KeyError):
        pass
    h3 = det["H3"]
    sel = det["selection_z>=2"]
    n = {f: sum(v["n"] for k, v in sel.items() if k.endswith("|" + f)) for f in ("remove", "flip_pooled")}
    cens = {f: sum(v["n"] * v["censored"] for k, v in sel.items() if k.endswith("|" + f)) for f in ("remove", "flip_pooled")}
    def above(f):
        ab = h3[f]["above_star_by_design"]
        n_ab = sum(v["n"] for v in ab.values())
        return f"{100 * sum(v['n'] * v['frac_ok'] for v in ab.values()) / n_ab:.0f}\\% of {n_ab}"
    comp = ""
    try:
        th = pd.read_csv(os.path.join(data.RESULTS, "h3_threshold.csv"))
        th = th[th.scope == "out_of_sample"]
        parts = []
        for f in ("remove", "flip_pooled"):
            r = th[(th.family == f) & (th.k_over_Neff_threshold == round(h3[f]["k_over_Neff_star"], 3))].iloc[0]
            parts.append(f"{int(r.n_arena55k)} Arena of {int(r.n_below)}")
        comp = f" Below $\\rho^*$ the claims are mostly Arena ({parts[0]} removal; {parts[1]} flip)."
    except (FileNotFoundError, IndexError, KeyError, AttributeError):
        pass
    note = (f"Verdict is the same for removal and flip unless two are given (removal / flip). $^\\dagger$ statistic or reference fixed after the real tables existed (see text). Claims with $z\\ge 2$: removal {n['remove']}, flip {n['flip_pooled']}; censored {cens['remove']:.0f} and {cens['flip_pooled']:.0f}. "
            f"H3 below $\\rho^*$ (pilot): $\\rho^*{{=}}${h3['remove']['k_over_Neff_star']:.2f} (removal), {h3['flip_pooled']['k_over_Neff_star']:.2f} (flip); "
            f"out-of-sample claims {h3['remove']['n_oos_below']}/{h3['remove']['n_oos']} and {h3['flip_pooled']['n_oos_below']}/{h3['flip_pooled']['n_oos']}.{comp} "
            f"In band above $\\rho^*$: {above('remove')} (removal), {above('flip_pooled')} (flip). "
            "Fixed-threshold H3 rows: claims below the threshold (share of all out-of-sample claims), datasets (ds); $^\\S$ interval against the 0.90 rule; removal holds for $k/N_{\\mathrm{eff,m}}\\lesssim 0.3$, not beyond. "
            "$^\\ddagger$ interval over claims within one dataset per design: a single design shifted by $\\times2$ is not detected, $\\times3$ only for the judge and sports (removal) or sports (flip) (\\texttt{h2\\_power.csv}).")
    body = ("{\\setlength{\\tabcolsep}{3pt}\\footnotesize\\begin{tabular}{llcccl}\n\\toprule\n"
            "Test & Statistic & Rule & Removal [95\\%] & Flip [95\\%] & Verdict \\\\\n\\midrule\n"
            + "\n".join(rows) + "\n\\midrule\n\\multicolumn{6}{p{5.2in}}{" + note + "}\\\\\n\\bottomrule\n\\end{tabular}}\n")
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "table3_hypotheses.tex"), "w") as f:
        f.write(body)
    return "table3_hypotheses.tex"


if __name__ == "__main__":
    for f in (table1, table2, table3):
        try:
            print(f())
        except FileNotFoundError as e:
            print("skipped:", e)
