"""Deterministic letter-logit scorer for MMLU-Pro with config-prefix KV caching.

A configuration is a prefix string (instruction + optional demonstrations) placed in the user turn
before the question; the question block and a fixed answer cue follow. The prefix KV is computed once
per configuration and reused for every question batch. Returns logits over the letters A..J.
"""
import copy, time, numpy as np, torch
from transformers import AutoTokenizer, AutoModelForCausalLM, DynamicCache

LETTERS = "ABCDEFGHIJ"
import ctypes
_libc = ctypes.CDLL("libc.so.6")
def trim():  # glibc keeps freed blocks resident; the jobs have a hard 4 GB limit
    _libc.malloc_trim(0)

# two answer formats: block text of a question, and the cue that ends the prompt (the letter is read after the cue)
def fmt_question(q, opts, fmt="A"):
    if fmt == "A":
        return "Question: " + q.strip() + "\nOptions:\n" + "\n".join(f"{LETTERS[i]}. {o}" for i, o in enumerate(opts))
    return q.strip() + "\n" + "\n".join(f"({LETTERS[i]}) {o}" for i, o in enumerate(opts))

CUE = {"A": "\nAnswer: (", "B": "\nThe correct answer is ("}

def fmt_demo(q, opts, ans_idx, fmt="A"):
    return fmt_question(q, opts, fmt) + CUE[fmt] + f"{LETTERS[ans_idx]})\n\n"

class _ToFloat(torch.nn.Module):
    def forward(self, x):
        return x.float()


class W8Linear(torch.nn.Module):
    """Weight-only int8 (per-output-channel scale) linear; weights are dequantised to fp32 on the fly."""
    def __init__(self, lin):
        super().__init__()
        w = lin.weight.data.float()
        sc = (w.abs().amax(1) / 127.0).clamp_min(1e-12)
        self.register_buffer("q", torch.round(w / sc[:, None]).to(torch.int8))
        self.register_buffer("sc", sc)
        self.bias = lin.bias

    def forward(self, x):
        return torch.nn.functional.linear(x, self.q.float() * self.sc[:, None], self.bias)


def w8(module):
    for name, ch in list(module.named_children()):
        if isinstance(ch, torch.nn.Linear):
            setattr(module, name, W8Linear(ch))
        else:
            w8(ch)


