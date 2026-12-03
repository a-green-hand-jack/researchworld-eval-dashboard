import os
ROOT=os.environ['ROOT']

import pymupdf,re
refp={'arena':9,'axioms':11,'elo':14,'mcq':10,'mirage':10,'mmlu':9,'oren':11,'recht':9,'rliable':11,'statrank':11,'tinybench':10}
for n,r in refp.items():
    d=pymupdf.open(ROOT+f'/pdf/{n}.pdf')
    cnt=0; started=False; stop=False
    for pi in range(r-1,len(d)):
        for b in d[pi].get_text('blocks'):
            t=b[4].strip()
            if not started:
                if re.match(r'^(\d+\s+)?(R\s*EFERENCES|References|REFERENCES)\s*$',t.split('\n')[0].strip()): started=True
                    
                continue
            if re.match(r'^(A\s*PPENDIX|Appendix|[A-Z]\s+[A-Z][a-z]+)',t) and ('Appendix' in t[:12] or 'APPENDIX' in t[:12]): stop=True;break
            # entry: starts with capital/bracket and contains year
            for e in re.split(r'\n(?=\[\d+\])',t):
                if re.search(r'(19|20)\d\d',e) and len(e)>30: cnt+=1
        if stop: break
    print(n,cnt)
