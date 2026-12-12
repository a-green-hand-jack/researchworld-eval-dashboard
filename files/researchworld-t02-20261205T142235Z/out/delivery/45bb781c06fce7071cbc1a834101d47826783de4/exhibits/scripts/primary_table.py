"""TeX body for prespecified primary decisions, from analysis contrast rows."""

from results_io import Interval, fixed, natural, number, one


CLOCKS = ("F", "G", "D", "F_plus_G", "F_minus_G")
OUTCOMES = {
    "F": r"Training-fit clock $\Delta F$",
    "G": r"Held-out clock $\Delta G$",
    "D": r"Signed gap $\Delta D$",
    "F_plus_G": r"Dominance: $\Delta F+\Delta G$",
    "F_minus_G": r"Dominance: $\Delta F-\Delta G$",
    "completed": r"Completed-delay risk (pp)",
}
TABULAR_START = r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}lrrl@{}}"
TABULAR_END = r"\end{tabular*}\par"


def value_tex(value, *, digits=1, signed=False):
    if value is None:
        return r"\textemdash{}"
    return f"${fixed(value, digits, signed=signed)}$"


def interval_tex(low, high, *, digits=1):
    if low is None and high is None:
        return r"\textemdash{}"
    if low is None or high is None:
        raise ValueError("cannot format a partially missing interval")
    return rf"$[{fixed(low, digits)},\;{fixed(high, digits)}]$"


def assert_shared(rows):
    keys = ("horizon", "allocated_n", "pair_present_n", "pair_full_n",
            "joint_F_n", "joint_G_n", "joint_both_clocks_n")
    for key in keys:
        if len({row[key] for row in rows}) != 1:
            raise ValueError(f"primary endpoints do not share the same {key}")


def render(contrasts, narrow_width, wide_width):
    def read(endpoint):
        return one(contrasts, wave="primary", rule="primary",
                   left_arm=f"native_{narrow_width}", right_arm=f"native_{wide_width}",
                   endpoint=endpoint)
    rows = {key: read(key) for key in (*CLOCKS, "completed")}
    assert_shared(rows.values())
    intervals = {key: Interval.from_result(row, exact_risk=(key == "completed")) for key, row in rows.items()}
    if all(intervals[key].estimate is not None for key in CLOCKS):
        f, g, d, fpg, fmg = (intervals[key].estimate for key in CLOCKS)
        if max(abs(d-(g-f)), abs(fpg-(f+g)), abs(fmg-(f-g))) > 1e-8:
            raise ValueError("primary paired estimates do not satisfy the clock identities")
    margin = number(rows["G"], "margin")
    if margin is not None and margin <= 0:
        raise ValueError("held-out negligibility margin must be positive")
    # The source uses a strict interval criterion. The margin is a reference,
    # not a decision computed from the rounded table values.
    margin_label = (r"Within $\pm" + f"{margin:g}$") if margin is not None else "Margin not set"
    reference = (r"Upper $<-10$", margin_label, r"Lower $>10$", r"Upper $<0$", r"Upper $<0$", r"\textemdash{}")
    out = [TABULAR_START, r"\toprule", r"Contrast & Mean & 95\% interval & Timing criterion\\", r"\midrule"]
    for key, criterion in zip(rows, reference, strict=True):
        if key == "completed":
            out.append(r"\addlinespace")
        iv = intervals[key]
        out.append(" & ".join((OUTCOMES[key], value_tex(iv.estimate, signed=True), interval_tex(iv.low, iv.high), criterion)) + r" \\")
    denom_row = rows["F"]
    risk_row = rows["completed"]
    allocated = natural(denom_row, "allocated_n")
    full = natural(denom_row, "pair_full_n")
    present = natural(denom_row, "pair_present_n")
    if not 0 <= full <= present == allocated:
        raise ValueError("primary ledger is not fully represented")
    horizon = natural(denom_row, "horizon")
    joint_f = natural(denom_row, "joint_F_n")
    joint_g = natural(denom_row, "joint_G_n")
    joint_both = natural(denom_row, "joint_both_clocks_n")
    if not 0 <= joint_both <= min(joint_f, joint_g) <= max(joint_f, joint_g) <= allocated:
        raise ValueError("invalid joint event counts")
    wide_only = natural(risk_row, "wide_only_n")
    narrow_only = natural(risk_row, "narrow_only_n")
    if wide_only + narrow_only > full:
        raise ValueError("discordant counts exceed evaluable support")
    out += [r"\bottomrule", TABULAR_END, r"\smallskip", r"{\small",
            f"Width {wide_width} minus {narrow_width}; timing in updates, risk in percentage points (pp).",
            rf"$H={horizon:,}$ updates; {full}/{allocated} blocks with full follow-up in both arms.",
            f"Jointly observed: fitting {joint_f}/{allocated}, held-out passage {joint_g}/{allocated}, both clocks {joint_both}/{allocated}.",
            f"Completed-delay discordance: wider only {wide_only}, narrower only {narrow_only}.",
            "Timing intervals are paired block-bootstrap; risk interval is conservative exact.",
            "Held-out negligibility also requires the prespecified coverage condition."]
    if full != allocated:
        defined = []
        for key, label in zip(("F", "G", "D", "completed"), ("fit", "held-out", "gap", "risk (pp)"), strict=True):
            lo, hi = (number(rows[key], f"mean_bound_{bound}") for bound in ("low", "high"))
            if key == "completed" and lo is not None and hi is not None:
                lo, hi = 100 * lo, 100 * hi
            defined.append(f"{label} {interval_tex(lo, hi)}")
        out.append("Missing-follow-up bounds for all blocks (not confidence intervals): " + "; ".join(defined) + ".")
    out.append(r"\par}")
    return "\n".join(out) + "\n"
