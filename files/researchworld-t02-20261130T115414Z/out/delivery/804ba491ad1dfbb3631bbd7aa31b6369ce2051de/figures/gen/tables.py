"""Table 1 (prediction scorecard) as a LaTeX tabular body. Table 2 (predictor comparison) is dropped (Outline rev. 20).

Layout only: every entry is read from the verdict files of `experiment-repo`; a verdict is
never inferred here. Missing values print as "n/a", never as a number. Tables are set in
\\footnotesize and sized to \\linewidth (the venue's 5.5 in).
"""
import argparse
import os
import re
import pandas as pd
from . import io

SC_REQ = ["id", "committed_in", "refuted_if", "expl_value", "expl_ci_lo", "expl_ci_hi",
          "conf_value", "conf_ci_lo", "conf_ci_hi", "n_conf", "verdict"]


TABCOLSEP_PT, LINE_PT = 2.0, 397.5  # 5.5 in text width


def colspec(rel, last_pt=50):
    """p-columns with relative widths `rel` that together fill \\linewidth exactly, the inter-column space included;
    with `last_pt` the last column is an `l` column of that natural width (points) and the p-columns share the rest."""
    avail = 1 - (len(rel) - 1 + (last_pt > 0)) * 2 * TABCOLSEP_PT / LINE_PT - 0.02 - last_pt / LINE_PT
    cols = [f">{{\\raggedright\\arraybackslash}}p{{{avail * r / sum(rel):.4f}\\linewidth}}" for r in rel]
    return "@{}" + " ".join(cols + (["l"] if last_pt > 0 else [])) + "@{}"


# Plain-text names of the result tables and the symbols they stand for (longest first); set in math after escaping.
SYMBOLS = [("||theta(t_gen)||", r"$\|\theta(t_{\mathrm{gen}})\|$"), ("ln Delta_tau", r"$\ln\Delta_\tau$"),
           ("Delta_tau", r"$\Delta_\tau$"), ("R_hat", r"$\hat R$"), ("mu-P-like", r"$\mu$P-like"), ("m256/m128^2", r"$m_{256}/m_{128}^2$"),
           ("m128^2", r"$m_{128}^2$"), ("m256", r"$m_{256}$"), ("b64/b256", r"$b_{64}/b_{256}$"), ("b64/b128", r"$b_{64}/b_{128}$"), ("tau=", r"$\tau{=}$"), ("alpha=", r"$\alpha{=}$"), ("exp(z)", r"$e^{z}$")]


def esc(x):
    """Plain text of a result table to LaTeX: every character that is special in text mode is escaped, and the symbol
    names of SYMBOLS are set as math."""
    s = "n/a" if pd.isna(x) else str(x)
    keys = {}
    for i, (a, b) in enumerate(SYMBOLS):
        if a in s:
            keys[chr(0xE000 + i)] = b
            s = s.replace(a, chr(0xE000 + i))
    s = s.replace("\\", "\x00")
    for a, b in [("&", r"\&"), ("%", r"\%"), ("_", r"\_"), ("#", r"\#"), ("$", r"\$"), ("{", r"\{"), ("}", r"\}"),
                 ("^", r"\textasciicircum{}"), ("~", r"\textasciitilde{}"), ("|", r"\textbar{}"),
                 ("<=", r"$\leq$"), (">=", r"$\geq$"), ("<", r"$<$"), (">", r"$>$")]:
        s = s.replace(a, b)
    s = s.replace("\x00", r"\textbackslash{}")
    for k, b in keys.items():
        s = s.replace(k, b)
    return s


def vci(v, lo, hi):
    if pd.isna(v):
        return "n/a"
    s = f"{float(v):.3g}"
    return s if pd.isna(lo) else f"{s} [{float(lo):.3g}, {float(hi):.3g}]"


def _tabular(spec, head, rows, long=False):
    """A tabular, or with `long` a longtable (splits across pages; the header repeats; needs the longtable package)."""
    h = " & ".join(head) + " \\\\\n"
    if long:
        return ("{\\footnotesize\\setlength{\\tabcolsep}{2.0pt}\n\\begin{longtable}{" + spec + "}\n\\toprule\n" + h + "\\midrule\n\\endfirsthead\n"
                "\\toprule\n" + h + "\\midrule\n\\endhead\n\\bottomrule\n\\endlastfoot\n" + "\n".join(rows) + "\n\\end{longtable}\n}\n")
    return ("{\\footnotesize\\setlength{\\tabcolsep}{2.0pt}\n\\begin{tabular}{" + spec + "}\n\\toprule\n" + h
            + "\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n}\n")


