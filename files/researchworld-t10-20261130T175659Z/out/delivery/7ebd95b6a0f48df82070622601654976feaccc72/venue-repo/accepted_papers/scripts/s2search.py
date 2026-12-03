import sys, json, time, urllib.request, urllib.parse
qs = sys.argv[1:]
seen = {}
for q in qs:
    url = "https://api.semanticscholar.org/graph/v1/paper/search?" + urllib.parse.urlencode({"query": q, "limit": 50, "fields": "title,venue,year,externalIds,publicationVenue"})
    for attempt in range(6):
        try:
            d = json.load(urllib.request.urlopen(url, timeout=60)); break
        except Exception as e:
            time.sleep(5*(attempt+1)); d = {"data": []}
    for p in d.get("data", []):
        seen[p["paperId"]] = p
    time.sleep(2)
for p in seen.values():
    v = p.get("venue") or ""
    if any(k in v for k in ["ICLR","ICML","NeurIPS","Neural Information","Machine Learning","Learning Representations"]):
        print(p["year"], "|", v, "|", p["title"], "|", p["externalIds"].get("ArXiv"))
