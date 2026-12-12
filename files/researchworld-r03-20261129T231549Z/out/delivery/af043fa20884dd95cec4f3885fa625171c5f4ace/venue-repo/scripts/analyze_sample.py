"""Measure how sampled NeurIPS papers are written, from their arXiv LaTeX source and PDF.
Usage: analyze_sample.py CACHE_DIR OUT_CSV
Source (main body = text before the first \\appendix / bibliography):
  abstract words, introduction words, figures and tables (float environments), algorithms,
  section titles of the main body, number of bibliography entries (\\bibitem in .bbl, else cited .bib keys).
PDF: pages; main-text length in pages = pages before the References heading plus the fraction of the
  page above it (9 in text height); style footer on page 1 (conference name if the arXiv version is camera-ready)."""
import csv, gzip, io, os, re, sys, tarfile
import pymupdf

cache, out = sys.argv[1], sys.argv[2]
ids = list(csv.DictReader(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "sample_ids.csv"))))

def read_sources(path):
    data = open(path, "rb").read()
    files = {}
    try:
        tf = tarfile.open(fileobj=io.BytesIO(data))
        for m in tf.getmembers():
            if m.isfile() and m.name.endswith((".bbl", ".bib", ".tex")):
                files[m.name] = tf.extractfile(m).read().decode("utf8", "ignore")
    except tarfile.ReadError:
        try:
            files["main.tex"] = gzip.decompress(data).decode("utf8", "ignore")
        except Exception:
            pass
    return files

def strip_comments(t):
    return re.sub(r"(?<!\\)%.*", "", t)

def inline(files, name, seen=()):
    t = strip_comments(files[name])
    def rep(m):
        cand = m.group(1).strip()
        for k in files:
            if k.endswith(".tex") and (k == cand or k == cand + ".tex" or k.endswith("/" + cand) or k.endswith("/" + cand + ".tex")):
                if k not in seen:
                    return inline(files, k, seen + (name,))
        return ""
    return re.sub(r"\\(?:input|include|subfile)\{([^}]*)\}", rep, t)

def find_main(files):
    best = None
    for k, t in files.items():
        if k.endswith(".tex") and r"\documentclass" in t and r"\begin{document}" in t:
            if best is None or len(t) > len(files[best]):
                best = k
    return best

def words(t):
    t = re.sub(r"\\(?:cite\w*|ref|eqref|cref|Cref|label)\*?(?:\[[^\]]*\])*\{[^}]*\}", " ", t)
    t = re.sub(r"\$[^$]*\$", " m ", t)
    t = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", t)
    t = re.sub(r"[{}\\]", " ", t)
    return len(t.split())

