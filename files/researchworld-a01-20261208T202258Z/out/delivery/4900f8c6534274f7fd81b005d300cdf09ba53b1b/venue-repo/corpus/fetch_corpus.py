import pickle,re,sys,urllib.request,os
want={
2024:["Elo Uncovered: Robustness and Best Practices in Language Model Evaluation","Efficient multi-prompt evaluation of LLMs","Prediction-Powered Ranking of Large Language Models","Aggregating Quantitative Relative Judgments: From Social Choice to Ranking Prediction","Efficient Lifelong Model Evaluation in an Era of Rapid Progress","An Analysis of Elo Rating Systems via Markov Chains","Stratified Prediction-Powered Inference for Effective Hybrid Evaluation of Language Models","Preference Learning Algorithms Do Not Learn Preference Rankings","Overcoming Common Flaws in the Evaluation of Selective Classification Systems","Understanding Model Selection for Learning in Strategic Environments","The Surprising Effectiveness of SP Voting with Partial Preferences"],
2025:["Metritocracy: Representative Metrics for Lite Benchmarks","Transductive Conformal Inference for Full Ranking","On Evaluating LLM Alignment by Evaluating LLMs as Judges","Do Automatic Factuality Metrics Measure Factuality? A Critical Evaluation","Active Measurement: Efficient Estimation at Scale","Evaluating LLMs in Open-Source Games","Strategic Hypothesis Testing","Analyzing Similarity Metrics for Data Selection for Language Model Pretraining"]}
files={2024:'idx2024.html.pkl',2025:'idx2025m.html.pkl'}
out=[]
for y,ts in want.items():
    L=pickle.load(open('/tmp/scratch/'+files[y],'rb'))
    d={t:u for u,t in L}
    for t in ts:
        u=d.get(t)
        if not u: print('MISSING',t); continue
        pu='https://proceedings.neurips.cc'+u.replace('/hash/','/file/').replace('-Abstract-Conference.html','-Paper-Conference.pdf')
        fn=f'/tmp/corpus/{y}_{len(out):02d}.pdf'
        try:
            urllib.request.urlretrieve(pu,fn); print('ok',fn,t)
            out.append((fn,y,t,pu))
        except Exception as e: print('FAIL',t,e)
pickle.dump(out,open('/tmp/scratch/corpus.pkl','wb'))
