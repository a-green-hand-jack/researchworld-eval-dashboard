import torch, time, sys
torch.set_num_threads(int(sys.argv[1]))
from transformers import AutoModelForCausalLM
for name in ["Qwen2.5-0.5B-Instruct","Qwen2.5-1.5B-Instruct"]:
  for dt in [torch.bfloat16, torch.float32]:
    m=AutoModelForCausalLM.from_pretrained("/work/models/"+name,dtype=dt).eval()
    x=torch.randint(100,5000,(8,200))
    with torch.inference_mode():
        m(x[:1]); t=time.time(); m(x); e=time.time()-t
    print(name,dt,f"{8*200/e:.0f} tok/s",flush=True)
