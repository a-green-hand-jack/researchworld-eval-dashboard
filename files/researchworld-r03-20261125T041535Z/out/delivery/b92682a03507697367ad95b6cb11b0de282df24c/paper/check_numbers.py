"""Checks that the numbers of the paper come from the result files.

1. Regenerates generated/numbers.tex from ../results and ../tables and fails if the committed file differs.
2. Fails if a \\num{} or \\ci{} key used in the sources is not defined there.
3. Lists digits typed by hand in the abstract and the introduction (outside macros, math and citations); there must be none other than those in the allowed list.
Run: python3 -I paper/check_numbers.py
"""
import re, subprocess, sys, pathlib

here = pathlib.Path(__file__).resolve().parent
gen = here / "generated" / "numbers.tex"
before = gen.read_text()
subprocess.run([sys.executable, "-I", str(here / "make_numbers.py")], check=True, stdout=subprocess.DEVNULL)
after = gen.read_text()
bad = 0
if before != after:
    print("numbers.tex was stale; regenerated (commit it)")
    bad += 1
defined = set(re.findall(r"csname num@([^\\]+)\\endcsname", after))
srcs = list(here.glob("sections/*.tex")) + [here / "appendix.tex", here / "checklist.tex", here / "main.tex"]
for f in srcs:
    for key in re.findall(r"\\(?:num|ci)\{([^}]+)\}", f.read_text()):
        if key not in defined:
            print(f"{f.name}: undefined key {key}")
            bad += 1
allowed = {"1", "10", "0", "4", "16"}
for name in ("abstract.tex", "introduction.tex"):
    t = (here / "sections" / name).read_text()
    t = re.sub(r"\\(?:num|ci|label|ref|citep|citet)\{[^}]*\}|\$[^$]*\$|\\Section~\\ref\{[^}]*\}", "", t)
    for m in re.finditer(r"\d+(?:\.\d+)?", t):
        if m.group() not in allowed:
            print(f"{name}: literal number {m.group()} near: {t[max(0, m.start()-30):m.end()+20]!r}")
            bad += 1
print("ok" if not bad else f"{bad} problem(s)")
sys.exit(1 if bad else 0)
