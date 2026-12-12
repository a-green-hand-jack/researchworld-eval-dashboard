/* Score only space-prefixed A..J continuations with the frozen Qwen model.
 * All lengths and IDs in the input stream are little-endian uint32. */
#define _POSIX_C_SOURCE 200809L
#include "llama.h"
#include <errno.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <time.h>

enum { NOPT = 10, NT = 32, MAX_TEXT = 1048576, MAX_TOK = 8192,
       CTX = 16384, BATCH = 2048, UBATCH = 512 };
static char str[MAX_TEXT+4];
static llama_token tokens[NT][MAX_TOK], shared[MAX_TOK], check[MAX_TOK+1];

static void fail(const char *s) { fprintf(stderr, "score: %s\n", s); exit(2); }
static void must(int okay, const char *s) { if (!okay) fail(s); }
static double wall(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC,&ts); return ts.tv_sec + ts.tv_nsec * 1e-9; }
static uint32_t get_int(FILE *f) { uint32_t x; must(fread(&x, sizeof x, 1, f)==1,"short integer input"); return x; }

static int add(struct llama_batch *b, llama_token tok, int pos, int seq, int output) {
    int i=b->n_tokens++;
    must(i<BATCH,"logical batch too large");
    b->token[i]=tok; b->pos[i]=pos; b->n_seq_id[i]=1; b->seq_id[i][0]=seq; b->logits[i]=(int8_t)output;
    return i;
}

