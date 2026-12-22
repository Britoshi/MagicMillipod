/* Two-layer grid router for make_signals.py.  A* search (Hart, Nilsson, Raphael 1968; Lee 1961 maze routing) inside
 * negotiated-congestion rip-up and reroute (PathFinder: McMurchie & Ebeling, FPGA '95).  Reads a job file, writes routes.
 * Job lines:  G w clear viadia sclear viacost iters            (track width, clearance to fixed copper, via, signal-signal clearance)
 *             P id layers net vblock extra n x y ...           (fixed polygon; net -2 = blocks all nets; vblock 1 = blocks all vias)
 *             K layers cost x0 y0 x1 y1                        (soft cost box)
 *             N net nclusters { k id ... }                     (net to route: clusters of polygon ids that are already joined)
 * Out lines:  S net layer x0 y0 x1 y1 | V net x y | F net missing | O overlaps iterations                                    */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define G 0.05   /* 0.1 misses the 0.09 mm wide centre-line band between two 1.8 mm pads on a 2.54 mm pitch */
#define NX 3001
#define NY 2001
#define HW 1.4f /* weighted A* (Pohl 1970) */
#define NN (NX*NY)
#define BW 150.0
#define BH 100.0
typedef struct { int id, layers, net, vblock, n; double extra, *p; } Poly;
typedef struct { int *v, n, cap; } Vec;
typedef struct { int net, ncl; Vec *cl; Vec path; Vec claimT, claimV; int missing, walled; } Net;
static void push(Vec *a, int x){ if(a->n==a->cap){ a->cap=a->cap?a->cap*2:16; a->v=realloc(a->v,a->cap*sizeof(int)); } a->v[a->n++]=x; }
static Poly *P; static int np, capp; static Net *N; static int nn;
static int *stT[2], *stV; static float *soft[2], *histT[2], *histV; static unsigned short *occT[2], *occV;
static double W=0.25, CL=0.2, VD=0.6, SCL=0.25, VC=15; static int ITERS=60;

