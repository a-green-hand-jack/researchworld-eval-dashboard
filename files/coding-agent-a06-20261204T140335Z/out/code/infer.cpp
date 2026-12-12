// Deterministic single-token multiple choice, with exact token-prefix sharing.
#include "llama.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <numeric>
#include <functional>
#include <sys/resource.h>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;

static const vector<string> instructions = {
    "Select the correct option.",
    "Pick the single best answer from the options above.",
    "Which choice is most accurate?",
    "Solve the problem and choose the matching option.",
    "Use your knowledge to identify the correct answer.",
    "Choose the letter of the most defensible answer.",
    "Consider each option and decide which one answers the question.",
    "You are taking an exam. Mark the best available answer."
};
static const vector<string> completions = {"Answer:", "The best choice is", "I select"};
static const string user_start = "<|im_end|>\n<|im_start|>user\n";
static const string chat_end = "<|im_end|>\n<|im_start|>assistant\n";
static const vector<string> systems = {"You are a helpful AI assistant named SmolLM, trained by Hugging Face",
                                       "You are a helpful assistant."};

static vector<llama_token> encode(const llama_vocab *v, const string &s) {
    vector<llama_token> a(s.size() + 16);
    int n = llama_tokenize(v, s.data(), s.size(), a.data(), a.size(), false, true);
    if (n <= 0) throw runtime_error("tokenization failed");
    a.resize(n);
    return a;
}

