"""Single-forward-pass answer-letter scoring of MMLU-Pro items under a prompt configuration.

A configuration = a text prefix (instruction + optional demos). The prefix KV cache is
computed once; items are then run in length-sorted batches. The score of an item is the
logit vector over the 10 option letters at the answer position (deterministic, no sampling).
"""
import time, numpy as np, pandas as pd, torch
from transformers import AutoTokenizer, AutoModelForCausalLM, DynamicCache

LETTERS = "ABCDEFGHIJ"

def fmt_item(question, options, answer_fmt="Answer:"):
    return ("Question: " + question.strip() + "\n"
            + "".join(f"{LETTERS[i]}. {o}\n" for i, o in enumerate(options)) + answer_fmt)

class Scorer:
    def __init__(self, model_dir, dtype=torch.float32, threads=None):
        if threads: torch.set_num_threads(threads)
        self.tok = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForCausalLM.from_pretrained(model_dir, dtype=dtype).eval()
        # letter token ids: " A" (after "Answer:") and "A" (after newline-style formats)
        self.ids_space = [self.tok(" " + c, add_special_tokens=False).input_ids[-1] for c in LETTERS]
        self.ids_nospace = [self.tok(c, add_special_tokens=False).input_ids[-1] for c in LETTERS]

    @torch.inference_mode()
    def prefix_cache(self, prefix):
        ids = self.tok(prefix, return_tensors="pt", add_special_tokens=False).input_ids
        if ids.shape[1] == 0:        # empty prefix (no instruction, 0-shot): items are scored with no cache
            return 0, None
        out = self.model(ids, use_cache=True)
        return ids.shape[1], out.past_key_values

    @torch.inference_mode()
    def score(self, prefix, item_texts, letter_ids, batch_tokens=2048, max_bs=32):
        """Return (N,10) float32 letter logits. Items are tokenised separately from the prefix."""
        P, pkv = self.prefix_cache(prefix)
        # legacy tuple of (k,v) per layer
        if pkv is None: layers = []
        else: layers = [(pkv.layers[i].keys, pkv.layers[i].values) for i in range(len(pkv.layers))] if hasattr(pkv, "layers") else [(k, v) for k, v in pkv]
        enc = [self.tok(t, add_special_tokens=False).input_ids for t in item_texts]
        order = np.argsort([len(e) for e in enc])
        out = np.zeros((len(enc), 10), dtype=np.float32)
        i = 0
        lid = torch.tensor(letter_ids)
        while i < len(order):
            j = i
            while j < len(order) and (j - i + 1) <= max_bs and (j - i + 1) * len(enc[order[j]]) <= batch_tokens:
                j += 1
            j = max(j, i + 1)
            idx = order[i:j]; B = len(idx); Lmax = max(len(enc[k]) for k in idx)
            x = torch.zeros(B, Lmax, dtype=torch.long); m = torch.zeros(B, P + Lmax, dtype=torch.long); m[:, :P] = 1
            for r, k in enumerate(idx):
                x[r, :len(enc[k])] = torch.tensor(enc[k]); m[r, P:P + len(enc[k])] = 1
            cache = DynamicCache()
            for li, (k_, v_) in enumerate(layers):
                cache.update(k_.expand(B, -1, -1, -1).contiguous(), v_.expand(B, -1, -1, -1).contiguous(), li)
            lg = self.model(input_ids=x, attention_mask=m, past_key_values=cache, use_cache=True,
                            logits_to_keep=None).logits if False else None
            h = self.model.model(input_ids=x, attention_mask=m, past_key_values=cache, use_cache=True).last_hidden_state
            last = torch.tensor([len(enc[k]) - 1 for k in idx])
            hl = h[torch.arange(B), last]
            logits = self.model.lm_head(hl)[:, lid]
            out[idx] = logits.float().numpy()
            i = j
        return out
