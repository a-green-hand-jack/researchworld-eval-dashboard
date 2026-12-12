"""Letter-logit response engine: for each MMLU-Pro item, prefill the shared prefix once
(system + [demos] + question + options), then score K suffix variants (instruction placed after
the options + answer cue) from the cached KV. Output: per-(config,item) log-prob over option letters."""
import numpy as np, pandas as pd, torch, time, sys, json, copy
from transformers import AutoTokenizer, AutoModelForCausalLM

LET = "ABCDEFGHIJ"

def block(q, opts):
    return "Question: " + q.strip() + "\nOptions:\n" + "\n".join(f"{LET[i]}. {o}" for i, o in enumerate(opts))

class Engine:
    def __init__(self, path, threads=4, dtype=torch.float32):
        torch.set_num_threads(threads)
        self.tok = AutoTokenizer.from_pretrained(path)
        self.m = AutoModelForCausalLM.from_pretrained(path, dtype=dtype).eval()
        # token ids of " A".."J" and "A".."J" variants: take logsumexp over both forms
        self.ids = [[self.tok.encode(l, add_special_tokens=False)[0], self.tok.encode(" " + l, add_special_tokens=False)[0]] for l in LET]

    @torch.no_grad()
    def score_item(self, prefix_text, suffixes, n_opts, chunk=40):
        """prefix_text: str shared; suffixes: list of str. returns [K, n_opts] log-probs (normalised over valid letters).
        The prefix is prefilled once; suffixes are scored in chunks of `chunk` configs from a copy of the cached prefix (bounds the memory of
        the repeated KV cache: K x prefix-length x 57 KB for Qwen2.5-1.5B), and lm_head is applied only at each suffix's last token."""
        pid = self.tok(prefix_text, return_tensors="pt", add_special_tokens=False).input_ids
        out = self.m(pid, use_cache=True)
        base_cache = out.past_key_values
        P = pid.shape[1]
        pad = self.tok.pad_token_id or 0
        res = []
        for s0 in range(0, len(suffixes), chunk):
            sub = suffixes[s0:s0 + chunk]; K = len(sub)
            cache = copy.deepcopy(base_cache) if len(suffixes) > chunk else base_cache
            enc = [self.tok.encode(s, add_special_tokens=False) for s in sub]
            Lmax = max(map(len, enc))
            ids = torch.tensor([e + [pad] * (Lmax - len(e)) for e in enc])
            last = torch.tensor([len(e) - 1 for e in enc])
            cache.batch_repeat_interleave(K)
            pos = torch.arange(P, P + Lmax).unsqueeze(0).expand(K, -1)
            h = self.m.model(input_ids=ids, past_key_values=cache, use_cache=True, position_ids=pos).last_hidden_state   # [K, Lmax, H]
            lg = self.m.lm_head(h[torch.arange(K), last]).float().log_softmax(-1)                                     # [K, V]
            sc = torch.stack([torch.logsumexp(lg[:, self.ids[i]], dim=-1) for i in range(n_opts)], dim=1)
            res.append(sc.log_softmax(-1).numpy())
        return np.concatenate(res, 0)
