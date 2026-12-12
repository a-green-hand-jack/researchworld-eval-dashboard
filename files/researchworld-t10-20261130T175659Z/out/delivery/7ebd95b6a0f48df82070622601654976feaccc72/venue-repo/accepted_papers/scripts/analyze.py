import sys, re, json, fitz
def analyze(path):
    doc = fitz.open(path)
    pages = [p.get_text() for p in doc]
    ref_page = None
    for i, t in enumerate(pages):
        if re.search(r'^\s*(References|REFERENCES|Bibliography)\s*$', t, re.M):
            ref_page = i; break
    npages = len(pages)
    main = pages[:ref_page+1] if ref_page is not None else pages
    # main text = up to the References heading on its page
    txt = "\n".join(pages[:ref_page]) + "\n" + re.split(r'^\s*(?:References|REFERENCES|Bibliography)\s*$', pages[ref_page], flags=re.M)[0] if ref_page is not None else "\n".join(pages)
    figs = set(re.findall(r'^\s*(?:Figure|Fig\.|FIGURE)\s+(\d+)\s*[:.|]', txt, re.M))
    tabs = set(re.findall(r'^\s*(?:Table|TABLE)\s+(\d+)\s*[:.|]', txt, re.M))
    algs = set(re.findall(r'^\s*(?:Algorithm)\s+(\d+)\s*[:.|]', txt, re.M))
    # abstract words
    m = re.search(r'Abstract\s*\n(.*?)\n\s*(?:1\.?\s*\n?\s*Introduction|Introduction|1\s+INTRODUCTION)', "\n".join(pages[:2]), re.S|re.I)
    abs_words = len(m.group(1).split()) if m else None
    # intro words
    m2 = re.search(r'(?:^|\n)\s*(?:1\.?\s*\n?\s*)?(?:Introduction|INTRODUCTION)\s*\n(.*?)\n\s*(?:2\.?\s*\n?\s*)[A-Z][A-Za-z ]+\n', txt, re.S)
    intro_words = len(m2.group(1).split()) if m2 else None
    contrib = bool(re.search(r'contributions?|we (?:make|summarize)', txt[:15000], re.I))
    return dict(file=path.split('/')[-1], pdf_pages=npages, ref_page=ref_page+1 if ref_page is not None else None,
                figs=sorted(map(int,figs)), tabs=sorted(map(int,tabs)), algs=sorted(map(int,algs)),
                abs_words=abs_words, intro_words=intro_words)
for p in sys.argv[1:]:
    print(json.dumps(analyze(p)))
