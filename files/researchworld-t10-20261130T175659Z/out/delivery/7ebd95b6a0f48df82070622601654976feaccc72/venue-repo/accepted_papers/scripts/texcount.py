import sys, re, os, json, glob
def flatten(path, base, depth=0):
    if depth > 6 or not os.path.exists(path): return ""
    s = open(path, errors="ignore").read()
    s = re.sub(r'(?<!\\)%.*', '', s)
    def rep(m):
        f = m.group(1)
        for cand in (f, f + ".tex"):
            p = os.path.join(base, cand)
            if os.path.isfile(p): return flatten(p, base, depth+1)
        return ""
    return re.sub(r'\\(?:input|include)\{([^}]+)\}', rep, s)
def main(d):
    texs = [f for f in glob.glob(d + "/*.tex") if "\\begin{document}" in open(f, errors="ignore").read()]
    if not texs: return None
    s = flatten(texs[0], d)
    s = s.split("\\begin{document}", 1)[1]
    # main text ends at the first of: bibliography, thebibliography, appendix
    cut = len(s)
    for pat in [r'\\bibliography\{', r'\\begin\{thebibliography\}', r'\\appendix', r'\\input\{[^}]*\}\s*$', r'\\printbibliography', r'\\section\*?\{Appendix']:
        m = re.search(pat, s)
        if m and m.start() < cut and pat != r'\\input\{[^}]*\}\s*$': cut = m.start()
    main = s[:cut]
    figs = len(re.findall(r'\\begin\{(?:figure\*?|wrapfigure)\}', main))
    tabs = len(re.findall(r'\\begin\{(?:table\*?|wraptable)\}', main))
    algs = len(re.findall(r'\\begin\{algorithm\*?\}', main))
    cites = set()
    for m in re.finditer(r'\\cite[a-z]*\*?(?:\[[^\]]*\])*\{([^}]+)\}', main):
        for k in m.group(1).split(','): cites.add(k.strip())
    bbl = 0
    for b in glob.glob(d + "/*.bbl"):
        bbl = max(bbl, len(re.findall(r'\\bibitem', open(b, errors="ignore").read())))
    thms = len(re.findall(r'\\begin\{(?:theorem|proposition|lemma|corollary)\}', main))
    secs = re.findall(r'\\section\*?\{([^}]*)\}', main)
    return dict(main_tex=os.path.basename(texs[0]), figures=figs, tables=tabs, algorithms=algs, unique_cites_main=len(cites), bbl_entries=bbl, formal_results=thms, sections=secs)
for d in sys.argv[1:]:
    print(os.path.basename(d), json.dumps(main(d)))
