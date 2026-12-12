"""Verdict of a cell from analysis's per-budget tests (`cell_tests`), shared by Tables 1 and 1b.

Why not `verdict_table`'s "min sufficient" label for arm B / D: for d >= 12 it also counts the 4x-default
point, which rests on N <= 60 instances and is nearly always inconclusive, so cells that pass from 4d on read
"not reached in grid". The protocol (Outline s3) restricts the search to budgets up to the shipped default
s_def, which is what is done here. Nothing is computed beyond picking a row: each state (pass / inconclusive /
fail) is analysis's own `test` (lower / upper end of the Clopper-Pearson interval against 0.90).
"""
import pandas as pd

CONC = ["top1", "top3", "all"]
# sampled budgets of the clean arms up to the shipped default; excludes the exact default, 4x default and the stand-in point
SEARCH = ["2d", "4d", "8d", "16d", "default"]


def search_rows(ct, ds, model, arm, conclusion):
    g = ct[(ct.dataset == ds) & (ct.model == model) & (ct.arm == arm) & (ct.conclusion == conclusion)
           & ct.budget_label.isin(SEARCH) & ~ct.enumerates_exactly]
    return g.sort_values("budget_evals")


def min_sufficient(ct, ds, model, arm, conclusion):
    """(label, row): smallest searched budget whose test is `pass`; else the largest searched budget with
    label 'none' (its test is `fail`) or 'inconclusive'."""
    g = search_rows(ct, ds, model, arm, conclusion)
    if g.empty:
        return None, None
    ok = g[g.test == "pass"]
    if len(ok):
        r = ok.iloc[0]
        return r.budget_label, r
    r = g.iloc[-1]
    return ("none" if r.test == "fail" else "inconclusive"), r


def at_label(ct, ds, model, arm, conclusion, label):
    g = ct[(ct.dataset == ds) & (ct.model == model) & (ct.arm == arm) & (ct.conclusion == conclusion)
           & (ct.budget_label == label)]
    return g.iloc[0] if len(g) else None


STATE_WORD = {"pass": "sufficient", "inconclusive": "inconclusive", "fail": "not sufficient"}


def disagreements(ct, vt):
    """Cells where the label picked here differs from analysis's verdict_table (clean arms B, D; top-1, top-3).
    analysis also requires the pass to hold at every larger budget up to the default; the two rules agree whenever
    this list is empty."""
    out = []
    for r in vt[(vt.verdict_kind == "min_sufficient_budget") & vt.conclusion.isin(["top1", "top3"])].itertuples():
        lab, _ = min_sufficient(ct, r.dataset, r.model, r.arm, r.conclusion)
        theirs = r.budget_label if r.verdict.startswith("min sufficient") else ("none" if r.verdict.startswith("none") else "inconclusive")
        if lab != theirs:
            out.append((r.dataset, r.model, r.arm, r.conclusion, lab, theirs))
    return out
