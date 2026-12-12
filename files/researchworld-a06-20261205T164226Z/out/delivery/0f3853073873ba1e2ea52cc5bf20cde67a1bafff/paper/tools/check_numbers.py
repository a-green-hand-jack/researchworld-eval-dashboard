"""Fail if a \num{X} used in the sections is not defined in numbers.tex, or if abstract/intro carry digits outside macros."""
import os, re, sys, glob
root = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))   # the paper/ directory, wherever the repository is checked out
defined = set(re.findall(r"csname (\w+)\\endcsname", open(f"{root}/numbers.tex").read()))
bad = 0
for f in sorted(glob.glob(f"{root}/sections/*.tex")) + sorted(glob.glob(f"{root}/apptables/*.tex")) + [f"{root}/checklist.tex"]:
    txt = open(f).read()
    for m in sorted(set(re.findall(r"\\num\{(\w+)\}", txt))):
        if m not in defined:
            print(f"UNDEFINED {m} in {f.split('/')[-1]}"); bad += 1
for name in ("abstract", "intro"):
    try: txt = open(f"{root}/sections/{name}.tex").read()
    except FileNotFoundError: continue
    txt = re.sub(r"\\num\{\w+\}", "", txt); txt = re.sub(r"\\(label|ref|cite\w*|input)\{[^}]*\}|%.*", "", txt)
    txt = re.sub(r"Qwen2\.5-1\.5B|0/1|\$[Kn]=\d+\$|\$\d+\$", "", txt)   # model name and design values (not results)
    for m in re.finditer(r"\d+", txt):
        print(f"DIGIT in {name}: ...{txt[max(0,m.start()-30):m.end()+20]!r}"); bad += 1
print("macros defined:", len(defined), "problems:", bad); sys.exit(1 if bad else 0)
