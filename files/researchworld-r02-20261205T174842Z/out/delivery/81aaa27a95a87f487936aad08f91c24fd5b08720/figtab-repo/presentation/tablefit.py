"""Measure stand-alone LaTeX table boxes at native ICML size; no manuscript build."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory


PREAMBLE = r"""\documentclass{article}
\usepackage{icml2027}
\usepackage{booktabs}
\begin{document}
\typeout{DISPLAY_LIVE=\the\textwidth}
\setbox2=\vbox{\printAffiliationsAndNotice{}}
"""


def check_widths(paths, venue):
    paths = tuple(paths)
    if not paths:
        raise ValueError("no tabular fragments supplied")
    venue = Path(venue).resolve()
    if not (venue / "icml2027.sty").is_file():
        raise ValueError(f"no official ICML style in {venue}")
    with TemporaryDirectory(prefix="simplex-table-boxes-") as tmp:
        work = Path(tmp)
        lines = [PREAMBLE]
        for i, path in enumerate(paths):
            name = f"box-{i}.tex"
            shutil.copyfile(path, work / name)
            lines.append(rf"\setbox0=\hbox{{\input{{{name}}}}}"
                         rf"\typeout{{DISPLAY_BOX_{i}=\the\wd0,\the\dimexpr\ht0+\dp0\relax}}")
        lines.append(r"\end{document}")
        (work / "widths.tex").write_text("\n".join(lines), encoding="utf-8")
        env = dict(os.environ, TEXINPUTS=f"{venue}{os.pathsep}")
        result = subprocess.run(["pdflatex", "-draftmode", "-no-shell-escape", "-halt-on-error",
                                 "-interaction=nonstopmode", "widths.tex"], cwd=work,
                                env=env, capture_output=True, text=True)
        if result.returncode:
            raise ValueError(f"fragment box measurement failed:\n{result.stdout[-3000:]}")
    live = re.search(r"^DISPLAY_LIVE=([0-9.]+)pt$", result.stdout, re.MULTILINE)
    values = re.findall(r"^DISPLAY_BOX_(\d+)=([0-9.]+)pt,([0-9.]+)pt$", result.stdout, re.MULTILINE)
    if live is None or [int(i) for i, _, _ in values] != list(range(len(paths))):
        raise ValueError("missing or malformed box measurements")
    max_width = float(live[1])
    measured = {str(path): {"width_tex_pt": float(w), "height_tex_pt": float(h)}
                for path, (_, w, h) in zip(paths, values, strict=True)}
    overflows = [name for name, dims in measured.items() if dims["width_tex_pt"] > max_width + .05]
    return {"live_width_tex_pt": max_width, "fragments": measured, "overflow": overflows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--venue", type=Path, default=Path("venue"))
    p.add_argument("fragments", type=Path, nargs="+")
    args = p.parse_args()
    result = check_widths(args.fragments, args.venue)
    print(json.dumps(result, indent=2))
    return int(bool(result["overflow"]))


if __name__ == "__main__":
    raise SystemExit(main())
