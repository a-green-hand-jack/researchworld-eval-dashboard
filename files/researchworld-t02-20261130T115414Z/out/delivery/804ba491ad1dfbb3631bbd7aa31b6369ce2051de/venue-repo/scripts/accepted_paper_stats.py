import sys,re,fitz
for f in sys.argv[1:]:
    d=fitz.open(f); n=len(d)
    texts=[p.get_text() for p in d]
    # references page: first page with line exactly 'References' (after page 3)
    ref=None
    for i,t in enumerate(texts):
        if i>=3 and re.search(r'^\s*(References|REFERENCES|Bibliography)\s*$',t,re.M): ref=i;break
    main=texts[:ref+1] if ref is not None else texts
    mt="\n".join(main)
    figs=set(re.findall(r'^\s*(?:Figure|FIGURE|Fig\.)\s+(\d+)\s*[:.]',mt,re.M))
    tabs=set(re.findall(r'^\s*(?:Table|TABLE)\s+(\d+)\s*[:.]',mt,re.M))
    # abstract
    m=re.search(r'(?:Abstract|ABSTRACT)\s*\n(.*?)\n\s*(?:1\s+|1\.\s*)?(?:Introduction|INTRODUCTION)',texts[0],re.S)
    ab=len(m.group(1).split()) if m else None
    # intro words: from Introduction to next numbered '2 ' section heading
    full="\n".join(texts)
    mi=re.search(r'\n\s*1\.?\s*\n?\s*(?:Introduction|INTRODUCTION)\s*\n(.*?)\n\s*2\.?\s*\n?\s*[A-Z][A-Za-z ]+\n',full,re.S)
    il=len(mi.group(1).split()) if mi else None
    # bib count: numbered or by arXiv/year patterns after refs
    rt="\n".join(texts[ref:]) if ref is not None else ""
    ri=rt.find('References') if rt else -1
    rt=rt[ri:] if ri>=0 else rt
    # crude: count lines with a 4-digit year in 19xx/20xx near 'et al' not accurate; count '(19|20)\d\d\.' sentence ends
    cnt=len(re.findall(r'\b(?:19|20)\d\d[a-z]?\.\s*\n?',rt))
    print(f, 'pages',n,'refs_start_page',None if ref is None else ref+1,'figs',sorted(map(int,figs)),'tabs',sorted(map(int,tabs)),'abs_words',ab,'intro_words',il,'bib~',cnt)
