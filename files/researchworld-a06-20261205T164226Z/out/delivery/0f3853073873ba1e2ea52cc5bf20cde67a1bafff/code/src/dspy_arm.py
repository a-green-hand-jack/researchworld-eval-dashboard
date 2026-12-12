"""Real-optimizer arm (E9): unmodified DSPy optimizers on MMLU-Pro with the local model.
usage: dspy_arm.py MODEL DATADIR OUT.json OPTIMIZER SEED N K [N_TRAIN] [N_TRUTH] [TRAIN_EQ_VAL]
  OPTIMIZER = base (untuned program on the truth items only) | bfsrs (BootstrapFewShotWithRandomSearch, K candidate programs + the 3 built-in seed programs) | mipro (MIPROv2, auto='light')
The task model answers through the same deterministic letter-logit scoring as the response matrix (the DSPy prompt is built by DSPy's ChatAdapter;
the answer field is read as the argmax over the item's option letters after the "[[ ## answer ## ]]" marker), so reported and fresh scores of
this arm are on the same scoring rule as the matrix.  MIPROv2's instruction proposals use real sampled generation by the same model.
Search set S = N items of the search universe U (positions < N_U of data/item_order.npy), valset = S; trainset (demo bootstrapping) = N_TRAIN other
items of U (disjoint from S) unless TRAIN_EQ_VAL=1 (train = S, a leakage variant).  Fresh set = the first N_TRUTH items of the truth block T
(positions N_U..N_U+N_T of the same order).  All metric calls on S are logged (item, correct) in call order: for BFSRS with one thread the
call sequence of length N is one program, i.e. the item-level trace of the search."""
import sys, os, json, time, re, copy, numpy as np, pandas as pd
from types import SimpleNamespace
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import torch, dspy
from llm_matrix import Engine, block, LET

N_U, N_T = 5000, 3000
TAIL = "[[ ## answer ## ]]\n"
DEFAULT_INSTR = "Answer the multiple-choice question with the letter of the correct option."

class MMLU(dspy.Signature):
    __doc__ = DEFAULT_INSTR
    question: str = dspy.InputField()
    options: str = dspy.InputField()
    answer: str = dspy.OutputField(desc="the letter of the correct option")

def _resp(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text, tool_calls=None), finish_reason="stop")],
                           usage={}, model="local", cache_hit=False)

class LocalLM(dspy.BaseLM):
    """mode='letter': answer = argmax letter log-prob; mode='gen': sampled generation (instruction proposals)."""
    def __init__(self, engine, mode, **kw):
        super().__init__(model=f"local-{mode}", cache=False, **kw)
        self.e, self.mode, self.calls, self.gen_tokens = engine, mode, 0, 0
        self._pre, self._cache, self._P = None, None, 0
    @torch.no_grad()
    def _letter_scores(self, text, no):
        """letter log-probs after the answer marker.  Everything before the last user turn (system prompt, instruction, demos) is the same for every item of one
        program: its KV cache is kept (the split falls on the special token <|im_start|>, so tokenisation equals the full prompt's)."""
        e = self.e; k = text.rfind("<|im_start|>user\n")
        pre, rest = text[:k], text[k:] + TAIL
        if pre != self._pre:
            pid = e.tok(pre, return_tensors="pt", add_special_tokens=False).input_ids
            self._cache, self._P, self._pre = e.m(pid, use_cache=True).past_key_values, pid.shape[1], pre
        cache = copy.deepcopy(self._cache)
        ids = e.tok(rest, return_tensors="pt", add_special_tokens=False).input_ids
        pos = torch.arange(self._P, self._P + ids.shape[1]).unsqueeze(0)
        h = e.m.model(input_ids=ids, past_key_values=cache, use_cache=True, position_ids=pos).last_hidden_state[:, -1]
        lg = e.m.lm_head(h).float().log_softmax(-1)[0]
        return torch.stack([torch.logsumexp(lg[e.ids[i]], dim=-1) for i in range(no)]).numpy()
    def forward(self, prompt=None, messages=None, **kw):
        msgs = messages or [{"role": "user", "content": prompt}]
        text = self.e.tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        self.calls += 1
        if self.mode == "letter":
            last = [m for m in msgs if m["role"] == "user"][-1]["content"]
            no = max(2, min(10, len(re.findall(r"(?m)^[A-J]\. ", last))))
            sc = self._letter_scores(text, no)
            return _resp(f"[[ ## answer ## ]]\n{LET[int(sc.argmax())]}\n\n[[ ## completed ## ]]")
        enc = self.e.tok(text, return_tensors="pt", add_special_tokens=False)
        with torch.no_grad():
            g = self.e.m.generate(**enc, max_new_tokens=min(int(kw.get("max_tokens", 400)), 400), do_sample=True, temperature=max(self.kwargs.get("temperature", 0.7), 0.3), top_p=0.95)
        out = self.e.tok.decode(g[0, enc.input_ids.shape[1]:], skip_special_tokens=True)
        self.gen_tokens += g.shape[1] - enc.input_ids.shape[1]
        return _resp(out)

