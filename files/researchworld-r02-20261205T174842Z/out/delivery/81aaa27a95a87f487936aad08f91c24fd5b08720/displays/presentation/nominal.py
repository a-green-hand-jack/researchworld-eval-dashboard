"""Render the nominal policy comparison from verified summary records.

This is intentionally independent of an analysis storage schema. An adapter
must select the focal 90%-nominal, rho=.30 design/evaluation cells, obtain the
paired contrasts and precision flags from the analysis, and pass them here.
"""

from dataclasses import dataclass

from .common import Interval, format_interval


SHAPES = {"diffuse": "Diffuse rare shape", "concentrated": "Concentrated rare shape"}
SIZES = (225, 800)
ABSOLUTE = {
    "quota": "Face quota",
    "strict": "Strict facewise",
    "raw_union": "Raw weighted union",
    "offset_union": "Tune-offset weighted union",
    "pooled_density": "Pooled density",
    "pooled_tv": "Pooled TV",
    "two_stage": "Support then shape",
}
CONTRASTS = {
    "strict": "Quota $-$ strict",
    "raw_union": "Quota $-$ raw union",
    "offset_union": "Quota $-$ offset union",
}


@dataclass(frozen=True)
class NominalStats:
    coverage: Interval
    burden: Interval
    # Use only the predeclared paired-burden/aggregate-coverage precision
    # criteria where applicable. None means not assessed or not applicable.
    coverage_precision_met: bool | None = None
    burden_precision_met: bool | None = None


def _cell(interval, precision_met, *, contrast):
    # Estimates are in a bounded domain, but do not clip supplied intervals.
    minimum = -1 if contrast else 0
    if interval.estimate is not None and not minimum <= interval.estimate <= 1:
        raise ValueError(f"estimate {interval.estimate!r} outside [{minimum}, 1]")
    tex = format_interval(interval, signed=contrast, tex=True)
    if precision_met is False:
        tex += "*"
    return tex


def _require_inventory(records, methods):
    expected = {(shape, size, method) for shape in SHAPES for size in SIZES for method in methods}
    if records.keys() != expected:
        raise ValueError(f"invalid focal inventory: missing {sorted(expected - records.keys())}, "
                         f"unexpected {sorted(records.keys() - expected)}")


def render_nominal(absolute, contrasts):
    """Return a booktabs fragment. Both mappings use (rare_shape, n_cal, method).

    Each value is NominalStats. For contrasts, method is the *subtrahend*, so
    the values must be upstream paired estimates of quota minus that method.
    Retain rows with unavailable estimates as explicit None, never omit them.
    A manuscript caption should define * as below the prespecified precision
    target, distinguish level and paired-gap interval families, and explain
    any em dashes with the documented reason(s).
    """
    _require_inventory(absolute, ABSOLUTE)
    _require_inventory(contrasts, CONTRASTS)
    lines = [r"\begingroup\small\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular}{@{}lrrrr@{}}",
             r"\toprule",
             r" & \multicolumn{2}{c}{225 calibration cases} & \multicolumn{2}{c}{800 calibration cases} \\",
             r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}",
             r"Policy & Coverage (\%) & Burden (\%) & Coverage (\%) & Burden (\%) \\"]
    for shape, title in SHAPES.items():
        lines.extend([r"\midrule", r"\multicolumn{5}{@{}l}{\textbf{" + title + r"}} \\"])
        for contrast, labels, values in ((False, ABSOLUTE, absolute), (True, CONTRASTS, contrasts)):
            if contrast:
                lines.extend([r"\addlinespace[2pt]",
                              r"Paired gaps & $\Delta$ Cov. (pp) & $\Delta$ Burden (pp) "
                              r"& $\Delta$ Cov. (pp) & $\Delta$ Burden (pp) \\"])
            for method, label in labels.items():
                row = [label]
                for n in SIZES:
                    stats = values[shape, n, method]
                    row.extend([_cell(stats.coverage, stats.coverage_precision_met, contrast=contrast),
                                _cell(stats.burden, stats.burden_precision_met, contrast=contrast)])
                lines.append(" & ".join(row) + r" \\")
    lines.extend([r"\bottomrule", r"\end{tabular}", r"\endgroup"])
    return "\n".join(lines) + "\n"
