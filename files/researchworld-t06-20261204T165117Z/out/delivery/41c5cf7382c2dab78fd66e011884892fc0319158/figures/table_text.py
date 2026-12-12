"""Text escaping and compact number strings for generated LaTeX fragments."""

_TEX = str.maketrans({
    "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
    "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}", "–": "--", "—": "---", "−": "-",
})


def tex_text(value: str) -> str:
    return " ".join(value.split()).translate(_TEX)


def percent(value: float) -> str:
    """Format a fraction as percent, without hiding a small nonzero as zero."""
    result = f"{100 * value:.3f}".rstrip("0").rstrip(".")
    if result == "0" and value > 0:
        return r"$<0.001$"
    return result