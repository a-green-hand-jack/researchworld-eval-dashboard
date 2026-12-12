"""Download the camera-ready PDFs of the sampled NeurIPS 2024 main-track papers.
usage: python3 fetch_sample.py LIST_HTML OUT_DIR   (LIST_HTML = saved https://proceedings.neurips.cc/paper_files/paper/2024)"""
import re, html, json, sys, os, time, urllib.request
lst, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
t = open(lst).read()
items = re.findall(r'href="(/paper_files/paper/2024/hash/([0-9a-f]+)-Abstract-Conference\.html)">(.*?)</a>', t, re.S)
items = [(h, html.unescape(re.sub('<.*?>', '', ti)).strip()) for _, h, ti in items]
idx = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sample_papers.json')))['indices']
meta = []
for i in idx:
    h, title = items[i]
    pdf = f"https://proceedings.neurips.cc/paper_files/paper/2024/file/{h}-Paper-Conference.pdf"
    path = os.path.join(out, h + '.pdf')
    if not os.path.exists(path):
        urllib.request.urlretrieve(pdf, path); time.sleep(1)
    meta.append({'index': i, 'hash': h, 'title': title, 'pdf_url': pdf})
json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), indent=1)
print(len(meta))
