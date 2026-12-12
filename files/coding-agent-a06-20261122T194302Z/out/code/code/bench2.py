import torch, time
torch.set_num_threads(4)
from transformers import AutoModelForCausalLM
m=AutoModelForCausalLM.from_pretrained("/work/models/Qwen2.5-1.5B-Instruct",dtype=torch.float32).eval()
q=torch.ao.quantization.quantize_dynamic(m,{torch.nn.Linear},dtype=torch.qint8)
x=torch.randint(100,5000,(8,200))
for nm,mm in [("q8",q)]:
    with torch.inference_mode():
        mm(x[:1]); t=time.time(); mm(x); e=time.time()-t
    print(nm,f"{8*200/e:.0f} tok/s",flush=True)
