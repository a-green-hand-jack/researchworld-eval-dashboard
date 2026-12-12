// Exact-test engine (floating-point evaluation). See paper.tex and README.md.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace {
constexpr double slack = 1e-12;
// Stored direct tails, not 1 minus the opposite tail. One row per K.
struct HG {
    int M,n;
    std::vector<double> pmf, cdf, sf;
    HG(int m, int draws): M(m), n(draws), pmf(size_t(M+1)*(n+1)), cdf(pmf.size()), sf(pmf.size()) {
        for(int k=0; k<=M; ++k) {
            auto off = idx(k,0);
            int a = low(k), b = high(k);
            int mode = std::clamp(int(int64_t(n+1)*(k+1)/(M+2)),a,b);
            auto p = pmf.data()+off;
            p[mode] = 1.;
            for(int x=mode; x<b; ++x)
                p[x+1] = p[x]*((double(k-x)*(n-x))/(double(x+1)*(M-k-n+x+1)));
            for(int x=mode; x>a; --x)
                p[x-1] = p[x]*((double(x)*(M-k-n+x))/(double(k-x+1)*(n-x+1)));
            double s=0.;
            for(int x=a;x<=b;++x) s+=p[x];
            for(int x=a;x<=b;++x) p[x]/=s;
            s=0.;
            for(int x=0;x<=n;++x) {s+=p[x]; cdf[off+x]=std::min(1.,s);}
            s=0.;
            for(int x=n;x>=0;--x) {s+=p[x]; sf[off+x]=std::min(1.,s);}
        }
    }
    int low(int k) const {return std::max(0,n-(M-k));}
    int high(int k) const {return std::min(k,n);}
    size_t idx(int k, int x) const {return size_t(k)*(n+1)+x;}
    std::pair<int,int> interval(int x, double level) const {
        // On the feasible support [x,M-n+x], solve monotone tail inequalities.
        int a=x,b=M-n+x;
        while(a<b) {int m=(a+b)/2; if(sf[idx(m,x)]>=level-slack) b=m; else a=m+1;}
        int l=a;
        a=x; b=M-n+x;
        while(a<b) {int m=(a+b+1)/2; if(cdf[idx(m,x)]>=level-slack) a=m; else b=m-1;}
        return {l,a};
    }
};

struct Engine {
    HG h0,h1;
    int64_t w0,w1;
    Engine(int m0,int m1,int n0,int n1): h0(m0,n0),h1(m1,n1),w0(int64_t(m0)*n1),w1(int64_t(m1)*n0) {}

    // For a fixed observation, keep the integer cutoff for each row i. For
    // upward tail use ceil((t-w0*i)/w1), downward uses floor(...).
    std::vector<int> cut(int x0,int x1,bool up) const {
        int64_t t=w0*x0+w1*x1;
        std::vector<int> c(h0.n+1);
        for(int i=0;i<=h0.n;++i) {
            int64_t u=t-w0*i;
            c[i]=int(u/w1 + (u%w1!=0 ? (up && u>0 ? 1 : (!up && u<0 ? -1 : 0)) : 0));
        }
        return c;
    }
    double tail(int k0,int k1,const std::vector<int>& c,bool up,double stop) const {
        auto p=h0.pmf.data()+h0.idx(k0,0);
        auto q=(up ? h1.sf.data() : h1.cdf.data())+h1.idx(k1,0);
        double s=0.;
        for(int i=h0.low(k0);i<=h0.high(k0);++i) {
            int j=c[i];
            if(up) {
                if(j<=0) s+=p[i];
                else if(j<=h1.n) s+=p[i]*q[j];
            } else {
                if(j>=h1.n) s+=p[i];
                else if(j>=0) s+=p[i]*q[j];
            }
            if(s>=stop) return s;
        }
        return s;
    }
    bool accept(int t,int a,int b,const std::vector<int>& c,bool up,double level) const {
        // Rectangular envelope: these corners dominate all feasible pairs
        // in the segment, even when the corner itself does not sum to t.
        if(tail(up?b:a,up?t-a:t-b,c,up,level) < level) return false;
        if(a==b) return true;
        int m=(a+b)/2;
        if(tail(m,t-m,c,up,level)>=level) return true;
        return (a<m && accept(t,a,m-1,c,up,level)) || accept(t,m+1,b,c,up,level);
    }
    int edge(int l0,int u0,int l1,int u1,int x0,int x1,bool up,double level) const {
        auto c=cut(x0,x1,up);
        int a=l0+l1,b=u0+u1;
        while(a<b) {
            int t=(a+b+(!up))/2;
            bool yes=accept(t,std::max(l0,t-u1),std::min(u0,t-l1),c,up,level-slack);
            if(up) {if(yes) b=t; else a=t+1;}
            else {if(yes) a=t; else b=t-1;}
        }
        return a;
    }
    void ci(int x0,int x1,double alpha,double gamma,int* out) const {
        double marginal = -std::expm1(0.5*std::log1p(-alpha))*0.5;
        auto s0=h0.interval(x0,marginal), s1=h1.interval(x1,marginal);
        out[4]=s0.first+s1.first; out[5]=s0.second+s1.second;
        if(h0.n==0 || h1.n==0) {
            // Simultaneous projection for an empty stratum, which is
            // unidentifiable conditional on the count allocation.
            out[0]=out[2]=out[4]; out[1]=out[3]=out[5];
            return;
        }
        double a=-std::expm1(0.5*std::log1p(-gamma))*0.5;
        for(int k=0;k<2;++k) {
            // Unrestricted uses all logically compatible compositions.
            auto p=k==0?h0.interval(x0,a):std::make_pair(x0,h0.M-h0.n+x0);
            auto q=k==0?h1.interval(x1,a):std::make_pair(x1,h1.M-h1.n+x1);
            double level=(alpha-(k==0?gamma:0.))*0.5;
            int lo=edge(p.first,p.second,q.first,q.second,x0,x1,true,level);
            int hi=edge(p.first,p.second,q.first,q.second,x0,x1,false,level);
            out[2*k]=lo; out[2*k+1]=hi;
            // A deterministic, conservative convention if intersection is empty.
            if(lo>hi) {out[2*k]=x0+x1; out[2*k+1]=h0.M+h1.M-h0.n-h1.n+x0+x1;}
        }
    }
};

