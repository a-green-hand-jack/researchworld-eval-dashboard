"""Check that every \\V{key} used in the paper sources is defined in paper/numbers.tex."""
import re, os, sys
P = "/work/paper/"
t = open(P + "main.tex").read() + "".join(open(P + "tables/" + f).read() for f in os.listdir(P + "tables"))
keys = set(re.findall(r"\\V\{([^}]*)\}", t))
defined = set(re.findall(r"csname v:([^\\]*)\\endcsname", open(P + "numbers.tex").read()))
miss = sorted(k for k in keys if k not in defined)
print("macros used:", len(keys), "missing:", miss)
sys.exit(1 if miss else 0)
