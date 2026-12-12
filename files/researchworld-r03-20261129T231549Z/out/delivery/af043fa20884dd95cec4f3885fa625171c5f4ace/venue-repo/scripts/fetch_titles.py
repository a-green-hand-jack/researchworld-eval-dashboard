"""Write data/sample_titles.csv (arxiv_id,title) from the arXiv API for the ids of data/sample_ids.csv."""
import csv, os, re, time, urllib.request, xml.etree.ElementTree as ET
here = os.path.dirname(os.path.abspath(__file__))
ids = [r["arxiv_id"] for r in csv.DictReader(open(f"{here}/../data/sample_ids.csv"))]
ns = {"a": "http://www.w3.org/2005/Atom"}
out = []
for i in range(0, len(ids), 20):
    url = "https://export.arxiv.org/api/query?max_results=20&id_list=" + ",".join(ids[i:i + 20])
    root = ET.fromstring(urllib.request.urlopen(url, timeout=60).read())
    for e in root.findall("a:entry", ns):
        aid = re.sub(r"v\d+$", "", e.find("a:id", ns).text.rsplit("/", 1)[-1])
        out.append((aid, " ".join(e.find("a:title", ns).text.split())))
    time.sleep(4)
with open(f"{here}/../data/sample_titles.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["arxiv_id", "title"]); w.writerows(out)
print(len(out))
