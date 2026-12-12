import os
IDX=os.environ.get("IDX","/tmp/surv/idx")
import re,sys,html,json
titles={
2021:["Reliable Post hoc Explanations"],
2022:["WeightedSHAP","Which Explanation Should I Choose","RKHS-SHAP"],
2023:["On the Robustness of Removal-Based Feature Attributions","GLIME","Stability Guarantees for Feature Attributions","Evaluating the Robustness of Interpretability Methods","Explaining Predictive Uncertainty with Information"],
2024:["Stochastic Amortization"],
2025:["Provably Efficient Algorithms to Estimate Shapley","Regression-adjusted Monte Carlo","Minimizing False-Positive","Probabilistic Stability Guarantees","Improving Perturbation-based Explanations"]}
for y,ts in titles.items():
    t=open(f'{IDX}/{y}.html').read()
    for m in re.finditer(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',t,re.S):
        h,ti=m.group(1),html.unescape(re.sub('<.*?>','',m.group(2)))
        if any(x.lower() in ti.lower() for x in ts): print(y,h,ti[:90])
