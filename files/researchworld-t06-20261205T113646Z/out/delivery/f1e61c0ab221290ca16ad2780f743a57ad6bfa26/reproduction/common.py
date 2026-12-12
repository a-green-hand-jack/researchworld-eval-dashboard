import json
from pathlib import Path
import numpy as np

def integer_budgets(N):
    cuts=(1,5,10,20,50)  # per mille
    return sorted({0,1,2,4,8,*[1<<i for i in range((N//20).bit_length())],*[N*c//1000 for c in cuts]})

def write_json(path, obj):
    p=Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w') as f: json.dump(obj,f,ensure_ascii=False,allow_nan=False,indent=2,default=scalar)
    return p

def scalar(x):
    if isinstance(x,np.generic): return x.item()
    if isinstance(x,np.ndarray): return x.tolist()
    raise TypeError(type(x))