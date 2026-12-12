import re,html,random,json,sys,urllib.request,concurrent.futures as cf
t=open('/tmp/p24.html').read()
L=re.findall(r'href="(/paper_files/paper/2024/hash/[^"]*-Abstract-Conference\.html)"[^>]*>([^<]*)',t)
L=[(u,html.unescape(x)) for u,x in L]
kw=re.compile(r'empirical|evaluat|reliab|robust|tabular|explanation|attribution|interpretab|benchmark|revisit|how (much|well|do|does)|variance|uncertainty|reproduc|study|rethink|understanding|trustworth',re.I)
bad=re.compile(r'shap|shapley',re.I)
C=[x for x in L if kw.search(x[1]) and not bad.search(x[1])]
random.seed(7); random.shuffle(C); C=C[:200]
def get(x):
    u,ti=x
    try:
        h=urllib.request.urlopen('https://papers.nips.cc'+u,timeout=30).read().decode()
        m=re.search(r'class="paper-abstract">(.*?)</div>',h,re.S)
        a=re.sub(r'<[^>]+>','',m.group(1)) if m else ''
        pdf=re.search(r'(/paper_files/paper/2024/file/[0-9a-f]+-Paper-Conference\.pdf)',h)
        return dict(url=u,title=ti,abstract=html.unescape(a).strip(),pdf=pdf.group(1) if pdf else None)
    except Exception as e:
        return dict(url=u,title=ti,err=str(e))
with cf.ThreadPoolExecutor(4) as ex: R=list(ex.map(get,C))
json.dump(R,open('/tmp/acc/abs.json','w'))
print(len(R),sum(1 for r in R if r.get('abstract')))
