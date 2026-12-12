"""Letter-logit scorer with per-config prefix KV caching (CPU).

A config = (system instruction, option style, answer prefix, demos). The prefix (system + demo turns)
is encoded once; each batch of questions reuses it. Scoring is deterministic: argmax over the
answer-letter logits restricted to the question's valid options (no generation).
"""
import copy, torch, numpy as np
from transformers import AutoTokenizer, AutoModelForCausalLM

LET = "ABCDEFGHIJ"
OPT_STYLES = {"dot": "{L}. {o}", "paren": "({L}) {o}", "rparen": "{L}) {o}"}
ANS_PREFIX = {"the_answer_is": "The answer is ", "answer_colon": "Answer: ", "paren": "The answer is ("}


def fmt_question(q, options, style):
    opts = "\n".join(OPT_STYLES[style].format(L=LET[i], o=o) for i, o in enumerate(options))
    return f"Question: {q}\n{opts}"


class BF16Linear(torch.nn.Module):
    """Linear layer storing its weight in bf16 and computing in fp32. Qwen2.5 checkpoints are natively bf16,
    so this is numerically identical to loading the model in fp32, at half the memory."""
    def __init__(self, lin):
        super().__init__()
        self.weight = torch.nn.Parameter(lin.weight.data.to(torch.bfloat16), requires_grad=False)
        self.bias = None if lin.bias is None else torch.nn.Parameter(lin.bias.data.float(), requires_grad=False)

    def forward(self, x):
        return torch.nn.functional.linear(x, self.weight.float(), self.bias)


class BF16Embedding(torch.nn.Module):
    def __init__(self, emb):
        super().__init__()
        self.weight = torch.nn.Parameter(emb.weight.data.to(torch.bfloat16), requires_grad=False)
        self.padding_idx = emb.padding_idx

    def forward(self, ids):
        return torch.nn.functional.embedding(ids, self.weight).float()


def lowmem(model):
    for name, mod in list(model.named_modules()):
        for cn, ch in list(mod.named_children()):
            if isinstance(ch, torch.nn.Linear) and cn != "lm_head":
                setattr(mod, cn, BF16Linear(ch))
            elif isinstance(ch, torch.nn.Embedding):
                setattr(mod, cn, BF16Embedding(ch))
    for p in model.parameters():
        if p.dtype == torch.bfloat16 and p.dim() == 1: p.data = p.data.float()
    return model


class Scorer:
    def __init__(self, model_dir, threads=4, dtype=torch.float32, low_memory=True):
        torch.set_num_threads(threads)
        self.tok = AutoTokenizer.from_pretrained(model_dir)
        if low_memory:
            self.model = lowmem(AutoModelForCausalLM.from_pretrained(model_dir, dtype=torch.bfloat16)).eval()
        else:
            self.model = AutoModelForCausalLM.from_pretrained(model_dir, dtype=dtype).eval()
        self.letter_ids = [self.tok.encode(c, add_special_tokens=False)[0] for c in LET]
        self.lm_rows = self.model.lm_head.weight.data[self.letter_ids].float()   # (10, d): only the 10 letter rows are needed

    def _chat(self, system, turns):
        msgs = [{"role": "system", "content": system}] + turns
        return msgs

    @torch.no_grad()
    def score(self, cfg, questions, batch=8):
        """cfg: dict(system, style, ans, demos=[(q, options, answer_index)]). questions: list of (q, options).
        Returns (n, 10) float32 array of letter logits (nan for invalid options)."""
        tok = self.tok
        turns = []
        for dq, dopts, dans in cfg.get("demos", []):
            turns.append({"role": "user", "content": fmt_question(dq, dopts, cfg["style"])})
            turns.append({"role": "assistant", "content": ANS_PREFIX[cfg["ans"]] + LET[dans] + (")" if cfg["ans"] == "paren" else "")})
        pre_msgs = self._chat(cfg["system"], turns)
        # prefix = rendering of system + demos; question rendering must extend it exactly
        dummy = pre_msgs + [{"role": "user", "content": "X"}]
        full_d = tok.apply_chat_template(dummy, tokenize=False, add_generation_prompt=True)
        cut = full_d.rindex("<|im_start|>user")
        prefix_text = full_d[:cut]
        pids = tok(prefix_text, return_tensors="pt", add_special_tokens=False).input_ids
        out = self.model.model(pids, use_cache=True)
        pkv = out.past_key_values
        P = pids.shape[1]
        texts = []
        for q, opts in questions:
            t = "<|im_start|>user\n" + fmt_question(q, opts, cfg["style"]) + "<|im_end|>\n<|im_start|>assistant\n" + ANS_PREFIX[cfg["ans"]]
            texts.append(t)
        enc = [tok(t, add_special_tokens=False).input_ids for t in texts]
        order = np.argsort([len(e) for e in enc])
        res = np.full((len(questions), 10), np.nan, dtype=np.float32)
        for s in range(0, len(order), batch):
            idx = order[s:s + batch]
            B = len(idx); ml = max(len(enc[i]) for i in idx)
            ids = torch.full((B, ml), tok.pad_token_id or 0, dtype=torch.long)
            att = torch.zeros((B, P + ml), dtype=torch.long); att[:, :P] = 1
            for r, i in enumerate(idx):
                ids[r, :len(enc[i])] = torch.tensor(enc[i]); att[r, P:P + len(enc[i])] = 1
            cache = copy.deepcopy(pkv); cache.batch_repeat_interleave(B)
            pos = torch.arange(P, P + ml).unsqueeze(0).expand(B, -1)
            h = self.model.model(input_ids=ids, attention_mask=att, past_key_values=cache, position_ids=pos, use_cache=True).last_hidden_state
            for r, i in enumerate(idx):
                k = len(questions[i][1])
                res[i, :k] = (self.lm_rows[:k] @ h[r, len(enc[i]) - 1].float()).numpy()
        return res