static double pdist(const Poly *q, double x, double y){
  int in=0; double best=1e18;
  for(int i=0,j=q->n-1;i<q->n;j=i++){
    double ax=q->p[2*j],ay=q->p[2*j+1],bx=q->p[2*i],by=q->p[2*i+1];
    if(((ay>y)!=(by>y)) && x<(bx-ax)*(y-ay)/(by-ay)+ax) in=!in;
    double dx=bx-ax,dy=by-ay,L=dx*dx+dy*dy,t=L>0?((x-ax)*dx+(y-ay)*dy)/L:0;
    t=t<0?0:t>1?1:t; double ex=x-ax-t*dx,ey=y-ay-t*dy,d=ex*ex+ey*ey; if(d<best)best=d;
  }
  return in?-sqrt(best):sqrt(best);
}
static void own(int *m, int k, int net){ if(m[k]==-1) m[k]=net; else if(m[k]!=net) m[k]=-2; }
/* interior by scanline, then a band along every edge: cost follows the outline, not the area */
static int cmpx(const void *a,const void *b){ double d=*(const double*)a-*(const double*)b; return d<0?-1:d>0; }
static void mark(const Poly *q,int k,int inT,int inV){
  if(inT) for(int l=0;l<2;l++) if(q->layers>>l&1) own(stT[l],k,q->net);
  if(inV) own(stV,k,q->vblock?-2:q->net);
}
static void stamp_poly(const Poly *q){
  double dT=CL+W/2+q->extra+0.001, dV=CL+VD/2+q->extra+0.001, r=(dT>dV?dT:dV);
  double y0=1e9,y1=-1e9; for(int i=0;i<q->n;i++){ double y=q->p[2*i+1]; if(y<y0)y0=y; if(y>y1)y1=y; }
  double *x=malloc(q->n*sizeof(double));
  for(int j=(int)ceil(y0/G);j<=(int)floor(y1/G);j++){ if(j<0||j>=NY) continue; double y=j*G+1e-6; int m=0;
    for(int i=0,k=q->n-1;i<q->n;k=i++){ double ax=q->p[2*k],ay=q->p[2*k+1],bx=q->p[2*i],by=q->p[2*i+1];
      if((ay>y)!=(by>y)) x[m++]=(bx-ax)*(y-ay)/(by-ay)+ax; }
    qsort(x,m,sizeof(double),cmpx);
    for(int a=0;a+1<m;a+=2) for(int i=(int)ceil(x[a]/G);i<=(int)floor(x[a+1]/G);i++) if(i>=0&&i<NX) mark(q,j*NX+i,dT>0,dV>0);
  }
  free(x);
  if(r<=0) return;
  for(int e=0,f=q->n-1;e<q->n;f=e++){
    double ax=q->p[2*f],ay=q->p[2*f+1],bx=q->p[2*e],by=q->p[2*e+1],dx=bx-ax,dy=by-ay,L=dx*dx+dy*dy;
    int i0=(int)floor(((ax<bx?ax:bx)-r)/G),i1=(int)ceil(((ax>bx?ax:bx)+r)/G),j0=(int)floor(((ay<by?ay:by)-r)/G),j1=(int)ceil(((ay>by?ay:by)+r)/G);
    if(i0<0)i0=0; if(j0<0)j0=0; if(i1>NX-1)i1=NX-1; if(j1>NY-1)j1=NY-1;
    for(int j=j0;j<=j1;j++) for(int i=i0;i<=i1;i++){
      double px=i*G-ax,py=j*G-ay,t=L>0?(px*dx+py*dy)/L:0; t=t<0?0:t>1?1:t; double ex=px-t*dx,ey=py-t*dy,d=ex*ex+ey*ey;
      mark(q,j*NX+i,dT>0&&d<dT*dT,dV>0&&d<dV*dV);
    }
  }
}
/* claims: cells a routed net forbids to other nets */
static int HARD; static unsigned char *ban[2], *banV; static int bannet=-99; static int *markT[2], *markV; static int stampid;
static void claim_disc(Net *t, int isvia, int l, int i, int j, double r){
  int R=(int)ceil(r/G);
  for(int dj=-R;dj<=R;dj++) for(int di=-R;di<=R;di++){
    if(di*di+dj*dj >= (r/G)*(r/G)-1e-6) continue;
    int x=i+di,y=j+dj; if(x<0||y<0||x>=NX||y>=NY) continue; int k=y*NX+x;
    if(isvia){ if(markV[k]!=stampid){ markV[k]=stampid; occV[k]++; push(&t->claimV,k);} }
    else { if(markT[l][k]!=stampid){ markT[l][k]=stampid; occT[l][k]++; push(&t->claimT,l*NN+k);} }
  }
}
static void claim(Net *t){
  stampid++;
  double tt=W+SCL, tv=W/2+VD/2+SCL, vv=VD+CL;
  for(int a=0;a<t->path.n;a++){
    int e=t->path.v[a]; if(e<0) continue;           /* -1 separates branches */
    int l=e/NN,k=e%NN,i=k%NX,j=k/NX;
    claim_disc(t,0,l,i,j,tt); claim_disc(t,1,0,i,j,tv);
    if(a+1<t->path.n && t->path.v[a+1]>=0 && t->path.v[a+1]/NN!=l){
      claim_disc(t,0,0,i,j,tv); claim_disc(t,0,1,i,j,tv); claim_disc(t,1,0,i,j,vv); }
  }
}
static void unclaim(Net *t){
  for(int a=0;a<t->claimT.n;a++){ int e=t->claimT.v[a]; occT[e/NN][e%NN]--; }
  for(int a=0;a<t->claimV.n;a++) occV[t->claimV.v[a]]--;
  t->claimT.n=t->claimV.n=0;
}
/* binary heap */
typedef struct { float f; int k; } H; static H *hp; static int hn,hcap;
static void hpush(float f,int k){ if(hn==hcap){hcap=hcap?hcap*2:1<<16; hp=realloc(hp,hcap*sizeof(H));}
  int i=hn++; while(i>0){int p=(i-1)/2; if(hp[p].f<=f)break; hp[i]=hp[p]; i=p;} hp[i].f=f; hp[i].k=k; }
