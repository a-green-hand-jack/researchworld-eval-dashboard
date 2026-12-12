"""Layouts for experiment-owned summaries; no resampling or policy evaluation here."""

from dataclasses import dataclass
from pathlib import Path
from collections.abc import Sequence

from display import Estimate, format_value
from primary import ESTIMATORS
from tabular import count, estimate, tabular, tex_escape as tex


def _tables(out, stem, suffix, spec, headings, values, source):
    tabular(Path(out) / f"{stem}{suffix}.tex", spec, headings, values, comment=f"Input: {source}")


def _whole(x):
    return format_value(x, places=0, tex=True)


def _number(x, places=2, unit="native"):
    return format_value(x, places=places, unit=unit, tex=True)


def _percent(x, places=2):
    return estimate(x, unit="percent", places=places)


def _den_pair(n, d):
    return f"{count(n)} / {count(d)}"


@dataclass(frozen=True)
class DesignRow:
    cell: str  # study data and fitted model
    score: str  # named positive outcome and units
    players: int
    background: int
    cases: int
    seeds: int
    reference: str


def write_design(rows: Sequence[DesignRow], out, *, source):
    # Fixed widths for descriptions, with narrow numeric columns. No font scaling.
    _tables(out, "study_design", "", r"@{}p{0.14\linewidth}p{0.205\linewidth}rrrp{0.20\linewidth}@{}",
            ["Data / fit", "Attributed score", "Features", "$|B|$", "Cases / seeds", "Exact reference"],
            [(tex(r.cell), tex(r.score), count(r.players), count(r.background),
              _den_pair(r.cases, r.seeds), tex(r.reference)) for r in rows], source)


@dataclass(frozen=True)
class TimingRow:
    cell: str
    method: str
    access: str  # for example queries only or structural; never inferred from cost
    rows_median: float | None
    warm_wall_median_ms: float | None
    warm_wall_p95_ms: float | None
    warm_cpu_median_ms: float | None
    setup_wall_median_ms: float | None
    runs: int | None
    failures: int | None


def write_cpu(rows: Sequence[TimingRow], out, *, source, stem="cpu_cost"):
    # A double-value column is explicitly ordered median/p95; no assumption that setup is per call.
    h = ["Data / fit", "Method / access", "Rows", "Wall med./p95", "CPU", "Setup", "Fail / $N$"]
    spec = (r"@{}>{\raggedright\arraybackslash}p{0.115\linewidth}"
            r">{\raggedright\arraybackslash}p{0.195\linewidth}rrrrr@{}")
    _tables(out, stem, "", spec, h,
            [(tex(r.cell), tex(r.method) + r"\newline " + tex(r.access), _whole(r.rows_median),
              f"{_number(r.warm_wall_median_ms)} / {_number(r.warm_wall_p95_ms)}",
              _number(r.warm_cpu_median_ms), _number(r.setup_wall_median_ms),
              _den_pair(r.failures, r.runs)) for r in rows], source)


def write_cpu_anchors(rows: Sequence[tuple[TimingRow, TimingRow]], out, *, source):
    """Compact side-by-side warm and cold anchor latencies on named workloads."""
    labels = {'Dense KernelSHAP': 'KernelSHAP', 'Paired permutation': 'Paired perm.',
              'Leverage SHAP': 'Leverage SHAP', 'Exact tree paths': 'Exact paths',
              'Exact enumeration': 'Exact enumer.'}
    access = {'prediction only': 'Queries', 'tree internals': 'Internals', 'Queries, out of cap': 'Queries*'}

    def wall(r):
        return f"{_number(r.warm_wall_median_ms)} / {_number(r.warm_wall_p95_ms)}"

    sep = r'@{\hspace{5pt}}'
    _tables(out, 'cpu_cost', '', '@{}' + sep.join('lllrrrr') + '@{}',
            ['Data / fit', 'Method', 'Access', 'Warm wall', 'Cold wall', 'CPU', 'Rows'],
            [(tex(w.cell), labels[w.method], access[w.access], wall(w), wall(c),
              _number(w.warm_cpu_median_ms), _whole(w.rows_median)) for w, c in rows], source)


