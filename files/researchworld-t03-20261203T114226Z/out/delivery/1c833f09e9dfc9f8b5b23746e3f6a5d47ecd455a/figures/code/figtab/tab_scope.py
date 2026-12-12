"""Table 3 (scope: calibration testbeds, redrawn background) and appendix tables (models, secondary metrics).

Reads cells.csv, redraw_vs_fixed.csv, models.csv. Counts and min-max ranges of values in the files only.
    python -m figtab.tab_scope RESULTS_DIR OUT_DIR
"""
import sys
from pathlib import Path

import pandas as pd

from . import data
from .data import name
from .tab_budget import esc, grouped, order, write as _write


def write(*a, **k):
    return _write(*a, gen="figtab/tab_scope.py", **k)

SEC = [("top1", "top-1"), ("topk_jaccard", "Jaccard"), ("sign_all", "sign"),
       ("cosine", "cosine"), ("rel_l2", "rel.\\ $\\ell_2$"), ("flip_rate_plain", "flip"),
       ("p_agree_l2", "$P_{\\ell_2}$")]
REDRAW_COLS = ["dataset", "model", "explainer", "N", "R", "p_redrawn", "p_fixed", "diff", "diff_lo", "diff_hi", "winner", "eps"]
MODEL_COLS = ["dataset", "model", "n_train_used", "cv_auc", "test_auc", "test_acc", "n_test", "base_rate_test"]
SCOPE_LABEL = {"lr": "LR", "rf": "RF", "gbm": "GBM", "mlp": "MLP", "svm": "SVM"}


def num(v, f):
    t = f.format(v)
    return "$-" + t[1:] + "$" if t.startswith("-") else t


def rng(x, f="{:.3f}"):
    lo, hi = x.min(), x.max()
    if f.format(lo) == f.format(hi):
        return num(lo, f)
    return f"{num(lo, f)}--{num(hi, f)}" if lo >= 0 else f"{num(lo, f)} to {num(hi, f)}"