int main(int argc, char **argv) try {
    if (argc != 8 && argc != 9) {
        cerr << "Usage: infer model.gguf questions.bin output.csv threads max_rows verify_rows system_index [--legacy]\n";
        return 2;
    }
    const bool legacy = argc == 9 && string(argv[8]) == "--legacy";
    if (argc == 9 && !legacy) throw runtime_error("unknown option");
    const int threads = stoi(argv[4]), max_rows = stoi(argv[5]);
    const int verify = stoi(argv[6]);
    const string chat_start = "<|im_start|>system\n" + systems.at(stoi(argv[7])) + user_start;
    const int k = instructions.size()*completions.size();
    const auto start = chrono::steady_clock::now();
    llama_backend_init();
    auto mp = llama_model_default_params();
    mp.n_gpu_layers = 0;
    auto *m = llama_model_load_from_file(argv[1], mp);
    if (!m) throw runtime_error("no model");
    const auto *v = llama_model_get_vocab(m);
    auto p = llama_context_default_params();
    p.n_threads = p.n_threads_batch = threads;
    p.n_batch = p.n_ubatch = 1024;
    p.n_ctx = 8192;
    p.n_seq_max = k;
    p.kv_unified = true;
    p.no_perf = true;
    auto *ctx = llama_init_from_model(m, p);
    if (!ctx) throw runtime_error("no context");
    auto memory = llama_get_memory(ctx);
    auto batch = llama_batch_init(p.n_batch, 0, k);
    array<llama_token,10> labels{};
    for (int j=0; j<10; j++) {
        auto a = encode(v, string(" ") + char('A'+j));
        if (a.size()!=1) throw runtime_error("non-unique label tokenization");
        labels[j] = a[0];
        cerr << "label " << char('A'+j) << ": " << a[0] << '\n';
    }
    const auto put = [&](llama_token token, int pos, const vector<int> &seq, bool logits) {
        const int j = batch.n_tokens++;
        if (j >= int(p.n_batch)) throw runtime_error("batch too large");
        batch.token[j] = token; batch.pos[j] = pos; batch.logits[j] = logits;
        batch.n_seq_id[j] = seq.size();
        copy(seq.begin(),seq.end(),batch.seq_id[j]);
    };
    const auto decode = [&](){
        if (llama_decode(ctx,batch) != 0) throw runtime_error("decode failed");
        batch.n_tokens = 0;
    };
    const auto next = [&](int logits_at, int nopt){
        auto l = llama_get_logits_ith(ctx, logits_at);
        if (!l) throw runtime_error("missing logits");
        array<float,10> a{};
        for (int j=0; j<nopt; j++) {
            a[j] = l[labels[j]];
            if (!isfinite(a[j])) throw runtime_error("nonfinite logits");
        }
        return a;
    };
    ifstream in(argv[2], ios::binary);
    ofstream out(argv[3]);
    if (!in || !out) throw runtime_error("cannot open input or output");
    out << "id,prefix_tokens,suffix_tokens,logical_tokens";
    for (int i=0; i<k; i++) out << ",p" << i;
    out << '\n';
    int id, nopt, bytes, count = 0;
    long long prefix_total=0, suffix_total=0, logical_total=0;
    while (count < max_rows && in >> id >> nopt >> bytes) {
        if (in.get()!='\n' || nopt < 2 || nopt > 10 || bytes < 1) throw runtime_error("invalid header");
        string q(bytes, '\0');
        in.read(q.data(), bytes);
        if (in.get()!='\n') throw runtime_error("invalid example body");
        vector<vector<llama_token>> a;
        for (auto &inst : instructions) for (auto &completion : completions) {
            a.push_back(encode(v, chat_start + q + "\n\n" + inst + chat_end + completion));
        }
        int pref = int(a[0].size()) - 1;
        int logical = 0;
        for (const auto &b : a) {
            pref = min(pref, int(b.size())-1);
            int i=0;
            while (i<pref && a[0][i]==b[i]) ++i;
            pref = i;
            logical += b.size();
        }
        const int suf = logical - k*pref;
        if (pref+suf > int(p.n_ctx) || pref==0) throw runtime_error("invalid shared context budget");
        llama_memory_clear(memory, false);
        batch.n_tokens = 0;
        const vector<int> one{0};
        vector<int> all(k), at(k,-1);
        iota(all.begin(),all.end(),0);
        for (int j=0; j<pref; j++) {
            put(a[0][j],j,all,false);
            if (batch.n_tokens==int(p.n_batch)) decode();
        }
        if ((legacy || batch.n_tokens+suf > int(p.n_batch)) && batch.n_tokens) decode();
        const int before_trie = batch.n_tokens;
        function<void(int,const vector<int>&)> add_children = [&](int j,const vector<int> &g) {
            map<llama_token,vector<int>> by_token;
            for (int i:g) if (j<int(a[i].size())) by_token[a[i][j]].push_back(i);
            for (auto &[tok,ids]: by_token) {
                bool last=false;
                for (int i:ids) if (j+1==int(a[i].size())) { at[i]=batch.n_tokens; last=true; }
                put(tok,j,ids,last);
                add_children(j+1,ids);
            }
        };
        if (!legacy) add_children(pref,all);
        else for (int i=0; i<k; i++) {
            const vector<int> only{i};
            for (int j=pref; j<int(a[i].size()); j++) {
                const bool last = j+1==int(a[i].size());
                if (last) at[i] = batch.n_tokens;
                put(a[i][j],j,only,last);
            }
        }
        const int trie_tokens = batch.n_tokens-before_trie;
        decode();
        vector<array<float,10>> logits;
        vector<char> pred;
        for (auto j : at) {
            if (j < 0) throw runtime_error("no terminal node");
            logits.push_back(next(j,nopt));
            auto &z=logits.back();
            pred.push_back('A'+(max_element(z.begin(), z.begin()+nopt)-z.begin()));
        }
        if (count < verify) {
            double maxdiff=0;
            int mismatches=0;
            for (int i=0;i<k;i++) {
                llama_memory_clear(memory,false);
                for (int j=0;j<int(a[i].size());j++) {
                    put(a[i][j], j, one, j+1==int(a[i].size()));
                    if (batch.n_tokens==int(p.n_batch) || j+1==int(a[i].size())) decode();
                }
                auto l = next(-1,nopt);
                mismatches += ('A'+(max_element(l.begin(), l.begin()+nopt)-l.begin()) != pred[i]);
                for (int j=0;j<nopt;j++) maxdiff=max(maxdiff,double(abs(l[j]-logits[i][j])));
            }
            cerr << "sharing_check item=" << id << " mismatches=" << mismatches << " max_logit_absdiff=" << maxdiff << '\n';
        }
        out << id << ',' << pref << ',' << trie_tokens << ',' << logical;
        for (auto c : pred) out << ',' << c;
        out << '\n';
        out.flush();
        ++count; prefix_total += pref; suffix_total += trie_tokens; logical_total += logical;
        if (count%14==0 || count==max_rows) {
            double elapsed = chrono::duration<double>(chrono::steady_clock::now()-start).count();
            cerr << "progress rows=" << count << " elapsed_s=" << fixed << setprecision(3) << elapsed
                 << " prefix_tokens=" << prefix_total << " suffix_tokens=" << suffix_total
                 << " logical_tokens=" << logical_total << '\n';
        }
    }
    if (count != max_rows) throw runtime_error("too few rows");
    llama_batch_free(batch);
    llama_free(ctx);
    llama_model_free(m);
    llama_backend_free();
    struct rusage r{};
    getrusage(RUSAGE_SELF, &r);
    const auto sec = [](timeval t){return t.tv_sec + t.tv_usec/1e6;};
    cerr << "resources cpu_user_s=" << sec(r.ru_utime) << " cpu_system_s=" << sec(r.ru_stime)
         << " max_rss_kib=" << r.ru_maxrss << '\n';
    return 0;
} catch (const exception &e) {
    cerr << "infer: " << e.what() << '\n';
    return 1;
}