@dataclass(frozen=True)
class OneCallRow:
    estimator: str
    cap: int
    risk: Estimate
    coverage: Estimate
    rows_median: float | None
    n_cases: int
    episodes: int
    correct: int
    wrong: int
    technical: int
    no_reason: int
    lower_directional: float | None = None
    upper_directional: float | None = None
    directional_errors: int | None = None
    directional_displays: int | None = None

    def __post_init__(self):
        parts = (self.correct, self.wrong, self.technical, self.no_reason)
        if min(parts) < 0 or sum(parts) != self.episodes or not 0 < self.n_cases <= self.episodes:
            raise ValueError("full-call dispositions must partition all scheduled episodes")


def write_one_call(rows: Sequence[OneCallRow], out, *, slug, source):
    named = [(ESTIMATORS[r.estimator].label, r) for r in rows]
    _tables(out, f"one_call_{slug}", "", r"@{}lrrrr@{}",
            ["Estimator", "Row cap", r"Risk (\%)", r"Coverage (\%)", "Median rows"],
            [(name, count(r.cap), _percent(r.risk), _percent(r.coverage), _whole(r.rows_median))
             for name, r in named], source)
    _tables(out, f"one_call_support_{slug}", "", r"@{}lrrrrrrr@{}",
            ["Estimator", "Cap", "Cases", "Episodes", "Faithful", "Wrong", "Failed", "No reason"],
            [(name, *(count(x) for x in (r.cap, r.n_cases, r.episodes, r.correct, r.wrong,
                                        r.technical, r.no_reason))) for name, r in named], source)
    available = [(name, r) for name, r in named if r.directional_displays is not None]
    if available:
        _tables(out, f"one_call_bounds_{slug}", "", r"@{}lrrrr@{}",
                ["Estimator", "Row cap", "Wrong / shown", r"Lower bound (\%)", r"Upper bound (\%)"],
                [(name, count(r.cap), _den_pair(r.directional_errors, r.directional_displays),
                  _number(r.lower_directional, unit="percent"),
                  _number(r.upper_directional, unit="percent")) for name, r in available], source)


@dataclass(frozen=True)
class PairRow:
    estimator: str
    cap: int
    all_pairs: int
    agree_pairs: int
    wrong_agree_pairs: int
    agree: Estimate
    wrong_incidence: Estimate
    wrong_conditional: Estimate
    both_wrong: Estimate
    faithful_wrong: Estimate

    def __post_init__(self):
        if not 0 <= self.wrong_agree_pairs <= self.agree_pairs <= self.all_pairs:
            raise ValueError("pair counts are not nested")


def write_pairs(rows: Sequence[PairRow], out, *, slug, source):
    named = [(ESTIMATORS[r.estimator].label, r) for r in rows]
    _tables(out, f"pairs_{slug}", "", '@{}' + r'@{\hspace{4pt}}'.join('lrrrr') + '@{}',
            ["Estimator", "Cap", r"Agree / all (\%)", r"Wrong / all (\%)", r"Wrong / agree (\%)"],
            [(name, count(r.cap), _percent(r.agree), _percent(r.wrong_incidence),
              _percent(r.wrong_conditional)) for name, r in named], source)
    _tables(out, f"pairs_support_{slug}", "", r"@{}lrrrr@{}",
            ["Estimator", "Cap", "All pairs", "Agreeing pairs", "Wrong agreeing pairs"],
            [(name, *(count(x) for x in (r.cap, r.all_pairs, r.agree_pairs, r.wrong_agree_pairs)))
             for name, r in named], source)
    _tables(out, f"pairs_heterogeneity_{slug}", "", r"@{}lrrr@{}",
            ["Estimator", "Cap", r"Both wrong / all (\%)", r"Faithful--wrong / all (\%)"],
            [(name, count(r.cap), _percent(r.both_wrong), _percent(r.faithful_wrong))
             for name, r in named], source)