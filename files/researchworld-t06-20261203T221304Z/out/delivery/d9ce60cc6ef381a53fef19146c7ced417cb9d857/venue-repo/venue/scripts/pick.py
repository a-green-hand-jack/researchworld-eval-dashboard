import re,sys,html,json
t=open('/hutian/w/survey/idx2024.html',encoding='utf8').read()
items=re.findall(r'<a title="paper title" href="(/paper_files/paper/2024/hash/[^"]+-Abstract-Conference\.html)">([^<]+)</a>',t)
print(len(items),file=sys.stderr)
inc=re.compile(r'evaluat|ranking|reliab|robustness of|uncertaint|sensitiv|pairwise|preference|statistic|confidence interval|benchmark|variance|measure',re.I)
exc=re.compile(r'arena|leaderboard|bradley|influen|drop|handful|elo\b|vote|crowd',re.I)
out=[(u,html.unescape(n)) for u,n in items if inc.search(n) and not exc.search(n)]
print(len(out),file=sys.stderr)
json.dump(out,open('/hutian/w/survey/cands.json','w'))
import random
random.seed(0)
for u,n in random.sample(out,40): print(n)
