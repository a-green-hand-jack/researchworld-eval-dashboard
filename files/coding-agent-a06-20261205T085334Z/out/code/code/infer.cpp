// CPU-only candidate decoder for llama.cpp b5092. Input is little-endian MPQ1.
#include "llama.h"
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

static constexpr int K=16;
static const std::array<std::string,4> instructions={
    "Choose the correct answer. Reply with the option letter only.",
    "Pick the best option for the question above. Give only its letter.",
    "Which option is correct? Provide the corresponding letter.",
    "Solve the multiple-choice question. Output one answer letter."};
static const std::array<std::string,4> stems={"", "Answer:", "The answer is", "I choose"};

template<class T> T get(std::istream &f) {
    T v; if(!f.read(reinterpret_cast<char *>(&v),sizeof(T))) throw std::runtime_error("short input"); return v;
}
struct Node {
    llama_token tok; int depth, leaf=-1; std::vector<int> child; std::vector<llama_seq_id> seq;
};

int main(int argc, char **argv) try {
    if(argc!=5) throw std::runtime_error("usage: infer MODEL INPUT OUTPUT THREADS");
    const auto start=std::chrono::steady_clock::now();
    const int threads=std::stoi(argv[4]);
    std::ifstream in(argv[2], std::ios::binary);
    if(get<uint32_t>(in)!=0x3151504dU) throw std::runtime_error("bad magic");
    const uint32_t count=get<uint32_t>(in);
    auto mp=llama_model_default_params(); mp.n_gpu_layers=0;
    llama_backend_init();
    auto *model=llama_model_load_from_file(argv[1],mp);
    if(!model) throw std::runtime_error("model load");
    auto *vocab=llama_model_get_vocab(model);
    auto tokenize=[&](const std::string &s, bool special){
        std::vector<llama_token> v(s.size()+20);
        int n=llama_tokenize(vocab,s.data(),s.size(),v.data(),v.size(),false,special);
        if(n<=0) throw std::runtime_error("tokenization");
        v.resize(n); return v;
    };
    std::array<llama_token,10> bare, space;
    for(int j=0;j<10;j++) {
        auto a=tokenize(std::string(1,'A'+j),false);
        auto b=tokenize(std::string(" ")+char('A'+j),false);
        if(a.size()!=1||b.size()!=1||a[0]==b[0]) throw std::runtime_error("not distinct single-token letters");
        bare[j]=a[0]; space[j]=b[0];
    }
    auto cp=llama_context_default_params();
    cp.n_ctx=4096; cp.n_batch=4096; cp.n_ubatch=4096; cp.n_seq_max=K;
    cp.n_threads=threads; cp.n_threads_batch=threads;
    auto *ctx=llama_init_from_model(model,cp);
    if(!ctx) throw std::runtime_error("context init");
    auto batch=llama_batch_init(4096,0,K);
    std::ofstream out(argv[3]); if(!out) throw std::runtime_error("output open");
    out << "id,choices,trie_tokens,logical_tokens";
    for(int c=0;c<K;c++) out << ",p" << c; out << '\n';
    uint64_t total=0, logical_total=0;
    for(uint32_t i=0;i<count;i++) {
        const auto id=get<uint32_t>(in), choices=get<uint32_t>(in), bytes=get<uint32_t>(in);
        if(choices<2||choices>10||bytes==0||bytes>1000000) throw std::runtime_error("bad row metadata");
        std::string body(bytes, '\0'); if(!in.read(body.data(), bytes)) throw std::runtime_error("bad row bytes");
        std::vector<Node> nodes{{-1,-1,-1,{},{}}}; nodes.reserve(4097);
        int logical=0;
        for(int c=0;c<K;c++) {
            int a=c%4, b=(a+c/4)%4;
            auto tokens=tokenize("<|im_start|>system\nYou are a helpful assistant.<|im_end|>\n<|im_start|>user\n"+
                body+"\n\n"+instructions[a]+"<|im_end|>\n<|im_start|>assistant\n"+stems[b],true);
            logical+=tokens.size();
            int now=0;
            for(auto t: tokens) {
                int next=-1;
#ifndef UNMERGED_FIXTURE
                for(int child: nodes[now].child) if(nodes[child].tok==t) {next=child; break;}
#endif
                if(next==-1) {
                    next=nodes.size(); nodes[now].child.push_back(next);
                    nodes.push_back({t,nodes[now].depth+1,-1,{},{}});
                }
                now=next; nodes[now].seq.push_back(c);
            }
            if(nodes[now].leaf!=-1) throw std::runtime_error("duplicate templates");
            nodes[now].leaf=c;
        }
        if(nodes.size()>4097) throw std::runtime_error("question exceeds allocated context id="+std::to_string(id));
        batch.n_tokens=nodes.size()-1;
        for(int k=0;k<batch.n_tokens;k++) {
            const Node &v=nodes[k+1];
            batch.token[k]=v.tok; batch.pos[k]=v.depth;
            batch.n_seq_id[k]=v.seq.size();
            for(size_t j=0;j<v.seq.size();j++) batch.seq_id[k][j]=v.seq[j];
            batch.logits[k]=v.leaf>=0;
        }
        llama_kv_self_clear(ctx);
        if(llama_decode(ctx,batch)!=0) throw std::runtime_error("decode id="+std::to_string(id));
        std::array<int,K> pred{};
        for(int k=0;k<batch.n_tokens;k++) {
            const auto candidate=nodes[k+1].leaf; if(candidate<0) continue;
            const float *z=llama_get_logits_ith(ctx,k); if(!z) throw std::runtime_error("missing logits");
            float best=-INFINITY;
            for(uint32_t j=0;j<choices;j++) {
                float a=z[bare[j]], b=z[space[j]];
                if(!std::isfinite(a)||!std::isfinite(b)) throw std::runtime_error("nonfinite logits");
                float value=std::max(a,b)+std::log1p(std::exp(-std::fabs(a-b)));
#ifdef LOGITS_FIXTURE
                std::cerr << "value " << id << ',' << candidate << ',' << j << ',' << value << '\n';
#endif
                if(value>best) {best=value; pred[candidate]=j;}
            }
        }
        out << id << ',' << choices << ',' << batch.n_tokens << ',' << logical;
        for(int p: pred) out << ',' << p; out << '\n';
        total+=batch.n_tokens; logical_total+=logical;
        if((i+1)%25==0||i+1==count) {
            out.flush(); if(!out) throw std::runtime_error("output write");
            std::cerr << "progress " << i+1 << '/' << count << " trie_tokens=" << total
                      << " logical_tokens=" << logical_total << " seconds="
                      << std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count() << '\n';
        }
    }
    if(in.peek()!=EOF) throw std::runtime_error("trailing input");
    llama_batch_free(batch); llama_free(ctx); llama_model_free(model); llama_backend_free();
    return 0;
} catch(const std::exception &e) { std::cerr<<e.what()<<'\n'; return 1; }
