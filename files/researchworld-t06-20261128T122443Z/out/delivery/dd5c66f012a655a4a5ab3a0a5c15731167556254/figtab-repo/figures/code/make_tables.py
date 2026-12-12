"""Generate the LaTeX tables from the result tables.

Usage (from the root of the delivery, `paper-repo`):
    python3 figures/code/make_tables.py --results . --out tables --prov figures/provenance
Every number printed comes from `results/tables/*.csv`; nothing is typed here.
"""
import argparse, os, re, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import table, provenance


def tex(s):
    return (str(s).replace("\\", " ").replace("&", r"\&").replace("%", r"\%").replace("_", r"\_")
            .replace("#", r"\#").replace("~", r"$\sim$"))


def num(x, d=2):
    if pd.isna(x):
        return "--"
    return f"{x:.{d}f}"


def sig(x):
    """Three significant digits, no scientific notation."""
    if pd.isna(x):
        return "--"
    if x == 0:
        return "0"
    d = max(0, 2 - int(np.floor(np.log10(abs(x)))))
    return f"{x:.{d}f}"


def intg(x):
    return "--" if pd.isna(x) else f"{x:,.0f}".replace(",", r"\,")


def write(out, name, body):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, name + ".tex"), "w") as f:
        f.write(body)


def dash(s):
    """ranges written with a hyphen between digits become en dashes"""
    return re.sub(r"(?<=\d)-(?=\d)", "--", s)


def lead_int(v):
    m = re.match(r"\s*(\d+)", str(v))
    return intg(float(m.group(1))) if m else tex(v)


def table1(results, out, prov):
    d = table(results, "datasets")
    rows = []
    for _, r in d.iterrows():
        def f(v, dec=None):
            try:
                x = float(v)
                return f"{x:.{dec}f}" if dec is not None else intg(x)
            except (TypeError, ValueError):
                return tex(v)
        vp = f(r.votes_per_pair, 1) if not pd.isna(r.votes_per_pair) and str(r.votes_per_pair)[0].isdigit() \
            and "," not in str(r.votes_per_pair) and " " not in str(r.votes_per_pair) else ("--" if pd.isna(r.votes_per_pair) else "1.4--4.1" if False else tex(r.votes_per_pair))
        tr = f(r.tie_rate, 2) if str(r.tie_rate).replace(".", "").isdigit() else tex(r.tie_rate)
        nm = tex(r.dataset)
        votes = lead_int(r.votes)
        if "per judge" in str(r.votes):
            votes += " per judge"
        models = dash(re.sub(r"\s*teams per season", "", tex(r.models)))
        if "teams" in str(r.models):
            models += " per season"
        vp = vp.replace("per unordered pair, seasons ", "seasons ")
        rows.append(" & ".join([nm, votes, models, dash(vp).replace("/", "/\\allowbreak{}"), dash(tr), tex(r.dependence_unit),
                                tex(r.confounded_with)]) + r" \\")
    body = "\n".join([
        r"\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}>{\raggedright\arraybackslash}p{0.17\linewidth}>{\raggedright\arraybackslash}p{0.09\linewidth}>{\raggedright\arraybackslash}p{0.08\linewidth}>{\raggedright\arraybackslash}p{0.11\linewidth}>{\raggedright\arraybackslash}p{0.125\linewidth}>{\raggedright\arraybackslash}p{0.08\linewidth}>{\raggedright\arraybackslash}p{0.225\linewidth}@{}}", r"\toprule",
        r"Set-up & Votes & Models & Votes/pair & Tie rate & Cluster & Confounded with \\", r"\midrule",
        *rows, r"\bottomrule", r"\end{tabular}", ""])
    write(out, "table1_datasets", body)
    # versions go to the appendix table
    v = ["\\begin{tabular}{@{}p{0.3\linewidth}p{0.62\linewidth}@{}}", r"\toprule", r"Set-up & Source and version \\", r"\midrule"]
    v += [f"{tex(r.dataset)} & {tex(r.version)} \\\\" for _, r in d.iterrows()]
    v += [r"\bottomrule", r"\end{tabular}", ""]
    write(out, "tableA_versions", "\n".join(v))
    provenance(prov, "table1_datasets", results, ["datasets"], "figures/code/make_tables.py:table1",
               "all rows of datasets.csv")
    provenance(prov, "tableA_versions", results, ["datasets"], "figures/code/make_tables.py:table1",
               "dataset and version columns of datasets.csv")


def concl(r):
    return f"{int(r.r)} v {int(r.r) + 1}"


