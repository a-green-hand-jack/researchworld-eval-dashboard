"""Table 3 (E6): scorers of "this run's top-1 is right", fitted on other data (in-run information only), per estimator.

Source: results/cert_auc_ece.csv (scheme `--scheme`, default LODO = fitted on the other datasets). Rows: the scorers always trust,
budget only, model margin only, Gaussian z, the certificate on raw z (as planned) and on log(1+z) (post hoc: chosen after the Pima and
ACS held-out results were seen, so German is its only untouched dataset); the first row is the base rate, the share of runs whose
top-1 is right, beside every AUC. Columns, per estimator:
  "all": AUC over all 11 budgets pooled, as the minimum-maximum over the held-out sets (`pooled_all`); the base rate is 0.97-0.99 there,
         so no ECE is shown for it;
  one column per held-out set for which the base rate of y lies in [0.1, 0.9] at some budget (`pooled_restricted_base_0.1_0.9`: only the budgets
         whose base rate lies in that interval are pooled), cell = AUC (ECE); a held-out set with no such budget has no column
         (KS: German only; Perm: none, shown as a column "restricted" of "---").
`--long` writes the appendix form for any scheme (LOMO: held-out = model class; within_dataset_2fold): rows (estimator, scorer), the
minimum-maximum over held-out sets of AUC (all budgets), of AUC and of ECE in the restricted range, and the base rate range.
Bottom block "escalate: <scorer>": escalate-or-uniform at equal total evaluations, fresh 4x rule, LODO, exact fine-grid uniform comparator
of the n cells (n in the caption stub; see `numbers.json` `...n_cells`) (cert_escalation.csv, as `numbers.json` `cert.escalation.LODO.<est>.<scorer>.fine.*`): wins/losses (undetermined) of the n cells with a partial
escalation, then the largest gain / largest loss (absolute top-1 reliability, escalate minus uniform), one entry per estimator.
usage: table3_certificate.py RESULTS_DIR OUT.tex [--scheme LODO] [--ests ks,ks_cl,perm] [--long]
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest, tex

ap = argparse.ArgumentParser()
ap.add_argument("results"); ap.add_argument("out"); ap.add_argument("--scheme", default="LODO")
ap.add_argument("--ests", default="ks,ks_cl,perm"); ap.add_argument("--long", action="store_true")
a = ap.parse_args()
f = lambda n: os.path.join(a.results, n)
c = pd.read_csv(f("cert_auc_ece.csv")); c = c[c.scheme == a.scheme]
RR = "pooled_restricted_base_0.1_0.9"
SC = [("always_trust", "always trust"), ("budget_only", "budget only"), ("margin_only", "margin only"), ("gaussian_z", "Gaussian $z$"),
      ("certificate_raw_z", "cert., raw $z$"), ("certificate_log1p_z", "cert., $\\log(1{+}z)$, post hoc")]
EN = {"ks": "KS", "ks_cl": "KS-CL", "perm": "Perm"}
HO = {"pima": "Pima", "acs": "ACS", "german": "German", "lr": "LR", "rf": "RF", "gb": "GB", "mlp": "MLP"}
ests = a.ests.split(",")

def sel(est, sc, rng):
    return c[(c.estimator == est) & (c.scorer == sc) & (c.range == rng)].set_index("heldout")

def span(v, fmt="{:.2f}"):
    lo, hi = fmt.format(min(v)), fmt.format(max(v))
    return lo if lo == hi else f"{lo}--{hi}"

if not a.long:
    cols = []   # (estimator, kind, heldout)
    for e in ests:
        cols.append((e, "all", None))
        if sel(e, "gaussian_z", RR).empty: cols.append((e, "none", None))   # no budget with base rate in [0.1, 0.9]
        cols += [(e, "restr", h) for h in sorted(sel(e, "gaussian_z", RR).index, key=lambda h: ["pima", "acs", "german"].index(h))]
    def cell(e, kind, h, sc):
        if kind == "all":
            return span(sel(e, sc, "pooled_all").auc)
        if kind == "none": return "---"
        r = sel(e, sc, RR).loc[h]
        return f"{r.auc:.2f} ({r.ece:.2f})".replace("(0.", "(.")
    def base(e, kind, h):
        return span(sel(e, "always_trust", "pooled_all").base_rate) if kind == "all" else "---" if kind == "none" else f"{sel(e, 'always_trust', RR).loc[h].base_rate:.2f}"
    rows = [["share right"] + [base(*k) for k in cols], None]
    rows += [[lab] + [cell(*k, sc) for k in cols] for sc, lab in SC]
    # escalation vs uniform at equal total evaluations (exact fine grid), LODO, fresh 4x rule: one entry per estimator spanning its columns
    esc = pd.read_csv(f("cert_escalation.csv"))
    nums = __import__("json").load(open(f("numbers.json")))
    def esc_cell(e, sc):
        k = f"cert.escalation.LODO.{e}.{sc}.fine"
        v = lambda q: nums[f"{k}.{q}"]["value"]
        n = int(nums[f"cert.escalation.LODO.{e}.{sc}.n_cells"]["value"])
        x = esc[(esc.estimator == e) & (esc.scorer == sc) & (esc.scheme == "LODO") & (esc["mode"] == "fresh") & (esc.frac_escalated > 0) & (esc.frac_escalated < 1)]
        assert len(x) == n and abs(x.diff_fine.max() - v("max_diff")) < 1e-9 and abs(x.diff_fine.min() - v("min_diff")) < 1e-9, (e, sc, len(x), n)
        g = lambda y: f"{y:+.3f}".replace("0.", ".").replace("-", "\\textminus{}")
        return f"{int(v('n_win'))}/{int(v('n_loss'))} ({int(v('n_undetermined'))}); {g(v('max_diff'))}/{g(v('min_diff'))}"
    erows = []
    for sc, lab in [("certificate_raw_z", "cert., raw $z$"), ("certificate_log1p_z", "cert., $\\log(1{+}z)$, post hoc"), ("gaussian_z", "Gaussian $z$")]:
        r, j = ["\\quad " + lab], 0
        for e in ests:
            n = sum(1 for k in cols if k[0] == e)
            r.append("\\multicolumn{%d}{c}{%s}" % (n, esc_cell(e, sc))); r += [None] * (n - 1)
        erows.append([x for x in r if x is not None])
    rows += [None, ["\\multicolumn{%d}{l}{\\emph{escalate vs uniform at equal total: wins/losses (undetermined); largest gain/loss}}" % (len(cols) + 1)]] + erows
    groups, j = [], 0
    for e in ests:
        n = sum(1 for k in cols if k[0] == e); groups.append((EN[e], j, j + n - 1)); j += n
    header = [""] + [("all budgets" if k[1] == "all" else "restricted" if k[1] == "none" else HO[k[2]]) for k in cols]
    groups = [(g[0], g[1] + 1, g[2] + 1) for g in groups]
    out = tex.tabular(header, rows, "l" + "c" * len(cols), groups=groups, colsep=2.2, size=r"\footnotesize")
else:
    rows = []
    for e in ests:
        rr = sel(e, "gaussian_z", RR)
        rows.append(["\\multicolumn{5}{l}{\\emph{%s}}" % EN[e]]); 
        rows.append(["share right", span(sel(e, "always_trust", "pooled_all").base_rate), "---" if rr.empty else span(sel(e, "always_trust", RR).base_rate), "", ""])
        for sc, lab in SC:
            ra = sel(e, sc, "pooled_all"); rs = sel(e, sc, RR)
            rows.append(["\\quad " + lab, span(ra.auc), "---" if rs.empty else span(rs.auc), "---" if rs.empty else span(rs.ece),
                         "" if rs.empty else str(len(rs))])
        rows.append(None)
    header = ["", "AUC, all budgets", "AUC", "ECE", "sets"]
    out = tex.tabular(header, rows[:-1], "lcccc", groups=[("base rate in [0.1, 0.9]", 2, 4)], colsep=4, size=r"\footnotesize")
open(a.out, "w").write(out)
manifest.record(a.out, "scripts/table3_certificate.py", [f("cert_auc_ece.csv")] + ([] if a.long else [f("cert_escalation.csv"), f("numbers.json")]))
print("wrote", a.out)
