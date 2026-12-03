"""KV-cache-sharing scorer: demo prefix cached per demo set; question prefix computed once per
(question, demo set); all suffix variants batched on top of the cached question prefix.
Returns logits of the 10 option letters at the last position of each (question, config)."""
import copy, numpy as np, torch
from common import *

class Scorer:
    def __init__(self, model, tok, va, quant=True):
        torch.set_num_threads(4)
        self.tok = tok
        m = model.float().eval()
        self.body = m.model
        if quant:
            self.body = torch.ao.quantization.quantize_dynamic(self.body, {torch.nn.Linear}, dtype=torch.qint8)
        # letter rows of the (tied or untied) lm head, kept in fp32
        W = m.lm_head.weight.detach().float()
        self.lid = [tok(" " + c).input_ids for c in LET]
        assert all(len(x) == 1 for x in self.lid), self.lid
        self.lid = [x[0] for x in self.lid]
        self.W = W[self.lid]                      # (10, H)
        self.sfx = suffix_texts()
        sids = [tok(s).input_ids for s in self.sfx]
        pad = tok.pad_token_id or 0
        # group suffixes by token length (3 groups) to limit right-padding waste
        srt = np.argsort([len(x) for x in sids], kind="stable")
        self.groups = []
        for g in np.array_split(srt, 3):
            P = max(len(sids[i]) for i in g)
            self.groups.append((torch.tensor(g), torch.tensor([sids[i] + [pad] * (P - len(sids[i])) for i in g]),
                                torch.tensor([len(sids[i]) for i in g])))
        self.demo_cache = []
        for idx in demo_sets(va):
            ids = tok(demo_text(va, idx), return_tensors="pt").input_ids
            self.demo_cache.append(self._run(ids, None))
    @torch.inference_mode()
    def _run(self, ids, past):
        out = self.body(input_ids=ids, past_key_values=past, use_cache=True)
        return out
    @torch.inference_mode()
    def score_question(self, qtext, demos=None, suffix_ids=None):
        """returns array (n_demo_sets, n_suffix, 10) of letter logits"""
        qids = self.tok(qtext, return_tensors="pt").input_ids
        res = np.zeros((len(self.demo_cache), len(self.sfx), 10), np.float32)
        for d, dc in enumerate(self.demo_cache):
            past = copy.deepcopy(dc.past_key_values)
            out = self.body(input_ids=qids, past_key_values=past, use_cache=True)
            past = out.past_key_values
            for gi, (gidx, gids, glen) in enumerate(self.groups):
                pg = copy.deepcopy(past) if gi < len(self.groups) - 1 else past
                S = len(gidx)
                pg.batch_repeat_interleave(S)
                o = self.body(input_ids=gids, past_key_values=pg, use_cache=True)
                h = o.last_hidden_state[torch.arange(S), glen - 1]      # (S,H)
                res[d, gidx.numpy()] = (h @ self.W.T).numpy()
        return res
