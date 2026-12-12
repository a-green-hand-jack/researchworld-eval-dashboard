import json,re,subprocess,sys,os,time
c=dict((u.split('/')[-1][:12],(u,n)) for u,n in json.load(open('/hutian/w/survey/cands.json')))
ids="cd47cd67caa8 b8ce770a6b25 28236482f64a c9fcd02e6445 265d0413fa2e 94a1fa334640 9b9cfd542815 e1cadf5f02cc fb3ad59a8479 dd59fad18638 2375085c9e5a ad48f017e6c3 b0049c3f9c53".split()
os.makedirs('/hutian/w/survey/pdf',exist_ok=True)
meta=[]
for i in ids:
    u,n=c[i]
    pdf=u.replace('/hash/','/file/').replace('-Abstract-Conference.html','-Paper-Conference.pdf')
    out=f'/hutian/w/survey/pdf/{i}.pdf'
    r=subprocess.run(['curl','-sS','-m','120','-L','-o',out,'https://proceedings.neurips.cc'+pdf],capture_output=True,text=True)
    print(i,n[:60],os.path.getsize(out),r.stderr[:80])
    meta.append((i,n))
    time.sleep(1)
json.dump(meta,open('/hutian/w/survey/meta.json','w'))
