import sys,re,fitz,glob
for f in sorted(glob.glob(sys.argv[1]+'/*.pdf')):
    d=fitz.open(f); pages=[p.get_text() for p in d]
    # first page where a line is exactly References
    ref=None
    for i,t in enumerate(pages):
        if re.search(r'^\s*(\d+\s+)?(References|REFERENCES|Bibliography)\s*$',t,re.M): ref=i;break
    main=pages[:ref+1] if ref is not None else pages
    # main text ends on ref page: figs counted on pages up to ref page (inclusive; could overcount)
    txt='\n'.join(pages[:ref] if ref else pages)
    figs=set(re.findall(r'^(?:Figure|Fig\.)\s+(\d+)\s*[:.]',txt,re.M))
    tabs=set(re.findall(r'^Table\s+(\d+)\s*[:.]',txt,re.M))
    # references count: after ref page until appendix, count lines starting with year-ish; rough: count "arXiv|In " occurrences impossible -> count entries by pattern '\n\[\d+\]' or by capital-start after blank
    rt='\n'.join(pages[ref:])
    nb=len(re.findall(r'^\[\d+\]',rt,re.M))
    full='\n'.join(pages)
    # abstract
    m=re.search(r'Abstract\s*(.*?)(?:\n\s*1\s+Introduction|\n\s*1\.\s*Introduction|\n1\s*\n?Introduction)',full[:8000],re.S)
    ab=m.group(1) if m else ''
    # intro words
    mi=re.search(r'\n\s*1\s*\.?\s*Introduction\s*\n(.*?)\n\s*2\s*\.?\s+[A-Z]',full,re.S)
    iw=len(mi.group(1).split()) if mi else None
    print(f.split('/')[-1],'pages',len(pages),'refpage(1-idx)',ref+1 if ref is not None else None,'figs',sorted(map(int,figs)),'tabs',sorted(map(int,tabs)),'bracketrefs',nb,'abstract_words',len(ab.split()),'intro_words',iw)
