"""Place the matched coverage summaries next to (not in) the primary family."""
from decimal import Decimal
from pathlib import Path

from .display_input import same
from .render_contrast_table import row_cells


EFFECTS = (("native", "native_L", r"Wide $-$ narrow: waiting $L$"),
           ("fork", "fork_G", r"Fit-triggered $-$ continued: capped $G^*$"))


def exact(x):
    return None if x is None else Decimal(str(x))


def source_row(key, source, effect, n, *, level, scope, tail):
    same(effect["n"], n, f"{source}: assigned common support")
    same(effect["one_sided_alpha"], tail, f"{source}: uncertainty recipe")
    lo, hi = effect["e_ci"]
    return dict(key=key, source_key=source, n_assigned=n, n_observed=effect["n_known"],
                status="bounded" if effect["mean"] is None else "measured", estimate=exact(effect["mean"]),
                lower=exact(lo), upper=exact(hi), interval=dict(level=level, scope=scope,
                method="analysis bounded paired mean e-mixture, two-sided"))


def main_coverage(ledger, snap):
    """Use all three effects on the same prespecified matched-coverage roster."""
    rows = {r["key"]: r for r in ledger["rows"]}
    same(len(rows), len(ledger["rows"]), "unique incoming display keys")
    common = snap.summary["coverage_common_support"]
    same(common["block_ids"], sorted(snap.coverage.by_id), "complete higher-coverage roster paired to primary")
    for name, effect, _ in EFFECTS:
        for group, source, data in (
            ("primary", "coverage_common_support.primary_common", common["primary_common"]),
            ("high", "coverage_common_support.higher_common", common["higher_common"]),
            ("difference", "coverage_minus_primary", snap.summary["coverage_minus_primary"]),
        ):
            key = f"coverage.{name}_{group}"
            rows[key] = source_row(key, f"{source}.{effect}", data[effect], len(common["block_ids"]),
                                   level=Decimal(".95"), scope="pointwise", tail=.025)
    return ledger | {"rows": list(rows.values())}


def supplementary_scope(snap, out: Path):
    """Bridge and second prime: separate secondary comparisons, no pooling."""
    body = [r"\begin{tabular}{@{}lrr@{}}", r"\toprule",
            r"Contrast / endpoint & Shift [interval], pp of $H$ & Pairs \\", r"\midrule"]
    recorded = {}

    def complete(name):
        s = snap.summary["panels"].get(name)
        return bool(s and not s["missing_block_ids"] and s["n_analyzed"] == s["n_assigned"])

    def heading(text):
        body.append(r"\multicolumn{3}{@{}l}{\textit{" + text + r"}} \\")

    def add(label, source, e, n, tail=.025, level=Decimal(".95")):
        r = source_row(source, source, e, n, level=level, scope="pointwise", tail=tail)
        cells = row_cells(r)
        recorded[source] = dict(cells=cells, per_tail_alpha=tail, n=n)
        body.append(" & ".join((label, *cells)) + r" \\")

    if complete("bridge"):
        p = snap.panel("bridge")
        base = "extra_coverage_comparisons.bridge-minus-primary"
        common = snap.summary["extra_coverage_comparisons"]["bridge-minus-primary"]
        same(common["panel_keys"], ["primary", "bridge"], "bridge pairing order")
        same(common["block_ids"], sorted(p.by_id), "bridge pairing roster")
        if not set(common["block_ids"]).issubset(snap.primary.by_id):
            raise ValueError("bridge roster is not matched to primary")
        recorded["bridge"] = dict(population=p.population, blocks=common["block_ids"],
                                  primary_population=snap.primary.population, interval="95% pointwise paired bounds")
        for group, desc in (("primary_common", "Primary coverage on bridge blocks"),
                            ("higher_common", "Intermediate coverage on same blocks"),
                            ("differences", "Intermediate minus primary coverage (paired)")):
            heading(desc)
            for _, effect, label in EFFECTS:
                add(label, f"{base}.{group}.{effect}", common[group][effect], p.n)
    else:
        recorded["bridge"] = dict(status="no complete confirmatory summary in delivered analysis")

    if complete("prime47"):
        p = snap.panel("prime47")
        heading(f"Second prime ($p={p.cfg['prime']}$; separate cohort)")
        recorded["prime47"] = dict(population=p.population, n=p.n, event_states=p.summary["event_states"],
                                   opportunity=p.summary["opportunity"], interval="99% pointwise bounded paired mean bounds (.005 each tail); not pooled")
        for _, effect, label in EFFECTS:
            add(label, f"panels.prime47.effects.{effect}", p.summary["effects"][effect], p.n,
                tail=.005, level=Decimal(".99"))
    else:
        recorded["prime47"] = dict(status="no complete confirmatory summary in delivered analysis")

    if len(body) > 4:
        (out / "scope-checks.tex").write_text("\n".join([*body, r"\bottomrule", r"\end{tabular}", ""]), encoding="utf-8")
    return recorded
