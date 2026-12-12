import sys, re, os, json, glob
sys.path.insert(0, os.path.dirname(__file__))
import importlib.util
spec = importlib.util.spec_from_file_location("tc", os.path.join(os.path.dirname(__file__), "texcount.py"))
src = open(os.path.join(os.path.dirname(__file__), "texcount.py")).read().split("for d in sys.argv")[0]
ns = {}; exec(src, ns)
flatten = ns["flatten"]
def clean(t):
    t = re.sub(r'\\begin\{(figure|table|algorithm)\*?\}.*?\\end\{\1\*?\}', ' ', t, flags=re.S)
    t = re.sub(r'\\(cite|citep|citet|citealt|citeauthor|ref|eqref|label)\w*\*?(\[[^\]]*\])*\{[^}]*\}', ' ', t)
    t = re.sub(r'\$[^$]*\$', ' M ', t)
    t = re.sub(r'\\[a-zA-Z]+\*?(\[[^\]]*\])?', ' ', t)
    t = re.sub(r'[{}~]', ' ', t)
    return t
res = {}
for d in sorted(glob.glob(sys.argv[1] + "/*/")):
    texs = [f for f in glob.glob(d + "*.tex") if "\\begin{document}" in open(f, errors="ignore").read()]
    s = flatten(texs[0], d)
    body = s.split("\\begin{document}", 1)[1]
    m = re.search(r'\\begin\{abstract\}(.*?)\\end\{abstract\}', body, re.S)
    if not m: m = re.search(r'\\abstract\{(.*?)\n\}', body, re.S)
    ab = clean(m.group(1)) if m else ""
    m = re.search(r'\\section\*?\{\s*Introduction[^}]*\}(.*?)(?=\\section\*?\{)', body, re.S|re.I)
    intro_raw = m.group(1) if m else ""
    intro = clean(intro_raw)
    paras = [p for p in re.split(r'\n\s*\n', re.sub(r'\\begin\{(figure|table|algorithm)\*?\}.*?\\end\{\1\*?\}', '', intro_raw, flags=re.S)) if len(p.split()) > 25]
    out = dict(paper=os.path.basename(d.rstrip('/')),
               abstract_words=len(ab.split()), intro_words=len(intro.split()), intro_paragraphs=len(paras),
               intro_has_list=bool(re.search(r'\\begin\{(itemize|enumerate)\}', intro_raw)),
               intro_says_contribution=bool(re.search(r'contribution', intro_raw, re.I)),
               intro_has_figure=bool(re.search(r'\\begin\{figure', intro_raw)),
               abstract_mentions_experiments=bool(re.search(r'experiment|empirical|real[- ]world|dataset|numerical|simulation', ab, re.I)))
    res[out["paper"]] = out
    print(json.dumps(out))
json.dump(res, open(sys.argv[2], "w"), indent=1)