class Scorer:
    """Layer-by-layer loader (peak memory about one fp32 layer + the bf16 embedding table), optional int8 dynamic quantisation."""
    def __init__(self, path, quant=False, threads=2, chat=False):
        import glob, json, os
        from safetensors import safe_open
        from transformers import AutoConfig
        torch.set_num_threads(threads)
        self.tok = AutoTokenizer.from_pretrained(path)
        cfg = AutoConfig.from_pretrained(path)
        with torch.device("meta"):
            m = AutoModelForCausalLM.from_config(cfg)
        trunk = m.model
        paths = sorted(glob.glob(os.path.join(path, "*.safetensors")))
        where = {}
        for p in paths:
            with safe_open(p, "pt") as f:
                for k in f.keys():
                    where[k] = p

        def get_many(keys, dtype=None):
            """read tensors with the file open only while reading (avoids keeping the whole mmap resident)"""
            out = {}
            for p in sorted({where[k] for k in keys}):
                with safe_open(p, "pt") as f:
                    for k in keys:
                        if where[k] == p:
                            t = f.get_tensor(k)
                            out[k] = t.to(dtype) if dtype is not None else t.clone()
            return out
        get = lambda k: get_many([k])[k]
        LayerCls = type(trunk.layers[0])
        layers = []
        for i in range(cfg.num_hidden_layers):
            layer = LayerCls(cfg, i).float()
            pre = f"model.layers.{i}."
            sd = get_many([k for k in where if k.startswith(pre)], torch.float32)
            layer.load_state_dict({k[len(pre):]: v for k, v in sd.items()})
            if quant == "w8":
                w8(layer)
            elif quant:
                torch.ao.quantization.quantize_dynamic(layer, {torch.nn.Linear}, dtype=torch.qint8, inplace=True)
            layers.append(layer.eval()); del sd; trim()
        trunk.layers = torch.nn.ModuleList(layers)
        emb_w = get("model.embed_tokens.weight")
        emb = torch.nn.Embedding(emb_w.shape[0], emb_w.shape[1], dtype=torch.bfloat16); emb.weight.data = emb_w
        trunk.embed_tokens = torch.nn.Sequential(emb, _ToFloat())
        trunk.norm = type(trunk.norm)(cfg.hidden_size, eps=cfg.rms_norm_eps).float(); trunk.norm.load_state_dict({"weight": get("model.norm.weight").float()})
        trunk.rotary_emb = type(trunk.rotary_emb)(config=cfg)
        head_w = get("lm_head.weight") if "lm_head.weight" in where else emb_w
        self.letter_ids = [self.tok.encode(l, add_special_tokens=False)[0] for l in LETTERS]
        self.W_head = head_w[self.letter_ids].float().clone()
        self.m = trunk.eval()
        del where, get
        import gc; gc.collect()
        if chat:
            probe = "XXXPROBEXXX"
            full = self.tok.apply_chat_template([{"role": "user", "content": probe}], tokenize=False, add_generation_prompt=True)
            self.head, self.tail = full.split(probe)
        else:
            self.head, self.tail = "", ""

    def _ids(self, s):
        return self.tok(s, add_special_tokens=False, return_tensors="pt").input_ids

    @torch.no_grad()
    def prefix_cache(self, prefix):
        ids = self._ids(self.head + prefix)
        if ids.shape[1] == 0:
            return 0, None
        cache = DynamicCache()
        self.m(input_ids=ids, past_key_values=cache, use_cache=True)
        return ids.shape[1], cache

    @torch.no_grad()
    def score(self, prefix, items, bs=8, pc=None, fmt="A", max_tokens=5000):
        """items: list of (question, options). Returns array [len(items), 10] of letter logits (float32)."""
        Lp, cache0 = pc if pc is not None else self.prefix_cache(prefix)
        order = np.argsort([len(q) + sum(len(o) for o in op) for q, op in items])
        res = np.zeros((len(items), 10), dtype=np.float32)
        qlen = [len(self.tok(fmt_question(*items[i], fmt) + self.tail + CUE[fmt], add_special_tokens=False).input_ids) for i in order]
        batches, b = [], 0
        while b < len(order):                      # batch size limited by the KV memory of (prefix + question) x batch
            e = b + 1
            while e < len(order) and e - b < bs and (e - b + 1) * (Lp + qlen[e]) <= max_tokens:
                e += 1
            batches.append(order[b:e]); b = e
        for idx in batches:
            toks = [self.tok(fmt_question(*items[i], fmt) + self.tail + CUE[fmt], add_special_tokens=False).input_ids for i in idx]
            L = max(map(len, toks)); n = len(toks)
            ids = torch.full((n, L), self.tok.pad_token_id or 0, dtype=torch.long)
            am = torch.zeros((n, Lp + L), dtype=torch.long); am[:, :Lp] = 1
            for j, t in enumerate(toks):
                ids[j, :len(t)] = torch.tensor(t); am[j, Lp:Lp + len(t)] = 1
            if cache0 is None:
                cache = DynamicCache()
            else:
                cache = copy.deepcopy(cache0); cache.batch_repeat_interleave(n)
            pos = (Lp + torch.arange(L)).unsqueeze(0).expand(n, L)
            out = self.m(input_ids=ids, attention_mask=am, past_key_values=cache, position_ids=pos, use_cache=True)
            last = torch.tensor([len(t) - 1 for t in toks])
            h = out.last_hidden_state[torch.arange(n), last]
            res[idx] = (h @ self.W_head.T).numpy()
            del out, cache; trim()
        return res
