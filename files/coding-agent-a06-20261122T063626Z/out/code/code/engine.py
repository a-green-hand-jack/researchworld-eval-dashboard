"""LLM scoring engine: letter-logit scoring of MMLU-Pro questions under a prompt configuration.
A configuration = text prefix (instruction + demos). Prefix KV is computed once and reused for all questions."""
import copy, time, numpy as np, torch
from transformers import AutoTokenizer, AutoModelForCausalLM

LETTERS = "ABCDEFGHIJ"

def fmt_question(q, opts):
    return "Question: " + q.strip() + "\nOptions:\n" + "\n".join(f"{LETTERS[i]}. {o}" for i, o in enumerate(opts)) + "\n"

class Scorer:
    def __init__(self, model_dir, threads=None, dtype=torch.float32):
        if threads: torch.set_num_threads(threads)
        self.tok = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForCausalLM.from_pretrained(model_dir, dtype=dtype).eval()
        self.letter_ids = [self.tok.encode(l, add_special_tokens=False)[0] for l in LETTERS]
        # chat wrapper pieces (tokenised separately so the prefix is reusable)
        self.pre = self.tok.apply_chat_template([{"role": "user", "content": "XXXX"}], tokenize=False, add_generation_prompt=True)
        a, b = self.pre.split("XXXX")
        self.chat_head, self.chat_tail = a, b          # head+user text+tail
        self.suffix_ids = self.tok.encode("Answer: ", add_special_tokens=False)

    def encode_prefix(self, text):
        return self.tok.encode(self.chat_head + text, add_special_tokens=False)

    def encode_q(self, q, opts):
        ids = self.tok.encode(fmt_question(q, opts), add_special_tokens=False)
        tail = self.tok.encode(self.chat_tail, add_special_tokens=False) + self.suffix_ids
        return ids + tail

    @torch.no_grad()
    def score(self, prefix_text, qids, max_batch_tokens=3000, max_batch=32):
        """qids: list of token-id lists (question+tail). Returns float32 array [len(qids),10] of letter logits."""
        pids = self.encode_prefix(prefix_text)
        P = len(pids)
        out = self.model(torch.tensor([pids]), use_cache=True)
        pcache = out.past_key_values
        order = np.argsort([len(x) for x in qids])
        res = np.zeros((len(qids), 10), dtype=np.float32)
        i = 0
        while i < len(order):
            j = i; mx = 0
            while j < len(order) and j - i < max_batch:
                mx2 = max(mx, len(qids[order[j]]))
                if mx2 * (j - i + 1) > max_batch_tokens and j > i: break
                mx = mx2; j += 1
            idx = order[i:j]; B = len(idx)
            ids = torch.zeros((B, mx), dtype=torch.long); am = torch.zeros((B, P + mx), dtype=torch.long); am[:, :P] = 1
            for r, k in enumerate(idx):
                L = len(qids[k]); ids[r, :L] = torch.tensor(qids[k]); am[r, P:P + L] = 1
            cache = copy.deepcopy(pcache); cache.batch_repeat_interleave(B)
            o = self.model(input_ids=ids, attention_mask=am, past_key_values=cache, use_cache=True, logits_to_keep=0 if False else None) if False else self.model.model(input_ids=ids, attention_mask=am, past_key_values=cache, use_cache=True)
            h = o.last_hidden_state
            last = torch.tensor([len(qids[k]) - 1 for k in idx])
            hl = h[torch.arange(B), last]
            logits = self.model.lm_head(hl)[:, self.letter_ids]
            res[idx] = logits.float().numpy()
            i = j
        return res, P
