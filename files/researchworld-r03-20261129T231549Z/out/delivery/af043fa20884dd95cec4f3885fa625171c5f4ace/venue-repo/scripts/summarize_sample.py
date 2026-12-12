"""Summarise data/sample_measurements.csv: medians and quartiles over the 'conference-length' core set.
Core = arXiv version whose main text is 8.5-10.5 pages (camera-ready length) and which is not a Datasets & Benchmarks paper.
Usage: summarize_sample.py CSV"""
import csv, sys
import numpy as np
rows = list(csv.DictReader(open(sys.argv[1])))
def num(r, k):
    try:
        return float(r[k])
    except (KeyError, ValueError):
        return None
def core(r):
    m = num(r, "main_pages")
    return m is not None and 8.5 <= m <= 10.5 and r["datasets_track_footer"] != "True"
def stats(sub, label):
    print(f"\n{label}: n={len(sub)}")
    for k in ["main_pages", "abstract_words", "intro_words", "figures", "tables", "algorithms", "bib_entries", "n_sections"]:
        v = [num(r, k) for r in sub if num(r, k) is not None]
        if v:
            q1, med, q3 = np.percentile(v, [25, 50, 75])
            print(f"  {k:15s} n={len(v):2d} median={med:6.1f}  IQR=[{q1:5.1f},{q3:5.1f}]  min={min(v):.0f} max={max(v):.0f}")
    ft = [num(r, "figures") + num(r, "tables") for r in sub if num(r, "figures") is not None and num(r, "tables") is not None]
    if ft:
        print(f"  figures+tables  median={np.median(ft):.1f} IQR=[{np.percentile(ft,25):.1f},{np.percentile(ft,75):.1f}]")
    for k in ["intro_paragraphs", "intro_citations", "main_words"]:
        v = [num(r, k) for r in sub if num(r, k) is not None]
        if v:
            print(f"  {k:15s} n={len(v):2d} median={np.median(v):6.1f}  IQR=[{np.percentile(v,25):5.1f},{np.percentile(v,75):5.1f}]")
    for k in ["abstract_has_number", "intro_says_contribution", "intro_contribution_list", "figure1_in_intro_or_before_sec2", "says_limitation_in_main", "has_limitation_heading", "theorem_in_main", "error_bars_words"]:
        v = [r[k] == "True" for r in sub if r.get(k, "") != ""]
        if v:
            print(f"  {k:32s} {sum(v)}/{len(v)}")
    rw = [r["related_work_in_main"] == "True" for r in sub if r.get("related_work_in_main") != ""]
    lim = [r["limitations_section"] == "True" for r in sub if r.get("limitations_section") != ""]
    print(f"  related-work/background section in main text: {sum(rw)}/{len(rw)};  conclusion/limitation/discussion section: {sum(lim)}/{len(lim)}")
allr = [r for r in rows]
stats(allr, "all downloaded arXiv versions")
c = core(r := None) if False else None
cs = [r for r in rows if core(r)]
stats(cs, "core set (camera-ready length, not D&B)")
emp = [r for r in cs if "matrix" not in r["theme"] and "low-rank" not in r["theme"] and "factorization" not in r["theme"]]
stats(emp, "core set without the matrix-completion / low-rank theory themes")
print("\ncore ids:", ", ".join(r["arxiv_id"] for r in cs))
print("excluded:", ", ".join(f'{r["arxiv_id"]}({r.get("main_pages") or "?"}{"pp, D&B" if r["datasets_track_footer"]=="True" else "pp"})' for r in rows if not core(r)))
