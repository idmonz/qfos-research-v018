/* Second independent projection of verified records with quality exceptions. */
#include <string.h>
#include <stdint.h>
typedef int64_t I;
#define CHECK(c) if(!(c)) return __LINE__
static I readnum(const char*p){
 I n=0;
 while(*p>='0'&&*p<='9')n=10*n+*p++-'0';
 return n;
}
#define FIND(var,key,where) const char *var=strstr(where,key); CHECK(var&&var<e); var+=sizeof(key)-1
__declspec(dllexport) int masks(const char*b,I len,I*s,I*bits,I base,I snap){
 const char*end=b+len;
 while(b<end){
  const char *p=b,*e=memchr(b,'\n',end-b);CHECK(e);b=e+1;
  if(!memcmp(p,"{\"asks\":",8)){if(snap>s[0])s[0]=snap;continue;}
  FIND(k,"\"E\":",p);I E=readnum(k);
  FIND(t,"\"T\":",k);I T=readnum(t);
  FIND(r,"\"received_at_ms\":",t);I rx=readnum(r);
  CHECK(rx>0&&T>0&&E>0);
  if(rx>s[0])s[0]=rx;
  I i=s[0]/1000-base;CHECK(i>=0&&i<3700);
  const char*comma=memchr(t,',',r-t);CHECK(comma);int dep=comma[2]=='U';
  I bad[]={rx<s[1],rx<E||rx<T,T>E,rx-E>1000,dep&&s[2]&&rx-s[2]>1000,0};
  if(dep)s[2]=rx;
  else{
   FIND(q,"\"t\":",t);CHECK(q<r);I id=readnum(q);
   bad[5]=s[3]&&id!=s[3]+1;s[3]=id;
  }
  for(int h=0;h<6;h++)if(bad[h]){bits[i]|=1LL<<h;s[4+h]++;}
  s[1]=rx;s[10]++;
 }
 return 0;
}
