"""Small native booktabs fragments for coverage/burden and scope ledgers."""

from .common import format_interval, format_pct
from .native import NATIVE_METHOD, WORLDS, select_policy
from .nominal import ABSOLUTE


FULL_METHODS = ABSOLUTE | {"count_aware": "Count-aware ranks"}
SHIFT_TARGETS = ("Reference", "Face 1 extreme", "Face 2 extreme", "Rare extreme")


def fragment(headers, groups):
    """Groups are (raw LaTeX title or empty string, rows of rendered cells)."""
    n = len(headers)
    lines = [r"\begingroup\small\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular}{@{}l" + "r" * (n - 1) + r"@{}}", r"\toprule",
             " & ".join(headers) + r" \\"]
    for heading, rows in groups:
        lines.append(r"\midrule")
        if heading:
            lines.append(rf"\multicolumn{{{n}}}{{@{{}}l}}{{\textbf{{{heading}}}}} \\")
        for row in rows:
            if len(row) != n:
                raise ValueError("supplement row width differs from its header")
            lines.append(" & ".join(row) + r" \\")
    return "\n".join([*lines, r"\bottomrule", r"\end{tabular}", r"\endgroup", ""])


def _fmt(row, *fields, signed=False, digits=1):
    return [format_interval(row.interval(f), signed=signed, tex=True, digits=digits) for f in fields]


def nominal_atlas(policy):
    """All 18 nominal focal-radius settings, without averaging across mechanisms."""
    out = {}
    specs = (
        ("coverage", ("Reference", "Face 1", "Face 2", "Rare"), ("reference", "c0", "c1", "c2")),
        ("burden", ("Worst coverage", "Equal burden", "Prevalence burden"), ("robust", "burden", "repriced")),
        ("volume", ("Face 1", "Face 2", "Rare"), ("v0", "v1", "v2")),
    )
    for world in WORLDS:
        for stem, headers, fields in specs:
            groups = []
            for n in (100, 225, 800):
                rows = [[label, *_fmt(select_policy(policy, world, n, m, 90, 30, 30), *fields)]
                        for m, label in FULL_METHODS.items()]
                groups.append((f"{n} calibration cases", rows))
            out[f"tables/app_{stem}_{world}.tex"] = fragment(("Policy", *headers), groups)
    return out


def shift_audit(iid, within):
    """Independent in-family audits and the separate assumption-violation check."""
    out = {}
    for world in ("weak_diffuse", "weak_concentrated"):
        groups = []
        for n in (225, 800):
            rows = []
            for m, label in FULL_METHODS.items():
                native = NATIVE_METHOD.get(m, m)
                rho = -1 if m in {"strict", "pooled_density", "pooled_tv", "two_stage"} else 30
                iv = [_fmt(iid.select(world, n, native, 90, rho, g), "iid_minus_stratified", signed=True)[0]
                      for g in range(4)]
                rows.append((label, *iv))
            groups.append((f"{n} calibration cases", rows))
        out[f"tables/app_independent_{world}.tex"] = fragment(("Policy", *SHIFT_TARGETS), groups)
    rows = []
    for m, label in FULL_METHODS.items():
        native = NATIVE_METHOD.get(m, m)
        rho = -1 if m in {"strict", "pooled_density", "pooled_tv", "two_stage"} else 30
        r = within.select("weak_concentrated", 800, native, 90, rho, 30)
        rows.append((label, *_fmt(r, "invariant", "shifted"),
                     *_fmt(r, "shift_minus_invariant", "rare_face_coverage_change", signed=True)))
    return out | {"tables/app_within_face.tex": fragment(
        ("Policy", "Invariant (\\%)", "Shifted (\\%)", "Extreme gap (pp)", "Rare gap (pp)"), [("", rows)])}


def _material_gap(iv):
    # Do not round an endpoint to the 2 pp materiality threshold when the
    # stored bound is on one side: this matters even for a resolved sign.
    digits = 1
    for value in (iv.lower, iv.upper):
        if value is not None and abs(value) != .02:
            while digits < 3 and round(100 * abs(value), digits) == 2.0:
                digits += 1
    return format_interval(iv, signed=True, tex=True, digits=digits)


def matched_gaps(table):
    """Report the primary comparison without equating attained coverages."""
    rows = []
    labels = {"strict": "Strict", "weighted_raw": "Raw union", "weighted_offset": "Offset union"}
    out = {}
    for world in WORLDS:
        groups = []
        for n in (100, 225, 800):
            rows = []
            for m, comp in (("quota", "strict"), ("quota", "weighted_raw"),
                            ("quota", "weighted_offset"), ("weighted_offset", "weighted_raw")):
                cells = []
                for r in (.90, .92):
                    rec = table.select(world, n, m, comp, r, 30)
                    a, b = rec.raw("support_method"), rec.raw("support_comparator")
                    codes = {"verified": "V", "unverified": "U", "point_infeasible": "P",
                             "optimistic_infeasible": "I"}
                    if rec.flag("both_verified") != (a == b == "verified"):
                        raise ValueError("joint support contradicts policy-family support flags")
                    equal = rec.flag("both_pessimistic_within_equal_slack")
                    if equal and (a, b) != ("verified", "verified"):
                        raise ValueError("equal-slack flag requires pessimistic support for both solutions")
                    cells.extend((_material_gap(rec.interval("gap")), f"{codes[a]}/{codes[b]}" + ("*" if equal else "")))
                label = "Quota" if m == "quota" else labels[m]
                rows.append((f"{label} $-$ {labels[comp]}", *cells))
            groups.append((f"{n} calibration cases", rows))
        out[f"tables/app_matched_{world}.tex"] = fragment(
            ("Comparison", "90\\% gap (pp)", "Support", "92\\% gap (pp)", "Support"), groups)
    return out


def integration_checks(mc):
    out = {}
    names = {"test": "Test cases per face", "probe": "Volume probes per face and context"}
    for world in ("weak_diffuse", "weak_concentrated"):
        for n in (225, 800):
            groups = []
            for kind, lo, hi in (("test", 1024, 4096), ("test", 4096, 16384), ("probe", 2048, 4096)):
                rows = []
                for m, label in FULL_METHODS.items():
                    native = NATIVE_METHOD.get(m, m)
                    rho = -1 if m in {"strict", "pooled_density", "pooled_tv", "two_stage"} else 30
                    rec = mc.select(world, n, native, 90, rho, 30, kind, lo, hi)
                    rows.append((label, *_fmt(rec, "fixed_delta", "realized_delta", "burden_delta",
                                              signed=True, digits=2)))
                groups.append((f"{names[kind]}: {hi:,} minus {lo:,}", rows))
            out[f"tables/app_mc_{world}_{n}.tex"] = fragment(
                ("Policy", "Worst coverage (pp)", "Realized mean (pp)", "Burden (pp)"), groups)
    return out
