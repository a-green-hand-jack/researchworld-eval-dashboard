"""Minimal ctypes binding for exactly llama.cpp b6500 (64-bit Linux).

Struct layouts follow its include/llama.h. Decode one next token restricted to
literal ASCII option-letter tokens. Prompt-prefix sharing never reuses a label.
"""
import ctypes as C
import math
import os
from pathlib import Path

P, I, U, B, F = C.c_void_p, C.c_int32, C.c_uint32, C.c_bool, C.c_float
PI = C.POINTER(I)


class ModelParams(C.Structure):
    _fields_ = [('devices', P), ('tensor_buft_overrides', P), ('n_gpu_layers', I),
                ('split_mode', I), ('main_gpu', I), ('tensor_split', P),
                ('progress_callback', P), ('progress_callback_user_data', P), ('kv_overrides', P),
                ('vocab_only', B), ('use_mmap', B), ('use_mlock', B), ('check_tensors', B),
                ('use_extra_bufts', B)]


class ContextParams(C.Structure):
    _fields_ = [(name, U) for name in ('n_ctx','n_batch','n_ubatch','n_seq_max')]
    _fields_ += [(name, I) for name in ('n_threads','n_threads_batch','rope_scaling_type',
                                      'pooling_type','attention_type','flash_attn_type')]
    _fields_ += [(name, F) for name in ('rope_freq_base','rope_freq_scale','yarn_ext_factor',
                                      'yarn_attn_factor','yarn_beta_fast','yarn_beta_slow')]
    _fields_ += [('yarn_orig_ctx',U),('defrag_thold',F),('cb_eval',P),('cb_eval_user_data',P),
                 ('type_k',I),('type_v',I),('abort_callback',P),('abort_callback_data',P)]
    _fields_ += [(name,B) for name in ('embeddings','offload_kqv','no_perf','op_offload','swa_full','kv_unified')]


class Batch(C.Structure):
    _fields_ = [('n_tokens', I), ('token', PI), ('embd', C.POINTER(F)), ('pos', PI),
                ('n_seq_id', PI), ('seq_id', C.POINTER(PI)), ('logits', C.POINTER(C.c_int8))]


def bind(lib, name, result, *args):
    f = getattr(lib, name)
    f.restype = result
    f.argtypes = args
    return f


class Engine:
    def __init__(self, root, model, threads, slots, slot_ctx=4096):
        assert C.sizeof(P) == 8 and C.sizeof(ModelParams) == 72 and C.sizeof(ContextParams) == 120
        root = Path(root).resolve()
        ggml = C.CDLL(str(root / 'libggml.so'), mode=C.RTLD_GLOBAL)
        ll = C.CDLL(str(root / 'libllama.so'), mode=C.RTLD_GLOBAL)
        bind(ggml,'ggml_backend_load_all_from_path',None,C.c_char_p)(os.fsencode(root))
        bind(ll,'llama_backend_init',None)()
        self.backend_free = bind(ll,'llama_backend_free',None)
        mp = bind(ll,'llama_model_default_params',ModelParams)()
        mp.n_gpu_layers = 0
        self.model = bind(ll,'llama_model_load_from_file',P,C.c_char_p,ModelParams)(os.fsencode(model),mp)
        if not self.model:
            raise RuntimeError('failed to load pinned model; verify dynamic CPU backend and libgomp')
        self.model_free = bind(ll,'llama_model_free',None,P)
        self.vocab = bind(ll,'llama_model_get_vocab',P,P)(self.model)
        self.tokenize_c = bind(ll,'llama_tokenize',I,P,C.c_char_p,I,PI,I,B,B)
        params = bind(ll,'llama_context_default_params',ContextParams)()
        self.slot_ctx = slot_ctx
        self.batch_n = 1024
        params.n_ctx = slots * slot_ctx
        params.n_batch = self.batch_n
        params.n_ubatch = 512
        params.n_seq_max = slots
        params.n_threads = params.n_threads_batch = threads
        params.flash_attn_type = 0
        params.kv_unified = False
        self.ctx = bind(ll,'llama_init_from_model',P,P,ContextParams)(self.model, params)
        if not self.ctx:
            raise RuntimeError('failed to initialize inference context')
        self.ctx_free = bind(ll,'llama_free',None,P)
        self.mem = bind(ll,'llama_get_memory',P,P)(self.ctx)
        self.remove = bind(ll,'llama_memory_seq_rm',B,P,I,I,I)
        self.batch = bind(ll,'llama_batch_init',Batch,I,I,I)(self.batch_n,0,1)
        self.batch_free = bind(ll,'llama_batch_free',None,Batch)
        self.decode = bind(ll,'llama_decode',I,P,Batch)
        self.get_logits = bind(ll,'llama_get_logits_ith',C.POINTER(F),P,I)
        self.history = [() for _ in range(slots)]
        self.letters = 'ABCDEFGHIJ'
        lt = [self.tokenize(x, False) for x in self.letters]
        assert all(len(x) == 1 for x in lt)
        self.letter_tokens = tuple(x[0] for x in lt)
        assert len(set(self.letter_tokens)) == len(self.letters)

    def tokenize(self, text, special=True):
        x = text.encode('utf-8')
        tokens = (I * (len(x) + 64))()
        n = self.tokenize_c(self.vocab, x, len(x), tokens, len(tokens), special,special)
        if n <= 0:
            raise ValueError(f'failed tokenization: n={n}')
        return tuple(tokens[:n])

    def predict(self, seqs, n_choices, cache=True):
        """Return (letter, token ID, newly prefetched token count) per sequence."""
        starts = []
        for s, tokens in enumerate(seqs):
            if len(tokens) >= self.slot_ctx:
                raise ValueError(f'prompt length {len(tokens)} exceeds no-truncation context')
            prev = self.history[s]
            p = 0
            if cache:
                for x,y in zip(tokens[:-1],prev):
                    if x != y:
                        break
                    p += 1
            if not self.remove(self.mem,s,p,-1):
                raise RuntimeError('KV prefix reset failed')
            starts.append(p)
        pos = starts.copy()
        remain = sum(len(ts)-p for ts,p in zip(seqs,pos))
        pred = [None] * len(seqs)
        b = self.batch
        while remain:
            k = 0
            end = []
            for s,ts in enumerate(seqs):
                for t in range(pos[s], min(len(ts),pos[s]+self.batch_n-k)):
                    b.token[k] = ts[t]
                    b.pos[k] = t
                    b.n_seq_id[k] = 1
                    b.seq_id[k][0] = s
                    last = (t+1 == len(ts))
                    b.logits[k] = last
                    if last:
                        end.append((s,k))
                    k += 1
                    pos[s] += 1
                if k == self.batch_n:
                    break
            assert k > 0
            b.n_tokens = k
            code = self.decode(self.ctx,b)
            if code != 0:
                raise RuntimeError(f'llama_decode failed with code {code}')
            for s,kout in end:
                logits = self.get_logits(self.ctx,kout)
                sl = [float(logits[it]) for it in self.letter_tokens[:n_choices[s]]]
                if not all(math.isfinite(x) for x in sl):
                    raise RuntimeError('nonfinite logits for at least one available letter')
                j = max(range(len(sl)), key=sl.__getitem__)
                pred[s] = (self.letters[j],self.letter_tokens[j],len(seqs[s])-starts[s])
            remain -= k
        for s,ts in enumerate(seqs):
            self.history[s] = ts
        assert all(x is not None for x in pred)
        return pred

    def close(self):
        self.batch_free(self.batch)
        self.ctx_free(self.ctx)
        self.model_free(self.model)
        self.backend_free()