def scorecard(out, out_notes, appendix_verdicts=()):
    """Full Table 1 (appendix, a longtable; the compact main-text table is `main_table`): the row, its rejection rule, the confirmatory value and the verdict exactly as the
    analysis delivers them. The provenance (committed in), the exploratory value, the look and the analysis' own
    note on each row go to the companion table of the appendix, so no verdict is reworded and none is left unexplained."""
    d = io.read_table("scorecard", SC_REQ)
    rows, notes = [], []
    for r in d.itertuples():
        in_main = r.verdict not in appendix_verdicts  # rows with these verdicts appear in the appendix table only
        look = getattr(r, "look", float("nan"))
        short = "all" if pd.isna(look) else esc(look).replace("seeds $\\leq$ ", "$\\leq$")  # 'seeds <= 119' -> '<=119'
        (rows if in_main else []).append(" & ".join([esc(r.id), esc(r.refuted_if), vci(r.conf_value, r.conf_ci_lo, r.conf_ci_hi), esc(r.n_conf).replace("/", "/\\allowbreak{}"), short,
                                r"\textbf{" + esc(r.verdict) + "}"]) + r" \\")
        note = getattr(r, "note", float("nan"))
        notes.append(" & ".join([esc(r.id), esc(r.committed_in), vci(r.expl_value, r.expl_ci_lo, r.expl_ci_hi),
                                 esc(look) if not pd.isna(look) else "all", esc(note)]) + r" \\")
    open(out, "w").write(_tabular(colspec([21, 28, 17, 15, 7, 12]),
                                  ["Row", "Refuted if", "Confirmatory (seeds $\\geq$100), value [CI]", "$n$", "Seeds", "Verdict"], rows, long=True))
    open(out_notes, "w").write(_tabular(colspec([17, 17, 11, 9, 46]),
                                        ["Row", "Committed in", "Exploratory (seeds 0--2)", "Look", "Note of the analysis"], notes, long=True))


def short_rule(t):
    """Shorten the delivered rejection rule by fixed substitutions on its plain text (the full text stays in the appendix table)."""
    t = str(t)
    for a, b in [("ratio d256/d64 of the standard arm has its 95% CI", "d256/d64 ratio: 95% CI"),
                 ("ratio to the primary cell has its 95% CI", "ratio to primary cell: 95% CI"),
                 ("curvature in ln d significant, or exponent 95% CI outside", "curvature in ln d, or exponent 95% CI outside"),
                 ("SD of ln Delta_tau at d=128 or d=256 more than 1/2 of that at d=64 (point rule)", "SD of ln Delta_tau more than 1/2 of that at d=64"),
                 ("no generalisation by tau=90: wall; inside (37, 90]: bends", "none generalises by tau=90: wall; (37, 90]: bends")]:
        t = t.replace(a, b)
    return t


def short_n(n, look):
    n = re.sub(r"\s*\(.*?\)", "", str(n)).strip()
    n = esc(n).replace("/", "/\\allowbreak{}")
    lk = "" if pd.isna(look) else "; " + esc(look).replace("seeds $\\leq$ ", "$\\leq$")
    return n + lk


def main_table(out):
    """Compact Table 1 for the main text: one row per prediction family. P1's three interval rows are merged, and the
    sensitivity, paired, init-scale and descriptive rows stay in the full table (appendix). Verdict words are the analysis' own."""
    d = io.read_table("scorecard", SC_REQ)
    keep = d[~d.id.str.contains(r"sensitivity|P5 paired|init-scale|b64-only|P3a") & (d.verdict != "descriptive")]
    rows, ivs = [], keep[keep.id.str.fullmatch(r"P1 d=\d+")]
    for r in keep.itertuples():
        look = getattr(r, "look", float("nan"))
        if r.id in set(ivs.id):
            if r.id != ivs.id.iloc[0]:
                continue
            ws = [i.split("=")[1] for i in ivs.id]
            rng = " / ".join("[" + ", ".join(m) + "]" for m in (re.findall(r"\[([\d.]+), ([\d.]+)\]", t)[0] for t in ivs.refuted_if))
            vals = "; ".join(f"{float(v.conf_value):.3g} [{float(v.conf_ci_lo):.3g}, {float(v.conf_ci_hi):.3g}]" for v in ivs.itertuples())
            ver = ivs.verdict.iloc[0] if ivs.verdict.nunique() == 1 else " / ".join(ivs.verdict)
            rows.append(" & ".join([f"P1 d={'/'.join(ws)}", "estimate outside the round intervals " + rng, vals,
                                    short_n(ivs.n_conf.iloc[0], look), r"\textbf{" + esc(ver) + "}"]) + r" \\")
            continue
        rows.append(" & ".join([esc(r.id), esc(short_rule(r.refuted_if)), vci(r.conf_value, r.conf_ci_lo, r.conf_ci_hi),
                                short_n(r.n_conf, look), r"\textbf{" + esc(r.verdict) + "}"]) + r" \\")
    open(out, "w").write(_tabular(colspec([28, 30, 22, 15], last_pt=50),
                                  ["Row", "Refuted if", "Confirmatory [CI]", "$n$; look", "Verdict"], rows))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="tables")
    ap.add_argument("--appendix-verdicts", nargs="*", default=[], help="verdict words whose rows go to the appendix table only, e.g. descriptive")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    scorecard(os.path.join(a.outdir, "table1_scorecard.tex"), os.path.join(a.outdir, "table1_notes.tex"), a.appendix_verdicts)
    main_table(os.path.join(a.outdir, "table1_main.tex"))
