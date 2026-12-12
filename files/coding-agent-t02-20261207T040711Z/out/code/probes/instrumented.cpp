// Float32 full-batch quadratic MLP, row-major BLAS. Command line documented in run.py.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <numeric>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>
extern "C" void scipy_cblas_sgemm(int,int,int,int,int,int,float,const float*,int,const float*,int,float,float*,int);
extern "C" void scipy_openblas_set_num_threads(int);
using F=std::vector<float>;
constexpr int N=111,T=112;
void mm(int ta,int tb,int m,int n,int k,const F& a,const F& b,F& c,float alpha=1){
 scipy_cblas_sgemm(101,ta,tb,m,n,k,alpha,a.data(),ta==N?k:m,b.data(),tb==N?n:k,0,c.data(),n);
}
struct Matrix {
 F x,g,m,v;
 explicit Matrix(int n):x(n),g(n),m(n),v(n){}
 void update(float lr,float wd,float c1,float c2){
  const float decay=1-lr*wd, eps=1e-8f;
  for(size_t i=0;i<x.size();++i){
   m[i]=.9f*m[i]+.1f*g[i]; v[i]=.99f*v[i]+.01f*g[i]*g[i];
   x[i]=decay*x[i]-lr*(m[i]*c1)/(std::sqrt(v[i]*c2)+eps);
  }
 }
};
int main(int argc,char**argv){
 if(argc!=12) return 2;
 const int p=std::stoi(argv[1]), w=std::stoi(argv[2]), steps=std::stoi(argv[3]), ck=std::stoi(argv[4]);
 const auto split=std::stoull(argv[5]), init=std::stoull(argv[6]);
 const double fraction=std::stod(argv[7]); const float decay=std::stof(argv[8]), lr=std::stof(argv[9]), scale=std::stof(argv[10]);
 const std::string variant=argv[11];
 if(p<2 || w<1 || steps<1 || ck<1 || steps%ck || fraction<=0 || fraction>=1 || !std::isfinite(decay) || scale<=0 || lr<=0 || (variant!="learned" && variant!="frozen" && variant!="shuffle" && variant!="subtract")) return 2;
 scipy_openblas_set_num_threads(1);
 int nt=p*p, n=int(fraction*nt); float sw = 1.f/std::sqrt(float(w));
 std::vector<int> ids(nt), ys(nt), residues(nt);
 std::iota(ids.begin(),ids.end(),0); std::mt19937_64 srng(split), rng(init);
 std::shuffle(ids.begin(),ids.end(),srng);
 for(int i=0;i<nt;i++) residues[i]=ys[i]=(ids[i]/p + (variant=="subtract" ? p-ids[i]%p : ids[i]%p))%p;
 if(variant=="shuffle"){ std::mt19937_64 prng(split^0x6f03a9ab8f0192d3ULL); std::shuffle(ys.begin(),ys.begin()+n,prng); }
 Matrix u(2*p*w), v(w*p); std::normal_distribution<float> normal(0.f,1.f);
 // Draw in unit-major order so units shared across widths have matching draws; each block/stream independent.
 for(int j=0;j<w;j++){
  for(int i=0;i<2*p;i++) u.x[i*w+j]=normal(rng)*scale/std::sqrt(float(p));
  for(int k=0;k<p;k++) v.x[j*p+k]=normal(rng)*scale;
 }
 F u0=u.x;
 F z(nt*w), h(nt*w), g(nt*w), f(nt*p), centers(p*p);
 auto forward=[&](int count){
  for(int i=0;i<count;++i){
   int a=ids[i]/p,b=p+ids[i]%p;
   for(int j=0;j<w;++j){float t=u.x[a*w+j]+u.x[b*w+j];z[i*w+j]=t; h[i*w+j]=t*t;}
  }
  mm(N,N,count,p,w,h,v.x,f,sw);
 };
 printf("step,train_correct,test_correct,train_loss,test_loss,orbit_acc,orbit_rms,residual_rms,test_rule_margin,test_residual_margin,feature_move,weight_rms,r25_correct,r50_correct,r75_correct,loo_n,loo_correct\n");
 for(int step=0;;++step){
  const bool obs=step%ck==0;
  forward(obs?nt:n);
  F ho;
  std::vector<int> hn;
  if(obs){ std::fill(centers.begin(),centers.end(),0.f); ho.resize(p*p); hn.resize(p); }
  int train=0,test=0; double trainloss=0,testloss=0;
  for(int i=0;i<(obs?nt:n);++i){
   float* row=f.data()+i*p;
   float* it=std::max_element(row,row+p); float mx=*it, targ=row[ys[i]];
   if(obs){
    (i<n?train:test)+=(int(it-row)==ys[i]);
    int r=residues[i];
    float mean=std::accumulate(row,row+p,0.f)/p;
    for(int c=0;c<p;c++) centers[r*p+c]+=(row[c]-mean)/p;
    if(i>=n){ ++hn[r];for(int c=0;c<p;c++) ho[r*p+c]+=row[c]-mean; }
   }
   if(!obs){
    float s=0;
    for(int c=0;c<p;c++){float e=std::exp(row[c]-mx);row[c]=e;s+=e;}
    float inv=1.f/(s*n);for(int c=0;c<p;c++) row[c]*=inv;
    row[ys[i]]-=1.f/n;
   }else{
    float s=0;for(int c=0;c<p;c++) s+=std::exp(row[c]-mx);
    (i<n?trainloss:testloss)+=std::log(s)+mx-targ;
   }
  }
  if(obs){
   if(!std::isfinite(trainloss+testloss)) return 3;
   double om=0,rm=0,m1=0,m2=0,dist=0,norm=0; int oa=0, loo_n=0, loo_correct=0, att_correct[3]={0,0,0};
   for(int i=0;i<nt;i++){
    int r=residues[i];
    float* row=f.data()+i*p; float* proj=centers.data()+r*p;
    double mean=std::accumulate(row,row+p,0.)/p;
    int rival=(r==0?1:0);
    for(int c=0;c<p;c++) if(c!=r && row[c]>row[rival]) rival=c;
    for(int c=0;c<p;c++){double q=proj[c], res=row[c]-mean-q; om+=q*q;rm+=res*res;}
    if(i>=n){
     if(hn[r]>1){
      ++loo_n;
      int pred=0; double best=-INFINITY;
      for(int c=0;c<p;c++){
       double score=ho[r*p+c]-(row[c]-mean);
       if(score>best){best=score; pred=c;}
      }
      loo_correct+=(pred==r);
     }
     oa+=(std::max_element(proj,proj+p)-proj==r);
     double a=proj[r]-proj[rival];m1+=a;m2+=row[r]-row[rival]-a;
     for(int k=0;k<3;++k){
      float alpha=.25f*(k+1);
      int pred=0;float best=-INFINITY;
      for(int c=0;c<p;c++){
       // Class-independent centered-logit offsets do not affect argmax.
       float score=(1-alpha)*proj[c]+alpha*row[c];
       if(score>best){ best=score;pred=c; }
      }
      att_correct[k]+=(pred==r);
     }
    }
   }
   for(size_t j=0;j<u.x.size();j++){double e=u.x[j]-u0[j];dist+=e*e;norm+=double(u.x[j])*u.x[j];}
   for(float x:v.x)norm+=double(x)*x;
   printf("%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%d,%d,%d,%d,%d\n",step,train,test,trainloss/n,testloss/(nt-n),double(oa)/(nt-n),std::sqrt(om/nt/p),std::sqrt(rm/nt/p),m1/(nt-n),m2/(nt-n),std::sqrt(dist/u.x.size()),std::sqrt(norm/(u.x.size()+v.x.size())),att_correct[0],att_correct[1],att_correct[2],loo_n,loo_correct);
   if(step==steps) break;
   for(int i=0;i<n;++i){float* row=f.data()+i*p;float mx=*std::max_element(row,row+p),s=0;
    for(int c=0;c<p;c++){float e=std::exp(row[c]-mx);row[c]=e;s+=e;}
    float inv=1.f/(s*n);for(int c=0;c<p;c++) row[c]*=inv;
    row[ys[i]]-=1.f/n;
   }
  }
  mm(T,N,w,p,n,h,f,v.g,sw);
  if(variant!="frozen"){
   mm(N,T,n,w,p,f,v.x,g,2.f*sw);
   std::fill(u.g.begin(),u.g.end(),0.f);
   for(int i=0;i<n;++i){int a=ids[i]/p,b=p+ids[i]%p;for(int j=0;j<w;++j){float d=g[i*w+j]*z[i*w+j];u.g[a*w+j]+=d;u.g[b*w+j]+=d;}}
  }
  const float c1=1/(1-std::pow(.9,step+1)),c2=1/(1-std::pow(.99,step+1));
  if(variant!="frozen") u.update(lr,decay,c1,c2);
  v.update(lr,decay,c1,c2);
 }
}
