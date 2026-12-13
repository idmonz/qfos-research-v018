/* BTCUSDT M3 frozen canonical JSONL parser, integer book, no network or order interface.
   Called with a zero-padded block of whole lines. Only the audited schema is accepted. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
typedef int64_t I;
#define API __declspec(dllexport)
#define N (1<<24)
#define NUM 3700
#define LMAX 100000
#define REQ(x) if(!(x))return __LINE__
#define LIT(x) do{if(memcmp(p,x,sizeof(x)-1))return __LINE__; p+=sizeof(x)-1;}while(0)
#define INT(v) I v=number(&p);REQ(v>=0)
typedef struct {uint32_t size[N]; uint64_t bits[N/64];int best,step;I far[65536][2];int nf;} Book;
typedef struct {I last_u,root,rx,av,tid,prev_depth_rx,lastE,lastT;} State;
typedef struct {
 Book b,a; State z;
 char head[512], tail[520];int hlen,tlen;I segment,ref,snap;
 I c[48]; I hist[2][LMAX+2]; I grid[NUM][24];
} Engine;
static inline I number(const char**ptr){
 const char *p=*ptr;I n=0;while((unsigned)(*p-'0')<10){if(n>90000000000000000LL)return -1;n=n*10+*p++-'0';}
 if(p==*ptr)return -1;*ptr=p;return n;
}
static inline I decimal(const char**ptr,int k){
 const char *p=*ptr;if(*p++!='"')return -1;
 I n=number(&p);if(n<0||n>1000000000LL)return -1;
 if(*p=='.'){p++;if(*p=='"')return -1;while((unsigned)(*p-'0')<10){
 if(k>0){n=n*10+*p-'0';k--;}else if(*p!='0')return -1;p++;}}
 while(k-->0)n*=10;
 if(*p++!='"')return -1;*ptr=p;return n;
}
static inline int level(Book *s,int at){
 if((unsigned)at>=N)return -1;
 int w=at>>6,bit=at&63;
 uint64_t mask=s->step==1?(~0ULL<<bit):(~0ULL>>(63-bit));
 uint64_t u=s->bits[w]&mask;
 while(!u){w+=s->step;if((unsigned)w>=N/64)return -1;u=s->bits[w];}
 return 64*w+(s->step==1?__builtin_ctzll(u):63-__builtin_clzll(u));
}
static inline void put(Book *s,int x,uint32_t v){
 uint64_t b=1ULL<<(x&63);
 s->size[x]=v;
 if(v){s->bits[x>>6]|=b;if(s->best<0||(x-s->best)*s->step<0)s->best=x;}
 else {s->bits[x>>6]&=~b;if(x==s->best)s->best=level(s,x+s->step);}
}
/* Exact outlying asks above dense ladder. A high bid or a depleted dense top-20 fails closed. */
static int setlevel(Book*s,I px,I qty){
 if(px<N){put(s,(int)px,(uint32_t)qty);return 0;}
 REQ(s->step==1);int j=0;
 while(j<s->nf&&s->far[j][0]<px)j++;
 if(j<s->nf&&s->far[j][0]==px){
  if(qty)s->far[j][1]=qty;
  else {s->nf--;memmove(s->far+j,s->far+j+1,(s->nf-j)*sizeof(s->far[0]));}
 }else if(qty){
  REQ(s->nf<65536);memmove(s->far+j+1,s->far+j,(s->nf-j)*sizeof(s->far[0]));
  s->nf++;s->far[j][0]=px;s->far[j][1]=qty;
 }
 return 0;
}
static int update(Book*s,const char**ptr){
 const char*p=*ptr;LIT("[");
 if(*p!=']')for(;;){
  LIT("[");I px=decimal(&p,2);LIT(",");I qty=decimal(&p,3);LIT("]");
  REQ(px>0&&qty>=0&&qty<=UINT32_MAX);REQ(!setlevel(s,px,qty));
  if(*p!=',')break;p++;
 }
 LIT("]");*ptr=p;return 0;
}
typedef struct {I p[20],q[20];} Side;
static int top(Book *s, Side *v){
 int px=s->best;
 for(int i=0;i<20;i++){if(px<0)return 0;v->p[i]=px;v->q[i]=s->size[px];if(i<19)px=level(s,px+s->step);}
 return 1;
}
API Engine *make(const char*head,const char*tail,I seg,I start,I snap){
 if(strlen(head)>=512||strlen(tail)>=520)return NULL;
 Engine*t=calloc(1,sizeof(Engine));if(!t)return NULL;
 t->a.best=t->b.best=-1;t->a.step=1;t->b.step=-1;
 t->segment=seg;t->ref=start;t->snap=snap;
 t->hlen=strlen(head);memcpy(t->head,head,t->hlen);t->tlen=strlen(tail);memcpy(t->tail,tail,t->tlen);
 t->c[4]=t->c[6]=LLONG_MAX;return t;
}
API void release(Engine*t){free(t);}
API I* get(Engine*t,int n){return n==0?t->c:n==1?&t->grid[0][0]:n==2?&t->hist[0][0]:(I*)&t->z;}
API int pack(Engine*t,I*out,int cap){
 int j=0;for(int k=0;k<2;k++){Book*s=k?&t->a:&t->b;int x=s->best;
 while(x>=0){if(j+2>cap)return -1;out[j++]=k?x:-x;out[j++]=s->size[x];x=level(s,x+s->step);}}
 for(int i=0;i<t->a.nf;i++){if(j+2>cap)return -1;out[j++]=t->a.far[i][0];out[j++]=t->a.far[i][1];}return j;
}
API int restore(Engine*t,const I*z,const I*in,int n){
 if(n%2)return -1;memcpy(&t->z,z,sizeof(State));
 for(int i=0;i<n;i+=2){I x=in[i];if(x<=-N||!x||in[i+1]<1||in[i+1]>UINT32_MAX)return -1;REQ(!setlevel(x>0?&t->a:&t->b,x>0?x:-x,in[i+1]));}
 return 0;
}
API int feed(Engine*t,const char*buf,I len){
 const char*p=buf,*end=buf+len;I*c=t->c;State*z=&t->z;
 while(p<end){
  c[0]++;
  if(!memcmp(p,"{\"asks\":",8)){
   REQ(!z->root&&!z->last_u);LIT("{\"asks\":");REQ(!update(&t->a,&p));LIT(",\"bids\":");REQ(!update(&t->b,&p));
   REQ(memcmp(p,t->tail,t->tlen)==0);p+=t->tlen;LIT(",\"lastUpdateId\":");INT(last);z->root=last;if(z->av<t->snap)z->av=t->snap;c[1]++;c[26]=last;
   LIT(",\"retrieved_at_utc\":\"");while(p<end&&*p!='"')p++;REQ(p<end);LIT("\",\"segment_id\":");INT(sid);REQ(sid==t->segment);
   LIT(",\"symbol\":\"BTCUSDT\",\"type\":\"depth_snapshot\"}\n");
   REQ(t->b.best>0&&t->a.best>t->b.best);continue;
  }
  REQ(!memcmp(p,t->head,t->hlen));p+=t->hlen;
  LIT("\"event\":{\"E\":");INT(E);LIT(",\"T\":");INT(T);
  int dep=p[2]=='U',cls=0;I amount=0,U=0,u=0,pu=0;Side A,B,aa,bb;
  if(dep){
   LIT(",\"U\":");U=number(&p);LIT(",\"a\":");
   REQ(z->root&&top(&t->a,&A)&&top(&t->b,&B));
   REQ(!update(&t->a,&p));LIT(",\"b\":");REQ(!update(&t->b,&p));
   LIT(",\"e\":\"depthUpdate\"");if(!memcmp(p,",\"ps\":",6)){LIT(",\"ps\":\"BTCUSDT\"");}
   LIT(",\"pu\":");pu=number(&p);LIT(",\"s\":\"BTCUSDT\"");if(!memcmp(p,",\"st\":",6)){LIT(",\"st\":1");}
   LIT(",\"u\":");u=number(&p);REQ(U>0&&pu>0&&U<=u);
   REQ(z->last_u?(pu==z->last_u&&u>pu):(pu==z->root&&z->root<U&&U<=u));
   REQ(t->b.best>0&&t->b.best<t->a.best&&top(&t->a,&aa)&&top(&t->b,&bb));
   z->last_u=u;if(!c[2]++){c[8]=U;c[9]=u;c[10]=pu;}c[11]=u;
  }else{
   LIT(",\"X\":\"");const char*start=p;while(p<end&&*p!='"')p++;REQ(p<end);
   int market=p-start==6&&!memcmp(start,"MARKET",6),na=p-start==2&&!memcmp(start,"NA",2);
   LIT("\",\"e\":\"trade\",\"m\":");int sell=*p=='t';if(sell){LIT("true");}else{LIT("false");}
   LIT(",\"p\":");const char*v=p;I px=decimal(&p,2);LIT(",\"q\":");I qty=decimal(&p,3);
   REQ(px>=0&&qty>=0);
   if(market&&px>0&&qty>0){cls=12;amount=sell?-qty:qty;}
   else if(na&&p-v==11&&!memcmp(v,"\"0\",\"q\":\"0\"",11))cls=13;
   else cls=market?14:15;
   c[cls]++;c[3]++;c[27]+=cls==12?qty:0;
   LIT(",\"s\":\"BTCUSDT\"");if(!memcmp(p,",\"st\":",6)){LIT(",\"st\":1");}
   LIT(",\"t\":");INT(id);
   if(z->tid&&id!=z->tid+1){c[16]++;if(id<=z->tid)c[17]++;else c[28]+=id-z->tid-1;}
   z->tid=id;
  }
  LIT("},\"received_at_ms\":");INT(rx);LIT(",\"segment_id\":");INT(seg);REQ(seg==t->segment);
  if(dep){LIT(",\"type\":\"depthUpdate\"}\n");}else{LIT(",\"type\":\"trade\"}\n");}
  if(rx<z->rx)c[18]++;if(rx<E||rx<T)c[19]++;if(T>E)c[20]++;
  if(E<c[4])c[4]=E;if(E>c[5])c[5]=E;if(rx<c[6])c[6]=rx;if(rx>c[7])c[7]=rx;
  if(rx>z->av)z->av=rx;z->rx=rx;z->lastE=E;z->lastT=T;
  I lag=rx-E;if(lag>c[21])c[21]=lag;if(lag>1000)c[22]++;
  t->hist[dep][lag<0?0:(lag>LMAX?LMAX+1:lag)]++;
  I idx=z->av/1000-t->ref;REQ(idx>=0&&idx<NUM);I*g=t->grid[idx];
  g[0]=z->av;g[1]+=!dep;g[2]+=dep;g[3]+=amount;
  if(!dep){g[4]+=cls==12;g[5]+=cls==13;g[6]+=cls>=14;g[7]+=amount<0?-amount:amount;}
  else{
   if(!c[23])c[23]=rx;
   if(z->prev_depth_rx&&rx-z->prev_depth_rx>1000)c[24]++;
   if(z->prev_depth_rx&&rx-z->prev_depth_rx>c[25])c[25]=rx-z->prev_depth_rx;
   z->prev_depth_rx=rx;
   I flow=0,bq=0,aq=0,oldB=0,oldA=0;
   for(int j=0;j<20;j++){
    flow+=(bb.p[j]>=B.p[j]?bb.q[j]:0)-(bb.p[j]<=B.p[j]?B.q[j]:0)-(aa.p[j]<=A.p[j]?aa.q[j]:0)+(aa.p[j]>=A.p[j]?A.q[j]:0);
    bq+=bb.q[j];aq+=aa.q[j];oldB+=B.q[j];oldA+=A.q[j];
    if(j==0||j==4||j==9||j==19)g[j==0?8:j==4?9:j==9?10:11]+=flow;
    if(j==0)g[12]+=(I)(1e9*flow/(A.q[0]+B.q[0]));
   }
   g[13]=bb.p[0];g[14]=aa.p[0];g[15]=bq;g[16]=aq;g[17]=z->av;
   if(bq>oldB)g[18]+=bq-oldB;else g[19]+=oldB-bq;
   if(aq>oldA)g[20]+=aq-oldA;else g[21]+=oldA-aq;
   g[22]=bb.q[0];g[23]=aa.q[0];
  }
 }
 REQ(p==end);return 0;
}