int main(int argc, char **argv) {
    if (argc != 5) fail("Usage: score MODEL INPUT OUTPUT THREADS");
    int threads=atoi(argv[4]); must(threads>0,"nonpositive thread count");
    FILE *in=fopen(argv[2],"rb"), *out=fopen(argv[3],"w");
    must(in && out,"cannot open input or output file");
    double start=wall();
    llama_backend_init();
    const char *plugin=getenv("LLAMA_CPU_PLUGIN");
    must(plugin && ggml_backend_load(plugin)!=NULL,"cannot load requested CPU plugin");
    struct llama_model_params mp=llama_model_default_params(); mp.n_gpu_layers=0;
    struct llama_model *mod=llama_model_load_from_file(argv[1],mp); must(mod!=NULL,"model load failed");
    const struct llama_vocab *v=llama_model_get_vocab(mod);
    struct llama_context_params cp=llama_context_default_params();
    cp.n_seq_max=1; cp.n_ctx=CTX; cp.n_batch=BATCH; cp.n_ubatch=UBATCH;
    cp.n_threads=threads; cp.n_threads_batch=threads; cp.kv_unified=true;
    cp.flash_attn_type=LLAMA_FLASH_ATTN_TYPE_DISABLED;
    struct llama_context *ctx=llama_init_from_model(mod,cp); must(ctx!=NULL,"context load failed");
    struct llama_batch bat=llama_batch_init(BATCH,0,1);
    llama_memory_t mem=llama_get_memory(ctx);
    llama_token label[NOPT];
    for (int i=0; i<NOPT; i++) {
        char form[3]={' ',(char)('A'+i),0}, piece[16];
        must(llama_tokenize(v,form,2,&label[i],1,false,false)==1,"label not single token");
        int m=llama_token_to_piece(v,label[i],piece,sizeof piece,0,false);
        must(m==2 && !memcmp(form,piece,2),"label does not decode to source letters");
        fprintf(stderr,"label %c token=%d\n",'A'+i,label[i]);
    }
    const double loaded=wall();
    fprintf(out,"question_id,template_id,n_options,prediction,n_prompt_tokens,n_shared_tokens,A,B,C,D,E,F,G,H,I,J\n");
    long groups=0, calls=0, logical=0, executed=0;
    int ch;
    while ((ch=fgetc(in))!=EOF) {
        must(ungetc(ch,in)!=EOF,"cannot peek input");
        uint32_t id=get_int(in), opt=get_int(in), nt=get_int(in);
        must(opt>=2 && opt<=NOPT && nt>=1 && nt<=NT,"bad options/template count");
        uint32_t plen=get_int(in);
        must(plen<MAX_TEXT && fread(str,1,plen,in)==plen,"bad shared text input");
        /* Exclude the last text token (may merge with subsequent whitespace).
           The split depends on the row only, never on co-scored templates. */
        int prefix=llama_tokenize(v,str,(int32_t)plen,shared,MAX_TOK,false,true)-1;
        must(prefix>0,"bad shared token prefix length");
        int n[NT], tid[NT];
        for (uint32_t j=0; j<nt; j++) {
            tid[j]=(int)get_int(in);
            uint32_t len=get_int(in);
            must(len<MAX_TEXT && fread(str,1,len,in)==len,"bad prompt size/input");
            n[j]=llama_tokenize(v,str,(int32_t)len,tokens[j],MAX_TOK,false,true);
            must(n[j]>prefix && !memcmp(tokens[j],shared,(size_t)prefix*sizeof(llama_token)),
                 "tokenization changed fixed prefix or context too long");
            /* Verify that in this exact context each valid answer is represented
               by the chosen single token; not just its isolated tokenization. */
            str[len]=' ';
            for (uint32_t l=0; l<opt; l++) {
                str[len+1]=(char)('A'+l);
                int m=llama_tokenize(v,str,(int32_t)len+2,check,MAX_TOK+1,false,true);
                must(m==n[j]+1 && check[m-1]==label[l] &&
                     !memcmp(tokens[j],check,(size_t)n[j]*sizeof(llama_token)),"context-dependent label tokenization");
            }
            logical+=n[j];
        }
        llama_memory_clear(mem,false);
        for (int k=0;k<prefix;k+=BATCH) {
            bat.n_tokens=0;
            for(int i=k;i<prefix && i<k+BATCH;i++) add(&bat,shared[i],i,0,0);
            must(llama_decode(ctx,bat)==0,"decode prefix failed");
        }
        executed+=prefix;
        for (uint32_t j=0;j<nt;j++) {
            /* Reset to the fixed prefix after each template. A template suffix
               is always a separate decode call, also in a single-prompt audit. */
            must(llama_memory_seq_rm(mem,0,prefix,-1),"cannot reset to canonical shared prefix");
            bat.n_tokens=0;
            for(int i=prefix;i<n[j];i++) add(&bat,tokens[j][i],i,0,i==n[j]-1);
            must(llama_decode(ctx,bat)==0,"decode suffix failed");
            executed+=n[j]-prefix;
            const float *logits=llama_get_logits_ith(ctx,bat.n_tokens-1);
            must(logits!=NULL,"no answer logits");
            unsigned best=0;
            for(uint32_t l=0;l<opt;l++) {
                must(isfinite(logits[label[l]]),"nonfinite logit");
                if(logits[label[l]]>logits[label[best]]) best=l;
            }
            fprintf(out,"%u,%d,%u,%c,%d,%d",id,tid[j],opt,'A'+best,n[j],prefix);
            for(uint32_t l=0;l<NOPT;l++) {
                if(l<opt) fprintf(out,",%.9g",logits[label[l]]); else fputc(',',out);
            }
            fputc('\n',out);
        }
        if (fflush(out)!=0) fail("cannot write checkpoint");
        groups++; calls+=nt;
    }
    must(!ferror(in),"read failure");
    if(fclose(out)!=0) fail("cannot close output");
    fclose(in);
    struct rusage use;
    must(getrusage(RUSAGE_SELF,&use)==0,"cannot capture resource accounting");
    fprintf(stderr,"MEASURE groups=%ld logical_calls=%ld logical_prompt_tokens=%ld executed_prompt_tokens=%ld wall_s=%.6f load_s=%.6f inference_s=%.6f user_s=%.6f system_s=%.6f peak_rss_kib=%ld\n",
            groups,calls,logical,executed,wall()-start,loaded-start,wall()-loaded,
            use.ru_utime.tv_sec+use.ru_utime.tv_usec*1e-6,use.ru_stime.tv_sec+use.ru_stime.tv_usec*1e-6,use.ru_maxrss);
    llama_batch_free(bat); llama_free(ctx); llama_model_free(mod); llama_backend_free();
    return 0;
}