rows = []
for r in ids:
    a = r["arxiv_id"]
    pdfp, tarp = f"{cache}/{a}.pdf", f"{cache}/{a}.tar"
    row = dict(arxiv_id=a, year=r["neurips_year"], theme=r["theme"])
    doc = pymupdf.open(pdfp) if os.path.exists(pdfp) else None
    if doc:
        first = doc[0].get_text()
        foot = re.search(r"(\d+(?:st|nd|rd|th) Conference on Neural Information Processing Systems[^\n]*)", first)
        row["pdf_pages_total"] = len(doc)
        row["pdf_footer_neurips"] = foot.group(1)[:60] if foot else ""
        row["datasets_track_footer"] = "Datasets and Benchmarks" in first
        # main-text length from the References heading
        mp = ""
        for i, p in enumerate(doc):
            if i == 0:
                continue
            hit = None
            for b in p.get_text("blocks"):
                if re.fullmatch(r"\s*(?:\d+\s+)?(References|REFERENCES|Bibliography)\s*", b[4]):
                    hit = b
                    break
            if hit:
                frac = max(0.0, min(1.0, (hit[1] - 72) / 648))
                mp = round(i + frac, 2)
                break
        row["main_pages"] = mp
    if os.path.exists(tarp):
        files = read_sources(tarp)
        mn = find_main(files)
        if mn:
            full = inline(files, mn)
            body = full.split(r"\begin{document}", 1)[-1]
            cut = len(body)
            for pat in [r"\\appendix", r"\\bibliography\{", r"\\begin\{thebibliography\}", r"\\printbibliography", r"\\section\*?\{(?:References|Bibliography)\}"]:
                m = re.search(pat, body)
                if m:
                    cut = min(cut, m.start())
            main = body[:cut]
            ab = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", body, re.S)
            row["abstract_words"] = words(ab.group(1)) if ab else ""
            intro = re.search(r"\\section\*?\{[^}]*Introduction[^}]*\}(.*?)(?=\\section\*?\{)", main, re.S)
            row["intro_words"] = words(intro.group(1)) if intro else ""
            row["figures"] = len(re.findall(r"\\begin\{(?:figure|wrapfigure|SCfigure)\*?\}", main))
            row["tables"] = len(re.findall(r"\\begin\{(?:table|wraptable)\*?\}", main))
            row["algorithms"] = len(re.findall(r"\\begin\{algorithm\*?\}", main))
            secs = re.findall(r"\\section\*?\{([^}]*)\}", main)
            row["n_sections"] = len(secs)
            row["related_work_in_main"] = any(re.search(r"related|background|prior", s, re.I) for s in secs)
            row["limitations_section"] = any(re.search(r"limitation|discussion|conclusion", s, re.I) for s in secs)
            n_bbl = sum(len(re.findall(r"\\bibitem", t)) for k, t in files.items() if k.endswith(".bbl"))
            if n_bbl:
                row["bib_entries"] = n_bbl
            else:
                bib = "\n".join(t for k, t in files.items() if k.endswith(".bib"))
                keys = set(re.findall(r"@\w+\{([^,\s]+),", bib))
                cited = set()
                for m in re.finditer(r"\\cite\w*(?:\[[^\]]*\])*\{([^}]*)\}", full):
                    cited.update(x.strip() for x in m.group(1).split(","))
                row["bib_entries"] = len(keys & cited) if keys else ""
            row["main_words"] = words(main)
            # how the front matter is written
            row["abstract_has_number"] = bool(ab and re.search(r"\d", re.sub(r"\\[a-zA-Z]+|\$[^$]*\$", "", ab.group(1))))
            it = intro.group(1) if intro else ""
            row["intro_paragraphs"] = len([x for x in re.split(r"\n\s*\n", re.sub(r"\\begin\{(figure|table)\*?\}.*?\\end\{\1\*?\}", "", it, flags=re.S)) if len(x.split()) > 25]) if it else ""
            row["intro_citations"] = len(re.findall(r"\\cite\w*", it)) if it else ""
            row["intro_contribution_list"] = bool(re.search(r"\\begin\{(itemize|enumerate)\}", it)) and bool(re.search(r"contribut", it, re.I)) if it else ""
            row["intro_says_contribution"] = bool(re.search(r"contribut", it, re.I)) if it else ""
            fpos = re.search(r"\\begin\{figure\*?\}", main)
            s2 = re.search(r"\\section\*?\{", main[(intro.end() if intro else 0):]) if intro else None
            row["figure1_in_intro_or_before_sec2"] = bool(fpos and intro and fpos.start() < intro.end()) if intro else ""
            row["says_limitation_in_main"] = bool(re.search(r"limitation", main, re.I))
            row["has_limitation_heading"] = bool(re.search(r"\\(?:sub)*(?:section|paragraph)\*?\{[^}]*[Ll]imitation", main))
            row["theorem_in_main"] = bool(re.search(r"\\begin\{(theorem|proposition|lemma)", main, re.I))
            row["error_bars_words"] = bool(re.search(r"confidence interval|standard error|standard deviation|error bar|bootstrap|\bseeds?\b", main, re.I))
    rows.append(row)
fields = []
for r in rows:
    for k in r:
        if k not in fields:
            fields.append(k)
w = csv.DictWriter(open(out, "w", newline=""), fieldnames=fields)
w.writeheader(); w.writerows(rows)
print(len(rows), "papers")