def main(results_dir, out_dir):
    out = Path(out_dir)
    cells = data.read(results_dir, "cells", data.CELLS_COLS + ["output_space", "p_vs_ref", "p_vs_ref_lo", "p_vs_ref_hi", "ref_kind", "n_ref"])
    rd = order(data.read(results_dir, "redraw_vs_fixed", REDRAW_COLS))
    prov = data.provenance(results_dir, ["cells", "redraw_vs_fixed"])
    prov_c = data.provenance(results_dir, ["cells"])

    # Table 3(a): calibration testbeds (LR/RF/GBM), headline random sample; LR also in log-odds space (own table value)
    k = cells[(cells.model_class == "calibration") & cells.table.isin(["headline", "logit_calibration"])]
    keys = {e: i for i, e in enumerate(data.EXPLAINER_LABEL)}
    body = []
    for (m, sp, e), g in sorted(k.groupby(["model", "output_space", "explainer"]),
                                key=lambda t: (["lr", "rf", "gbm"].index(t[0][0]), t[0][1] != "logit", keys[t[0][2]])):
        ref = g.dropna(subset=["p_vs_ref"])
        refs = (f"{ref.p_vs_ref.min():.3f}" if len(ref) else "--")
        kind = {"lr_logit": "closed form", "treeshap": "TreeSHAP", "exact": "enumeration"}.get(ref.ref_kind.iloc[0], "") if len(ref) else "none"
        body.append(f"{SCOPE_LABEL[m]} & {sp} & {name(e)} & {len(g)} & {int((g.verdict == 'sufficient').sum())} & "
                    f"{g.p_agree.min():.3f} & {refs} & {kind} \\\\")
    write(out / "tab3a_testbeds.tex", prov, "llrrrrrl",
          r"Model & Output & Explainer & Cells & Sufficient & Lowest $P$(agree) & Lowest vs reference & Reference \\", body)

    # Appendix: every calibration cell (headline LR/RF/GBM probability cells and LR log-odds cells) with its reference agreement
    kind_name = {"lr_logit": "closed form", "treeshap": "TreeSHAP", "exact": "enumeration"}
    cc = k.assign(_m=k.model.map({"lr": 0, "rf": 1, "gbm": 2}), _s=(k.output_space != "logit"),
                  _e=k.explainer.map(keys)).sort_values(["_m", "_s", "_e", "dataset"])
    rows, heads = [], []
    for r in cc.itertuples():
        ref = (f"{r.p_vs_ref:.3f} [{r.p_vs_ref_lo:.3f}, {r.p_vs_ref_hi:.3f}] & {int(r.n_ref)} & {kind_name[r.ref_kind]}"
               if r.ref_kind in kind_name else "-- & -- & none")
        heads.append(f"{SCOPE_LABEL[r.model]}, {'log-odds' if r.output_space == 'logit' else 'probability'}: {name(r.explainer)}")
        rows.append(f"{esc(r.dataset)} & {r.d} & {r.N} & {r.p_agree:.3f} [{r.ci_lo:.3f}, {r.ci_hi:.3f}] & {r.verdict} & {ref} \\\\")
    write(out / "tab3c_calibration_cells.tex", prov_c, "lrrllrrl",
          r"Dataset & $d$ & $N$ & $P$(agree) [95\% CI] & Verdict & $P$ vs reference [95\% CI] & $n_\mathrm{ref}$ & Reference \\",
          grouped(rows, heads, 8), long=True)

    # Table 3(b): fixed vs redrawn background, paired on the first 50 random-sample instances
    body = []
    for e, g in rd.groupby("explainer", sort=False):
        body.append(f"{name(e)} & {len(g)} & {rng(g.p_fixed)} & {rng(g.p_redrawn)} & {rng(g['diff'])} & "
                    f"{int((g.diff_hi < 0).sum())} \\\\")
    write(out / "tab3b_redrawn.tex", prov, "lrrrrr",
          r"Explainer & Cells & $P$ fixed & $P$ redrawn & Difference & CI below 0 \\", body)

    body = [f"{name(r.explainer)} & {esc(r.dataset)} & {r.model} & {r.N} & {r.p_fixed:.3f} & {r.p_redrawn:.3f} & "
            f"{r.diff:.3f} [{r.diff_lo:.3f}, {r.diff_hi:.3f}] \\\\" for r in rd.itertuples()]
    write(out / "tabA_redrawn_cells.tex", prov, "llrrrrl",
          r"Explainer & Dataset & Model & $N$ & $P$ fixed & $P$ redrawn & Redrawn $-$ fixed [95\% CI] \\", body)

    # Appendix: secondary metrics, range over headline black-box cells of each explainer
    h = data.headline(data.read(results_dir, "cells", data.CELLS_COLS + [c for c, _ in SEC]))
    body = []
    for e in data.EXPLAINER_LABEL:
        g = h[h.explainer == e]
        if len(g):
            body.append(f"{name(e)} & {len(g)} & " + " & ".join(rng(g[c], "{:.2f}") for c, _ in SEC) + r" \\")
    write(out / "tabA_secondary.tex", data.provenance(results_dir, ["cells"]), "lr" + "r" * len(SEC),
          "Explainer & Cells & " + " & ".join(n for _, n in SEC) + r" \\", body)

    # Appendix: the models explained
    m = data.read(results_dir, "models", MODEL_COLS).sort_values(["dataset", "model"])
    body = [f"{esc(r.dataset)} & {SCOPE_LABEL[r.model]} & {r.n_train_used} & {r.cv_auc:.3f} & {r.test_auc:.3f} & {r.test_acc:.3f} & "
            f"{r.n_test} & {r.base_rate_test:.3f} \\\\" for r in m.itertuples()]
    write(out / "tabA_models.tex", data.provenance(results_dir, ["models"]), "llrrrrrr",
          r"Dataset & Model & Train rows & CV AUC & Test AUC & Test acc. & Test rows & Base rate \\", body, long=True)
    print(*sorted(p.name for p in out.glob("tab3*.tex")), "tabA_redrawn_cells.tex tabA_secondary.tex tabA_models.tex")


if __name__ == "__main__":
    main(*sys.argv[1:3])