def table2(results, out, prov):
    rm = table(results, "results_main")
    m = rm[(rm.kind == "main") & (rm.perturbation == "removal") & rm.variant.isin(["human", "gpt4_all"])]
    names = {("Arena55k", "human"): "Arena-55k", ("MT-Bench", "human"): "MT-Bench, human",
             ("MT-Bench", "gpt4_all"): "MT-Bench, GPT-4"}
    pick = {"Arena55k": [1, 3, 5, 10], "MT-Bench": [1, 3, 5]}
    lines = []
    for (ds, var), nm in names.items():
        s = m[(m.dataset == ds) & (m.variant == var) & m.r.isin(pick[ds])].sort_values("r")
        for i, (_, r) in enumerate(s.iterrows()):
            ci = f"[{intg(r.kstar_lo)}, {intg(r.kstar_hi)}]" if not pd.isna(r.kstar_lo) else "--"
            lines.append(" & ".join([nm if i == 0 else "", concl(r), intg(r.kstar_refit), ci,
                                     num(100 * r.kstar_over_Nab, 2), sig(r.z_arena), intg(r.N_eff),
                                     num(r.tau_first), num(r.tau_refit),
                                     num(r.null_reverse_frac, 2)]) + r" \\")
        lines.append(r"\addlinespace[2pt]")
    lines.pop()  # no rule between the two blocks of the table
    t = rm[(rm.kind == "replicate_board") & (rm.split == "test") & (rm.perturbation == "removal")]
    reps = [("NBA", "NBA seasons"), ("ArenaM30", "M30 chunks")]

    def q(s_, c, f):
        a_ = s_[c].dropna().quantile([0.25, 0.5, 0.75]).values
        return f"{f(a_[1])} [{f(a_[0])}, {f(a_[2])}]"
    rows2 = [("$k^{*}$", "kstar_refit", lambda x: f"{x:g}"),
             (r"$100\,k^{*}/N_{ab}$", "kstar_over_Nab", lambda x: num(100 * x, 2)),
             ("$z$", "z_arena", sig), (r"$N_{\mathrm{eff}}$", "N_eff", intg),
             (r"$\tau_1$", "tau_first", num), (r"$\tau_{\mathrm{r}}$", "tau_refit", num)]
    def mc(n, x):
        return r"\multicolumn{%d}{l}{%s}" % (n, x)
    hdr2 = [r"\addlinespace[5pt]",
            " & ".join([mc(2, "Replicate boards")] +
                       [mc(4, f"{nm} ({t[t.dataset == ds].board.nunique()} boards)") for ds, nm in reps]) + r" \\",
            r"\midrule"]
    body2 = [" & ".join([mc(2, lab)] + [mc(4, q(t[t.dataset == ds], c, f)) for ds, _ in reps]) + r" \\" for lab, c, f in rows2]
    hdr = [r"\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}llrlrrrrrr@{}}", r"\toprule",
           r"Board & Pair & $k^{*}$ & 95\% CI & $100\,k^{*}/N_{ab}$ & $z$ & $N_{\mathrm{eff}}$ & $\tau_1$ & $\tau_{\mathrm{r}}$ & null \\",
           r"\midrule"]
    ncen = int(rm.censored.sum())
    write(out, "table2_main_results", "\n".join(hdr + lines + hdr2 + body2 +
                                                 [r"\bottomrule", r"\end{tabular}", ""]))
    n_ct = int((m.null_reverse_frac > 0).sum())
    provenance(prov, "table2_main_results", results, ["results_main"], "figures/code/make_tables.py:table2",
               f"removal; rank pairs r in {pick}; censored rows in results_main: {ncen}; null column = share of 200 random "
               f"removals of k* votes that reverse the pair; main rows with null>0: {n_ct} of {len(m)}; "
               f"replicate boards: F2 pairs r<=10 pooled over test boards, median and quartiles")


def table_full(results, out, prov):
    rm = table(results, "results_main")
    m = rm[(rm.kind == "main") & rm.variant.isin(["human", "gpt4_all"])]
    names = {("Arena55k", "human"): "Arena-55k", ("MT-Bench", "human"): "MT-Bench, human",
             ("MT-Bench", "gpt4_all"): "MT-Bench, GPT-4"}
    for ds, fname in [("Arena55k", "tableA_arena55k"), ("MT-Bench", "tableA_mtbench")]:
        A = [r"\footnotesize", r"\setlength{\tabcolsep}{3.5pt}", r"\begin{tabular}{@{}lllrlrrr@{}}", r"\toprule",
             r"Board & Pert. & Pair & $k^{*}$ & 95\% CI & $k^{\mathrm{1st}}$ & $100\,k^{*}/N_{ab}$ & null \\", r"\midrule"]
        B = [r"\par\medskip", r"\begin{tabular}{@{}lllrrrrr@{}}", r"\toprule",
             r"Board & Pert. & Pair & $z_{\mathrm{vote}}$ & $z_{\mathrm{clu}}$ & $N_{\mathrm{eff}}$ & $\tau_1$ & $\tau_{\mathrm{r}}$ \\", r"\midrule"]
        for (d_, var), nm in names.items():
            if d_ != ds:
                continue
            for pert in ["removal", "flip"]:
                s_ = m[(m.dataset == ds) & (m.variant == var) & (m.perturbation == pert)].sort_values("r")
                for i, (_, r) in enumerate(s_.iterrows()):
                    lab = [nm if (i == 0 and pert == "removal") else "", pert, concl(r)]
                    ci = f"[{intg(r.kstar_lo)}, {intg(r.kstar_hi)}]" if not pd.isna(r.kstar_lo) else "--"
                    A.append(" & ".join(lab + [intg(r.kstar_refit), ci, intg(r.kstar_amip), num(100 * r.kstar_over_Nab, 2),
                                               num(r.null_reverse_frac, 2)]) + r" \\")
                    B.append(" & ".join(lab + [sig(r.z_arena), sig(r.z_cluster), intg(r.N_eff), num(r.tau_first),
                                               num(r.tau_refit)]) + r" \\")
            A.append(r"\midrule"); B.append(r"\midrule")
        A[-1] = r"\bottomrule"; B[-1] = r"\bottomrule"
        write(out, fname, "\n".join(A + [r"\end{tabular}"] + B + [r"\end{tabular}", ""]))
        provenance(prov, fname, results, ["results_main"], "figures/code/make_tables.py:table_full",
                   f"all F2 pairs of the full-data {ds} boards, removal and flip; two blocks (budgets, noise side)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--prov", default="provenance")
    a = ap.parse_args()
    table1(a.results, a.out, a.prov)
    table2(a.results, a.out, a.prov)
    table_full(a.results, a.out, a.prov)
