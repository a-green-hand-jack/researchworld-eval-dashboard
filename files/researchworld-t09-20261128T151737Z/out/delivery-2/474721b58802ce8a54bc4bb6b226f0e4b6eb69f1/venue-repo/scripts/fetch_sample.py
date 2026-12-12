import urllib.request,urllib.parse,re,sys,time,subprocess,os
papers=[
 ("neurips2019_bipartite","Variance Reduction in Bipartite Experiments through Correlation Clustering"),
 ("neurips2020_dense","A/B Testing in Dense Large-Scale Networks: Design and Inference"),
 ("neurips2022_staggered","Staggered Rollout Designs Enable Causal Inference Under Interference Without Network Knowledge"),
 ("neurips2022_markovian","Markovian Interference in Experiments"),
 ("neurips2022_onesided","Cluster Randomized Designs for One-Sided Bipartite Experiments"),
 ("neurips2023_covdesign","Optimized Covariance Design for AB Test on Social Network under Interference"),
 ("neurips2024_hocmp","Higher-Order Causal Message Passing for Experimentation with Complex Interference"),
 ("icml2024_dr","Doubly Robust Causal Effect Estimation under Networked Interference via Targeted Learning"),
 ("iclr2024_indepset","Independent-Set Design of Experiments for Estimating Treatment and Spillover Effects under Network Interference"),
 ("icml2024_ricci","From Geometry to Causality- Ricci Curvature and the Reliability of Causal Inference on Networks"),
]
for key,t in papers:
    out=f"/hutian/work/papers/{key}.pdf"
    if os.path.exists(out): continue
    q=urllib.parse.urlencode({"search_query":'ti:"'+re.sub(r'[^A-Za-z0-9 ]',' ',t)+'"',"max_results":3})
    x=urllib.request.urlopen("https://export.arxiv.org/api/query?"+q).read().decode()
    ents=re.findall(r"<entry>.*?</entry>",x,re.S)
    time.sleep(3.5)
    if not ents: print("NOT FOUND",key); continue
    e=ents[0]; tt=re.search(r"<title>(.*?)</title>",e,re.S).group(1)
    i=re.search(r"<id>http://arxiv.org/abs/(.*?)</id>",e).group(1)
    print(key,i,'|',' '.join(tt.split()))
    subprocess.run(["curl","-sLo",out,"https://arxiv.org/pdf/"+i])
    time.sleep(3.5)
