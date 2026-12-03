import sys,json,urllib.request,time
for i in sys.argv[1:]:
    u=f"https://api.semanticscholar.org/graph/v1/paper/arXiv:{i}?fields=title,venue,year,referenceCount,publicationVenue"
    for t in range(4):
        try:
            d=json.load(urllib.request.urlopen(u,timeout=30)); print(i,d['year'],d['venue'],'|',d['title'],'| refs',d['referenceCount']); break
        except Exception as e:
            time.sleep(5*(t+1)); err=e
    else: print(i,'ERR',err)
    time.sleep(1.5)