static int hpop(void){ int r=hp[0].k; H x=hp[--hn]; int i=0; for(;;){int c=2*i+1; if(c>=hn)break; if(c+1<hn&&hp[c+1].f<hp[c].f)c++; if(hp[c].f>=x.f)break; hp[i]=hp[c]; i=c;} if(hn)hp[i]=x; return r; }
static float *dist_; static int *par, *seen, *closed, *isT, *inTree; static signed char *dirn; static int run_;

static int cmpd(const void *a,const void *b){ double d=*(const double*)a-*(const double*)b; return d<0?-1:d>0; }
static void scan(Net *t,const Poly *q,Vec *out){
  double y0=1e9,y1=-1e9; for(int i=0;i<q->n;i++){ double y=q->p[2*i+1]; if(y<y0)y0=y; if(y>y1)y1=y; }
  double *x=malloc(q->n*sizeof(double));
  for(int j=(int)ceil(y0/G);j<=(int)floor(y1/G);j++){ if(j<0||j>=NY) continue; double y=j*G+1e-5; int m=0;
    for(int i=0,k=q->n-1;i<q->n;k=i++){ double ax=q->p[2*k],ay=q->p[2*k+1],bx=q->p[2*i],by=q->p[2*i+1];
      if((ay>y)!=(by>y)) x[m++]=(bx-ax)*(y-ay)/(by-ay)+ax; }
    qsort(x,m,sizeof(double),cmpd);
    for(int a=0;a+1<m;a+=2) for(int i=(int)ceil((x[a]+0.1)/G);i<=(int)floor((x[a+1]-0.1)/G);i++){ if(i<0||i>=NX) continue;
      for(int l=0;l<2;l++) if(q->layers>>l&1){ int k=j*NX+i; if(stT[l][k]==-1||stT[l][k]==t->net) push(out,l*NN+k); } } }
  free(x);
}
static void cells_of(Net *t, int c, Vec *out){
  for(int m=0;m<t->cl[c].n;m++){
    int id=t->cl[c].v[m];
    for(int q=0;q<np;q++) if(P[q].id==id){
      if(P[q].n>64){ scan(t,&P[q],out); continue; }
      double x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
      for(int i=0;i<P[q].n;i++){ double x=P[q].p[2*i],y=P[q].p[2*i+1]; if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y; }
      for(double margin=0.12;margin>-0.01;margin-=0.06){
        int found=0;
        for(int j=(int)ceil(y0/G);j<=(int)floor(y1/G);j++) for(int i=(int)ceil(x0/G);i<=(int)floor(x1/G);i++){
          if(i<0||j<0||i>=NX||j>=NY) continue;
          if(pdist(&P[q],i*G,j*G) > -margin) continue;
          for(int l=0;l<2;l++) if(P[q].layers>>l&1){ int k=j*NX+i; if(stT[l][k]==-1||stT[l][k]==t->net){ push(out,l*NN+k); found=1; } }
        }
        if(found) break;
      }
    }
  }
}
static const int DI[8]={1,1,0,-1,-1,-1,0,1}, DJ[8]={0,1,1,1,0,-1,-1,-1};
static float ncost(int l,int k,float pf){ return (1+soft[l][k]+histT[l][k])*(1+pf*occT[l][k]); }
static void route(Net *t, float pf){
  Vec *cells=calloc(t->ncl,sizeof(Vec));
  for(int c=0;c<t->ncl;c++) cells_of(t,c,&cells[c]);
  char *done=calloc(t->ncl,1); Vec tree={0}; for(int c=1;c<t->ncl;c++) if(!t->cl[c].n) done[c]=1;
  t->path.n=0; t->missing=0; done[0]=1;
  for(int a=0;a<cells[0].n;a++) push(&tree,cells[0].v[a]);
  for(int step=1;step<t->ncl;step++){
    run_++;
    int bx0=NX,by0=NY,bx1=0,by1=0, any=0;
    int pick=0; { double best=1e18;   /* Prim: aim at the cluster nearest the tree, so the heuristic has something to steer by */
      for(int c=1;c<t->ncl;c++) if(!done[c] && cells[c].n){ int e=cells[c].v[cells[c].n/2]; double ci=(e%NN)%NX, cj=(e%NN)/NX;
        for(int a=0;a<tree.n;a+=8){ int u=tree.v[a]; double dx=(u%NN)%NX-ci, dy=(u%NN)/NX-cj, d=dx*dx+dy*dy; if(d<best){ best=d; pick=c; } } } }
    if(pick) for(int c=pick,once=1;once;once=0) for(int a=0;a<cells[c].n;a++){ int e=cells[c].v[a]; isT[e]=run_*1024+c; int i=(e%NN)%NX,j=(e%NN)/NX;
      if(i<bx0)bx0=i; if(i>bx1)bx1=i; if(j<by0)by0=j; if(j>by1)by1=j; any=1; }
    if(!any) break;
    #define HEUR(i,j) ({ int dx=(i)<bx0?bx0-(i):(i)>bx1?(i)-bx1:0, dy=(j)<by0?by0-(j):(j)>by1?(j)-by1:0; (float)((dx>dy?dx:dy)+0.4142f*(dx<dy?dx:dy)); })
    hn=0;
    for(int a=0;a<tree.n;a++){ int e=tree.v[a]; if(seen[e]==run_) continue; seen[e]=run_; dist_[e]=0; par[e]=-1; dirn[e]=-1; hpush(HW*HEUR((e%NN)%NX,(e%NN)/NX),e); }
    int found=-1;
    while(hn){
      int e=hpop(); if(closed[e]==run_) continue; closed[e]=run_;
      if(isT[e]/1024==run_){ found=e; break; }
      int l=e/NN,k=e%NN,i=k%NX,j=k/NX; float g=dist_[e];
      for(int d=0;d<8;d++){
        int x=i+DI[d],y=j+DJ[d]; if(x<0||y<0||x>=NX||y>=NY) continue; int nk=y*NX+x,ne=l*NN+nk;
        if(closed[ne]==run_) continue; if(stT[l][nk]!=-1 && stT[l][nk]!=t->net) continue; if(HARD && occT[l][nk]) continue; if(t->net==bannet && ban[l][nk]) continue;
        float c=((d&1)?1.4142f:1.0f)*ncost(l,nk,pf);
        if(dirn[e]>=0 && dirn[e]!=d){ int df=abs(dirn[e]-d); if(df>4)df=8-df; c+=0.2f*df*df; }
        float ng=g+c;
        if(seen[ne]!=run_ || ng<dist_[ne]){ seen[ne]=run_; dist_[ne]=ng; par[ne]=e; dirn[ne]=d; hpush(ng+HW*HEUR(x,y),ne); }
      }
      if((stV[k]==-1||stV[k]==t->net) && !(t->net==bannet && banV[k]) && !(HARD && (occV[k]||occT[0][k]||occT[1][k]))){
        int ne=(1-l)*NN+k;
        if(closed[ne]!=run_ && (stT[1-l][k]==-1||stT[1-l][k]==t->net)){
          float ng=g+(float)(VC*0.1/G)*(1+histV[k])*(1+pf*occV[k]) + pf*(occT[0][k]+occT[1][k]);
          if(seen[ne]!=run_ || ng<dist_[ne]){ seen[ne]=run_; dist_[ne]=ng; par[ne]=e; dirn[ne]=-1; hpush(ng+HW*HEUR(i,j),ne); }
        }
      }
    }
    if(found<0){
      if(!HARD){   /* soft costs never wall anything off, so this is fixed copper: drop that cluster for good and say so once */
        int e=cells[pick].v[0]; fprintf(stderr,"net %d: walled in by fixed copper at %.2f %.2f\n",t->net,(e%NN)%NX*G,(e%NN)/NX*G); t->cl[pick].n=0; t->walled++; done[pick]=1; continue; }
      t->missing++; done[pick]=1; continue; }
    int c=isT[found]%1024; done[c]=1;
    for(int e=found;e>=0;e=par[e]){ push(&t->path,e); push(&tree,e); }
    push(&t->path,-1);
    for(int a=0;a<cells[c].n;a++) push(&tree,cells[c].v[a]);
  }
  for(int c=0;c<t->ncl;c++) free(cells[c].v); free(cells); free(done); free(tree.v);
}
static int conflicts(Net *t, int addhist){
  int bad=0;
  for(int a=0;a<t->path.n;a++){
    int e=t->path.v[a]; if(e<0) continue; int l=e/NN,k=e%NN;
    if(occT[l][k]>1){ bad++; if(addhist) histT[l][k]+=1.0f; }
    if(a+1<t->path.n && t->path.v[a+1]>=0 && t->path.v[a+1]/NN!=l){
      if(occV[k]>1 || occT[0][k]>1 || occT[1][k]>1){ bad++; if(addhist){ histV[k]+=1.0f; histT[0][k]+=0.5f; histT[1][k]+=0.5f; } } }
  }
  return bad;
}
int main(int argc,char **argv){
  FILE *f=fopen(argv[1],"r"), *o=fopen(argv[2],"w"); if(!f||!o) return 2;
  for(int l=0;l<2;l++){ stT[l]=malloc(NN*sizeof(int)); memset(stT[l],0xff,NN*sizeof(int)); soft[l]=calloc(NN,4); histT[l]=calloc(NN,4); occT[l]=calloc(NN,2); markT[l]=calloc(NN,4); }
  ban[0]=calloc(NN,1); ban[1]=calloc(NN,1); banV=calloc(NN,1); stV=malloc(NN*sizeof(int)); memset(stV,0xff,NN*sizeof(int)); histV=calloc(NN,4); occV=calloc(NN,2); markV=calloc(NN,4);
  dist_=calloc(2*NN,4); par=calloc(2*NN,4); seen=calloc(2*NN,4); closed=calloc(2*NN,4); isT=calloc(2*NN,4); dirn=calloc(2*NN,1);
  char tag[4];
  while(fscanf(f,"%3s",tag)==1){
    if(tag[0]=='G'){ if(fscanf(f,"%lf %lf %lf %lf %lf %d",&W,&CL,&VD,&SCL,&VC,&ITERS)!=6) return 3; }
    else if(tag[0]=='P'){ if(np==capp){capp=capp?capp*2:256; P=realloc(P,capp*sizeof(Poly));} Poly *q=&P[np++];
      if(fscanf(f,"%d %d %d %d %lf %d",&q->id,&q->layers,&q->net,&q->vblock,&q->extra,&q->n)!=6) return 3;
      q->p=malloc(2*q->n*sizeof(double)); for(int i=0;i<2*q->n;i++) if(fscanf(f,"%lf",&q->p[i])!=1) return 3; }
    else if(tag[0]=='B'){ int code,mask,v; double x0,y0,x1,y1; if(fscanf(f,"%d %d %d %lf %lf %lf %lf",&code,&mask,&v,&x0,&y0,&x1,&y1)!=7) return 3; bannet=code;
      for(int j=0;j<NY;j++) for(int i=0;i<NX;i++) if(i*G>=x0&&i*G<=x1&&j*G>=y0&&j*G<=y1){ int k=j*NX+i; for(int l=0;l<2;l++) if(mask>>l&1) ban[l][k]=1; if(v) banV[k]=1; } }
    else if(tag[0]=='K'){ int layers; double c,x0,y0,x1,y1; if(fscanf(f,"%d %lf %lf %lf %lf %lf",&layers,&c,&x0,&y0,&x1,&y1)!=6) return 3;
      for(int j=0;j<NY;j++) for(int i=0;i<NX;i++) if(i*G>=x0&&i*G<=x1&&j*G>=y0&&j*G<=y1) for(int l=0;l<2;l++) if(layers>>l&1) soft[l][j*NX+i]+=c; }
    else if(tag[0]=='N'){ N=realloc(N,(nn+1)*sizeof(Net)); Net *t=&N[nn++]; memset(t,0,sizeof(Net));
      if(fscanf(f,"%d %d",&t->net,&t->ncl)!=2) return 3; t->cl=calloc(t->ncl,sizeof(Vec));
      for(int c=0;c<t->ncl;c++){ int k,id; if(fscanf(f,"%d",&k)!=1) return 3; while(k--){ if(fscanf(f,"%d",&id)!=1) return 3; push(&t->cl[c],id); } } }
  }
  for(int q=0;q<np;q++) if(!(nn==1 && P[q].n>64 && P[q].net==N[0].net)) stamp_poly(&P[q]);
  /* board edge: copper 0.5 inside */
  for(int j=0;j<NY;j++) for(int i=0;i<NX;i++){ double e=fmin(fmin(i*G,BW-i*G),fmin(j*G,BH-j*G)); int k=j*NX+i;
    if(e<0.5+W/2){stT[0][k]=-2;stT[1][k]=-2;} if(e<0.5+VD/2) stV[k]=-2; }
  float pf=0.5f; int it, total=0;
  for(it=0;it<ITERS;it++){
    for(int a2=0;a2<nn;a2++){
      Net *t=&N[(it&1)?nn-1-a2:a2];
      if(it && !conflicts(t,0)) continue;
      unclaim(t); route(t,pf); claim(t);
    }
    total=0; for(int a=0;a<nn;a++) total+=conflicts(&N[a],1);
    fprintf(stderr,"it %d overlaps %d\n",it,total);
    if(!total) break;
    pf*=1.35f; if(pf>40) pf=40;
    if(it==45 && SCL>CL){ for(int a=0;a<nn;a++) unclaim(&N[a]); SCL=CL; for(int a=0;a<nn;a++) claim(&N[a]); fprintf(stderr,"signal-signal clearance down to %.2f\n",CL); }
  }
  if(total){    /* make the result legal: reroute the clashing nets one by one round everything else; what cannot go is reported */
    char *cl=calloc(nn,1); for(int a=0;a<nn;a++) cl[a]=conflicts(&N[a],0)>0;
    for(int a=0;a<nn;a++) if(cl[a]) unclaim(&N[a]);
    HARD=1; for(int a=0;a<nn;a++) if(cl[a]){ route(&N[a],0); claim(&N[a]); }
    total=0; for(int a=0;a<nn;a++) total+=conflicts(&N[a],0);
  }
  for(int a=0;a<nn;a++){ Net *t=&N[a];
    if(t->missing+t->walled) fprintf(o,"F %d %d\n",t->net,t->missing+t->walled);
    if(conflicts(t,0)){ fprintf(o,"C %d\n",t->net); int last=-1000;
      for(int a2=0;a2<t->path.n;a2++){ int e=t->path.v[a2]; if(e<0) continue; int l=e/NN,k=e%NN; if((occT[l][k]>1||(occV[k]>1&&a2+1<t->path.n&&t->path.v[a2+1]>=0&&t->path.v[a2+1]/NN!=l))&&abs(a2-last)>40){ fprintf(o,"X %d %d %.1f %.1f\n",t->net,l,(k%NX)*G,(k/NX)*G); last=a2; } } }
    for(int s=0;s<t->path.n;){
      int e=s; while(e<t->path.n && t->path.v[e]>=0) e++;
      int st=s;
      for(int q=s+1;q<e;q++){
        int A=t->path.v[q-1],B=t->path.v[q];
        int brk = (q+1>=e); 
        if(A/NN!=B/NN){ fprintf(o,"V %d %.3f %.3f\n",t->net,(A%NN)%NX*G,(A%NN)/NX*G); st=q; }
        if(q+1<e){ int C=t->path.v[q+1]; if(C/NN!=B/NN || C-B!=B-A) brk=1; }
        if(brk && st<q){ int S=t->path.v[st]; fprintf(o,"S %d %d %.3f %.3f %.3f %.3f\n",t->net,B/NN,(S%NN)%NX*G,(S%NN)/NX*G,(B%NN)%NX*G,(B%NN)/NX*G); st=q; }
      }
      s=e+1;
    }
  }
  fprintf(o,"O %d %d\n",total,it);
  return 0;
}
