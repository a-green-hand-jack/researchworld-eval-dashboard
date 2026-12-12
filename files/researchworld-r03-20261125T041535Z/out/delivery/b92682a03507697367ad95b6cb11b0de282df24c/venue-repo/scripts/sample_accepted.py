"""Measure how accepted NeurIPS 2024 main-track papers are laid out.

Usage: python3 -I sample_accepted.py SEL_JSON OUT_DIR
SEL_JSON lists [relative proceedings url, title] pairs (written by select_sample.py).
Downloads each camera-ready PDF into OUT_DIR/pdf and writes OUT_DIR/stats.csv.
"""
import csv, json, os, re, sys, time, urllib.request
import pymupdf as fitz

BASE = "https://proceedings.neurips.cc"


def fetch(url, path):
    if os.path.exists(path):
        return
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=90) as r:
                open(path, "wb").write(r.read())
            return
        except Exception as e:  # retry
            err = e
            time.sleep(3)
    raise err


def analyse(path):
    doc = fitz.open(path)
    pages = [p.get_text() for p in doc]
    n = len(pages)
    # first page whose text has a standalone References heading (last such page before appendix)
    ref_page = None
    for i, t in enumerate(pages):
        if re.search(r"^\s*(References|REFERENCES|Bibliography)\s*$", t, re.M):
            ref_page = i
            break
    if ref_page is None:
        ref_page = n - 1
    # the main text ends on the page of the References heading; count a page as full main-text page only if
    # the heading is not at its top (text before it counts as main text)
    t = pages[ref_page]
    m = re.search(r"^\s*(References|REFERENCES|Bibliography)\s*$", t, re.M)
    frac = m.start() / max(len(t), 1)
    main_pages = round(ref_page + frac, 1)  # pages of main text, incl. the fraction before the References heading
    main = "".join(pages[:ref_page]) + (t[: m.start()] if m else t)
    figs = set(re.findall(r"^\s*(?:Figure|Fig\.)\s+(\d+)\s*[:.]", main, re.M))
    tabs = set(re.findall(r"^\s*Table\s+(\d+)\s*[:.]", main, re.M))
    # abstract: text between "Abstract" and the first "1 Introduction"
    first = pages[0]
    a = re.search(r"Abstract\s*(.*?)\n\s*1\s+Introduction", "\n".join(pages[:2]), re.S | re.I)
    abstract = a.group(1) if a else ""
    abs_words = len(abstract.split())
    i = re.search(r"\n\s*1\s+Introduction\s*\n(.*?)\n\s*2\s+[A-Z]", main, re.S)
    intro_words = len(i.group(1).split()) if i else 0
    # reference entries: numeric style [n] or count of lines starting entries with a 4-digit year
    refs_text = "\n".join(pages[ref_page:])
    rm = re.search(r"^\s*(References|REFERENCES|Bibliography)\s*$", refs_text, re.M)
    refs_text = refs_text[rm.end():] if rm else refs_text
    # stop at appendix / checklist
    stop = re.search(r"^\s*(A\s+Appendix|Appendix|A\s+[A-Z][a-z]+.*\n|NeurIPS Paper Checklist)", refs_text, re.M)
    nums = [int(x) for x in re.findall(r"^\s*\[(\d+)\]\s", refs_text, re.M)]
    n_refs = max(nums) if nums else None
    return dict(pages_total=n, main_pages_approx=main_pages, ref_heading_page=ref_page + 1,
                heading_pos_on_page=round(frac, 2), figures=len(figs), tables=len(tabs),
                abstract_words=abs_words, intro_words=intro_words, refs=n_refs,
                refs_numeric_style=bool(nums))


def main(sel, out):
    os.makedirs(os.path.join(out, "pdf"), exist_ok=True)
    sel = json.load(open(sel))
    rows = []
    for k, (u, title) in enumerate(sel):
        pdf = BASE + u.replace("/hash/", "/file/").replace("Abstract-Conference.html", "Paper-Conference.pdf")
        path = os.path.join(out, "pdf", f"p{k:02d}.pdf")
        try:
            fetch(pdf, path)
            r = analyse(path)
        except Exception as e:
            r = dict(error=str(e)[:80])
        r.update(idx=k, title=title, url=BASE + u)
        rows.append(r)
        print(k, r.get("figures"), r.get("tables"), r.get("refs"), title[:60], flush=True)
    keys = ["idx", "title", "url", "pages_total", "main_pages_approx", "ref_heading_page", "heading_pos_on_page",
            "figures", "tables", "abstract_words", "intro_words", "refs", "refs_numeric_style", "error"]
    with open(os.path.join(out, "stats.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