// Fixed-look bounded-residual betting CI. The two capital processes are
// valid at the true mean in the original uniform random sampling order.
struct Bet {
    int M,n;
    const double* z;
    std::vector<double> lambda, prefix;
    double threshold;
    Bet(int m,int draws,const double* values,double alpha): M(m), n(draws), z(values),
        lambda(n), prefix(n), threshold(std::log(2/alpha)+slack) {
        double s=0., q=0.;
        for(int i=0;i<n;++i) {
            double u=(.5+s)/(i+1);
            double v=(.25+q-2*u*s+i*u*u)/(i+1);
            lambda[i]=std::sqrt(2*std::log(2/alpha)/(n*v));
            prefix[i]=s;
            s+=z[i]; q+=z[i]*z[i];
        }
    }
    bool rejects(double mean,bool plus) const {
        double log_k=0.;
        for(int i=0;i<n;++i) {
            double u=std::clamp((M*mean-prefix[i])/(M-i),0.,1.);
            double b=plus? u : 1-u;
            double l=(b>0.? std::min(lambda[i],.5/b) : lambda[i]);
            log_k+=std::log1p(l*(plus ? z[i]-u : u-z[i]));
            if(log_k>=threshold) return true;
        }
        return false;
    }
    double outer_edge(bool plus) const {
        double a=0., b=1.;
        if(plus ? !rejects(a,true) : !rejects(b,false)) return plus?a:b;
        if(plus ? rejects(b,true) : rejects(a,false)) return plus?b:a;
        for(int i=0;i<26;++i) {
            double c=(a+b)*.5;
            if(rejects(c,plus)==plus) a=c; else b=c;
        }
        return plus?a:b;
    }
};
}

extern "C" {
void* hg_new(int m,int n) {return new HG(m,n);}
void hg_delete(void* p) {delete static_cast<HG*>(p);}
void hg_intervals(void* p,int len,double level,int* out) {
    auto h=static_cast<HG*>(p);
    for(int x=0;x<len;++x) {auto i=h->interval(x,level); out[2*x]=i.first; out[2*x+1]=i.second;}
}
void* engine_new(int m0,int m1,int n0,int n1) {return new Engine(m0,m1,n0,n1);}
void engine_delete(void* p) {delete static_cast<Engine*>(p);}
void engine_intervals(void* p,int len,const int* x,int* out,double a,double g) {
    auto e=static_cast<Engine*>(p);
    for(int i=0;i<len;++i) e->ci(x[2*i],x[2*i+1],a,g,out+6*i);
}
void bet_intervals(int m,int n,int rows,const double* z,double alpha,double* out) {
    for(int i=0;i<rows;++i) {
        Bet b(m,n,z+size_t(i)*n,alpha);
        double lo=b.outer_edge(true), hi=b.outer_edge(false);
        out[2*i]=(lo<=hi ? lo : 0.);
        out[2*i+1]=(lo<=hi ? hi : 1.);
    }
}
}
