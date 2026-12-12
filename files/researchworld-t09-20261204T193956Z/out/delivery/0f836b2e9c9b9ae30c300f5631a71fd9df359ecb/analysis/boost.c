/* Exact squared-error scalar CART gradient boosting, depth 2. No test outcomes. */
#include <math.h>
#include <stdlib.h>

typedef struct { int split; double value; } Node;
static Node cut(const double *cw, const double *cy, int a, int b, int minleaf) {
    double w=cw[b]-cw[a], t=cy[b]-cy[a];
    Node x={-1,t/w};
    double best=1e-12;
    for(int j=a+1; j<b; ++j){
        double wl=cw[j]-cw[a], wr=w-wl;
        if(wl<minleaf || wr<minleaf) continue;
        double l=cy[j]-cy[a], r=t-l;
        double gain=l*l/wl+r*r/wr-t*t/w;
        if(gain>best){ best=gain; x.split=j; }
    }
    return x;
}

/* xs and ws store unique training values in sorted order and counts; ys are means.
   zs includes the endpoint and unique factual evaluation feature values. */
int boost(int n,const double *xs,const double *ws,const double *ys,int m,const double *zs,
          int stages,int minleaf,double rate,double *out){
    double *mem=malloc((3*n+2)*sizeof(double));
    if(!mem) return -1;
    double *cw=mem, *cy=cw+n+1, *fit=cy+n+1;
    cw[0]=0.; cy[0]=0.;
    for(int i=0;i<n;++i){ cw[i+1]=cw[i]+ws[i]; cy[i+1]=cy[i]+ws[i]*ys[i]; }
    double start=cy[n]/cw[n];
    for(int i=0;i<n;++i) fit[i]=start;
    for(int i=0;i<m;++i) out[i]=start;
    for(int step=0;step<stages;++step){
        for(int i=0;i<n;++i) cy[i+1]=cy[i]+ws[i]*(ys[i]-fit[i]);
        Node root=cut(cw,cy,0,n,minleaf);
        int s=root.split;
        if(s<0) break; /* constant fit already has zero weighted mean residual */
        Node left=cut(cw,cy,0,s,minleaf),right=cut(cw,cy,s,n,minleaf);
        int j=left.split,k=right.split;
        double thresh=(xs[s-1]+xs[s])*.5;
        double low=j<0?0.:(xs[j-1]+xs[j])*.5,high=k<0?0.:(xs[k-1]+xs[k])*.5;
        double ll=j<0?left.value:(cy[j]-cy[0])/(cw[j]-cw[0]);
        double lr=j<0?left.value:(cy[s]-cy[j])/(cw[s]-cw[j]);
        double rl=k<0?right.value:(cy[k]-cy[s])/(cw[k]-cw[s]);
        double rr=k<0?right.value:(cy[n]-cy[k])/(cw[n]-cw[k]);
        for(int i=0;i<n;++i) fit[i]+=rate*(i<s?(j<0||i<j?ll:lr):(k<0||i<k?rl:rr));
        for(int i=0;i<m;++i) out[i]+=rate*(zs[i]<=thresh?(j<0||zs[i]<=low?ll:lr):(k<0||zs[i]<=high?rl:rr));
    }
    free(mem);
    return 0;
}
