"""Structure statistics of the main text of arXiv LaTeX sources (directories as arguments).

Flattens \\input/\\include from the main file (the .tex holding \\begin{document}),
cuts at the first \\bibliography/\\begin{thebibliography}/\\appendix/\\bibliographystyle
and reports: abstract words, introduction words and paragraphs, whether the
introduction holds an itemize/enumerate list (contribution list), main-text figure/table
environments (starred and wrap variants included; subfigures not counted separately),
\\bibitem count of the .bbl (0 when none), and the numbered section titles.
"""
import re, sys, os, glob, json

def flat(path, base, depth=0):
    try: s = open(path, errors="ignore").read()
    except OSError: return ""
    s = re.sub(r"(?<!\\)%.*", "", s)
    def rep(m):
        f = m.group(2).strip()
        for cand in (f, f + ".tex"):
            for b in (base, os.path.dirname(path)):
                p = os.path.join(b, cand)
                if os.path.isfile(p) and depth < 6: return flat(p, base, depth + 1)
        return ""
    return re.sub(r"\\(input|include)\{([^}]*)\}", rep, s)

def words(s):
    s = re.sub(r"\\(cite[a-z]*|ref|eqref|label)\{[^}]*\}", "", s)
    s = re.sub(r"\$[^$]*\$", "X", s)
    s = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", s)
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]*", s))

def analyse(d):
    d = d.rstrip("/")
    mains = [f for f in glob.glob(d + "/**/*.tex", recursive=True)
             if "\\begin{document}" in open(f, errors="ignore").read()]
    if not mains: return dict(dir=os.path.basename(d), error="no main")
    s = flat(mains[0], os.path.dirname(mains[0]))
    cut = re.search(r"\\bibliography\{|\\begin\{thebibliography\}|\\appendix|\\bibliographystyle", s)
    body = s[: cut.start()] if cut else s
    ab = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", s, re.S)
    secs = [(m.start(), m.group(1).strip()) for m in re.finditer(r"\\section\*?\{([^}]*)\}", body)]
    intro = ""
    for k, (pos, t) in enumerate(secs):
        if "introduction" in t.lower():
            end = secs[k + 1][0] if k + 1 < len(secs) else len(body)
            intro = body[pos:end]; break
    bbl = glob.glob(d + "/**/*.bbl", recursive=True)
    nb = open(bbl[0], errors="ignore").read().count("\\bibitem") if bbl else 0
    return dict(dir=os.path.basename(d),
        abstract_words=words(ab.group(1)) if ab else None,
        intro_words=words(intro), intro_paras=len([p for p in re.split(r"\n\s*\n", intro) if words(p) > 25]),
        intro_has_list=bool(re.search(r"\\begin\{(itemize|enumerate)\}", intro)),
        main_figs=len(re.findall(r"\\begin\{(figure\*?|wrapfigure)\}", body)),
        main_tabs=len(re.findall(r"\\begin\{(table\*?|wraptable)\}", body)),
        bibitems=nb, sections=[t for _, t in secs])

if __name__ == "__main__":
    for d in sorted(sys.argv[1:]): print(json.dumps(analyse(d)))