def load_items(datadir, positions):
    d = pd.read_parquet(f"{datadir}/test-00000-of-00001.parquet").sort_values("question_id").reset_index(drop=True)
    order = np.load(f"{datadir}/item_order.npy")
    ex = []
    for p in positions:
        r = d.iloc[int(order[p])]
        e = dspy.Example(question=r.question.strip(), options="\n".join(f"{LET[i]}. {o}" for i, o in enumerate(r.options)), answer=LET[int(r.answer_index)],
                         pos=int(p)).with_inputs("question", "options")
        ex.append(e)
    return ex

def correct(ex, pred):
    a = (getattr(pred, "answer", "") or "").strip().upper()
    return float(len(a) > 0 and a[0] == ex.answer)

def score(prog, items):
    return np.array([correct(e, prog(**e.inputs())) for e in items])

class Logger:
    """metric wrapper: records (pos, correct) for every call on a search-set item, in call order."""
    def __init__(self, S_pos): self.S, self.log = set(S_pos), []
    def __call__(self, ex, pred, trace=None):
        c = correct(ex, pred)
        if ex.pos in self.S: self.log.append((ex.pos, c))
        return c

def main(model, datadir, out, opt, seed, n, K, n_train=50, n_truth=1500, train_eq_val=0):
    t0 = time.time(); rng = np.random.default_rng([seed, 99])
    dspy.configure_cache(enable_disk_cache=False, enable_memory_cache=False)
    torch.manual_seed(seed)
    eng = Engine(model, int(os.environ.get("THREADS", 4)))
    lm, gen = LocalLM(eng, "letter"), LocalLM(eng, "gen", temperature=0.7)
    dspy.configure(lm=lm)
    perm = rng.permutation(N_U)
    Spos, Tpos = np.sort(perm[:n]), np.sort(perm[n:n + n_train]) if not train_eq_val else np.sort(perm[:n])
    S, Tr = load_items(datadir, Spos), load_items(datadir, Tpos)
    Fpos = np.arange(N_U, N_U + min(n_truth, N_T)); F = load_items(datadir, Fpos)
    base = dspy.Predict(MMLU)
    log = Logger(Spos)
    if opt == "bfsrs":
        from dspy.teleprompt import BootstrapFewShotWithRandomSearch
        tp = BootstrapFewShotWithRandomSearch(metric=log, max_bootstrapped_demos=3, max_labeled_demos=3, num_candidate_programs=K, num_threads=1, max_rounds=1)
        prog = tp.compile(base, trainset=Tr, valset=S)
    elif opt == "mipro":
        from dspy.teleprompt import MIPROv2
        tp = MIPROv2(metric=log, prompt_model=gen, task_model=lm, auto=None, num_candidates=K, num_threads=1, seed=seed, verbose=False, max_bootstrapped_demos=3, max_labeled_demos=3)
        prog = tp.compile(base, trainset=Tr, valset=S, num_trials=2 * K, minibatch=False, requires_permission_to_run=False)
    elif opt == "base": prog = base       # untuned program only: its accuracy on the truth items (shared by all optimizer runs)
    else: raise SystemExit("unknown optimizer")
    t_search = time.time() - t0
    cs = score(prog, S); bs = score(base, S)
    ct = score(prog, F) if opt != "base" else np.array([np.nan])
    bt = score(base, F) if (opt == "base" or not int(os.environ.get("SKIP_BASE_TRUTH", 0))) else np.array([np.nan])
    L = np.array(log.log).reshape(-1, 2)
    rec = dict(optimizer=opt, seed=seed, model=os.path.basename(model.rstrip("/")), n=n, K_requested=K, n_train=len(Tr), train_eq_val=int(train_eq_val), truth_m=len(F),
               reported=float(cs.mean()), untuned_search=float(bs.mean()), truth=float(ct.mean()), untuned_truth=float(bt.mean()),
               truth_se=float(np.sqrt(ct.mean() * (1 - ct.mean()) / len(F))), untuned_truth_se=float(np.sqrt(bt.mean() * (1 - bt.mean()) / len(F))), n_search_calls=int(len(L)), search_pos=Spos.tolist(),
               trace_pos=L[:, 0].astype(int).tolist(), trace_correct=L[:, 1].tolist(), n_lm_calls=lm.calls, n_gen_tokens=gen.gen_tokens,
               time_search_s=t_search, time_total_s=time.time() - t0, threads=int(os.environ.get("THREADS", 4)))
    # per-program traces if the metric log is a whole number of sequential passes over S
    if len(L) and len(L) % n == 0: rec["trace_programs"] = len(L) // n
    try: rec["final_instruction"] = prog.signature.instructions; rec["n_demos"] = [len(p.demos) for p in prog.predictors()]
    except Exception as ex: rec["final_instruction_err"] = str(ex)
    json.dump(rec, open(out, "w"))
    print(json.dumps({k: v for k, v in rec.items() if k not in ("search_pos", "trace_pos", "trace_correct")}), flush=True)

if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], a[3], a[4], int(a[5]), int(a[6]), int(a[7]), *(int(x) for x in a[8:]))
