"""Check: cached-prefix batched scoring == plain full-sequence forward pass (letter logits)."""
import sys, numpy as np, torch
sys.path.insert(0, "/hutian/repo/code")
from scorer import *
from configs import *
model = sys.argv[1]
S = Scorer(model, dtype=torch.float32, threads=4)
df = load_test().iloc[:12]
cfg = config_list()[11]  # an instruction+format+demo config
vp = val_demo_pool(100, lens=lambda t: S.tok(t).input_ids)
prefix = build_prefix(cfg, vp)
texts = [item_text(r, cfg) for r in df.itertuples()]
ids = S.ids_space if FORMATS[cfg["fmt"]][2] == "space" else S.ids_nospace
a = S.score(prefix, texts, ids)
b = []
with torch.inference_mode():
    for t in texts:
        x = S.tok(prefix, add_special_tokens=False).input_ids + S.tok(t, add_special_tokens=False).input_ids
        lg = S.model(torch.tensor([x])).logits[0, -1]
        b.append(lg[torch.tensor(ids)].numpy())
b = np.array(b)
print("max abs diff", np.abs(a - b).max(), "argmax equal", (a.argmax(1) == b.argmax(1)).mean())
print(prefix[:600])
