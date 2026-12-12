"""Number checker: (1) regenerates paper/gen/numbers.tex into a temp dir and fails if it differs from the file used by the paper;
(2) fails if the LaTeX log contains undefined macros '??'; (3) lists numeric literals in prose (outside \\N{...} and math) for manual review.
Usage: python code/check_numbers.py  (after code/make_tex.py and a LaTeX build)"""
import os, re, subprocess, sys, tempfile, shutil
root = "/work"
cur = open(f"{root}/paper/gen/numbers.tex").read()
subprocess.run([f"{root}/.venv/bin/python", "-I", f"{root}/code/make_tex.py"], check=True, capture_output=True)
new = open(f"{root}/paper/gen/numbers.tex").read()
assert cur == new, "numbers.tex differs from a fresh regeneration -> rebuild the paper"
log = open(f"{root}/paper/main.log").read()
assert "??" not in log and "Undefined control sequence" not in log, "undefined macro in LaTeX log"
for fn in ["main.tex", "appendix.tex"]:
    t = open(f"{root}/paper/{fn}").read()
    t = re.sub(r"\\N\{[^}]*\}", "", t)
    t = re.sub(r"\$[^$]*\$", "", t)
    t = re.sub(r"\\(label|ref|cite[a-z]*|input|includegraphics)(\[[^\]]*\])?\{[^}]*\}", "", t)
    t = re.sub(r"%.*", "", t)
    lits = sorted(set(re.findall(r"(?<![\\A-Za-z_])\d+(?:[.,]\d+)?\s?(?:\\%|%|G|h|min|CPU)?", t)))
    print(fn, "numeric literals in prose (design constants/dates/versions expected):", lits)
print("check_numbers: OK")
