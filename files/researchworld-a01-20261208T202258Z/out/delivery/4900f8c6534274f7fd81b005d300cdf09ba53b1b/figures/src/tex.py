"""Small helpers to write LaTeX table fragments (booktabs, no vertical rules, 8 pt)."""
import common


def num(x, nd=1):
    if x is None or x != x:
        return "--"
    if abs(x) < 0.05 and x != 0:
        return f"{x:.2f}"
    if x == 0:
        return "0"
    if abs(x) >= 100:
        return f"{x:.0f}"
    return f"{x:.{nd}f}"


def sgn(s):
    return s.replace("-", "$-$")


def ci(lo, hi, nd=2):
    return sgn(f"[{lo:.{nd}f}, {hi:.{nd}f}]")


def write(name, body):
    common.OUT.mkdir(parents=True, exist_ok=True)
    (common.OUT / f"{name}.tex").write_text(body)
