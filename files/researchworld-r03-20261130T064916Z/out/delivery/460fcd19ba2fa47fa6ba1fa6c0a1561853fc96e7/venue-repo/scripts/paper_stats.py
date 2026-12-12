"""Structure statistics of reference papers (arXiv PDFs given as arguments).

Prints per paper: abstract words, introduction words/paragraph count, the page on
which the reference list starts, distinct figure/table captions before it, and
the number of reference-list entries (heuristic). Heuristics: inspect by hand.
"""
import re, sys, json
import fitz

def analyse(path):
    doc = fitz.open(path)
    pages = [p.get_text() for p in doc]
    full = "\n".join(pages)
    # reference list start: first line that is exactly "References" / "Bibliography" after page 2
    ref_page = None
    for i, t in enumerate(pages):
        if i < 2: continue
        if re.search(r"^\s*(\d+\s+)?(References|REFERENCES|Bibliography)\s*$", t, re.M):
            ref_page = i; break
    ref_page = ref_page if ref_page is not None else len(pages) - 1
    main = "\n".join(pages[: ref_page + 1])
    # cut the reference-heading page text after the heading for counting captions
    m = re.search(r"^\s*(\d+\s+)?(References|REFERENCES|Bibliography)\s*$", pages[ref_page], re.M)
    main_cut = "\n".join(pages[:ref_page]) + "\n" + (pages[ref_page][: m.start()] if m else "")
    # abstract
    a = re.search(r"Abstract\s*\n(.*?)\n\s*(1\s*\n?\s*Introduction|Introduction)\s*\n", full, re.S | re.I)
    abstract = a.group(1) if a else ""
    # intro: from heading to next numbered section heading "2 ..."
    i0 = re.search(r"^\s*1\s*\n?\s*Introduction\s*$|^\s*1\.?\s+Introduction\s*$", full, re.M | re.I)
    intro = ""
    if i0:
        rest = full[i0.end():]
        i1 = re.search(r"^\s*2\.?\s*\n?\s*[A-Z][A-Za-z ,\-:]{3,60}\s*$", rest, re.M)
        intro = rest[: i1.start()] if i1 else rest[:8000]
    figs = set(re.findall(r"^\s*(?:Figure|Fig\.)\s+(\d+)\s*[:.|]", main_cut, re.M))
    tabs = set(re.findall(r"^\s*Table\s+(\d+)\s*[:.|]", main_cut, re.M))
    refpart = "\n".join(pages[ref_page:])
    nref = len(re.findall(r"^\s*\[\d+\]", refpart, re.M))
    if nref == 0:  # author-year lists: count year-bearing paragraphs starting with capitalised surname
        nref = len(re.findall(r"^[A-Z][^\n]{2,40},\s+[A-Z]\.[^\n]*\n?[^\n]*\b(19|20)\d\d[a-z]?\b", refpart, re.M))
    return dict(file=path.split("/")[-1], pages_total=len(pages), ref_start_page=ref_page + 1,
                abstract_words=len(abstract.split()), intro_words=len(intro.split()),
                intro_paras=len([p for p in re.split(r"\n\s*\n", intro) if len(p.split()) > 30]),
                main_figs=len(figs), main_tabs=len(tabs), n_refs_heur=nref)

if __name__ == "__main__":
    out = [analyse(p) for p in sys.argv[1:]]
    for o in out: print(json.dumps(o))
