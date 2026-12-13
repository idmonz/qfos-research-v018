/* Independent fixed-point projection for archive join. Caught by count checks in compare.py */
#include <stdint.h>
#include <string.h>
typedef int64_t I;
#define API __declspec(dllexport)
#define OK(x) if(!(x))return -__LINE__
static I val(const char**q,int scale){
 const char*p=*q;I x=0;
 while(*p>='0'&&*p<='9'){if(x>90000000000000000LL)return -1;x=x*10+*p++-'0';}
 if(p==*q)return -1;
 if(*p=='.'){
  p++;while(*p>='0'&&*p<='9'){if(scale){x=x*10+*p-'0';scale--;}else if(*p!='0')return -1;p++;}
 }
 while(scale--)x*=10;*q=p;return x;
}
API int project(const char*b,I len,I*out,int cap,int kind){
 const char*end=b+len;int n=0;
 while(b<end){
  const char*e=memchr(b,'\n',end-b);OK(e);
  const char*p=b;b=e+1;
  if(kind==0){
   /* Stage 1 has already checked the entire grammar. Locate only positive MARKET messages by field. */
   const char*X=memchr(p,'X',e-p);if(!X||memcmp(X,"X\":\"MARKET\"",11))continue;
   p=strstr(p,"\"T\":");OK(p&&p<X);p+=4;I tm=val(&p,0);
   p=strstr(X,"\"m\":");OK(p&&p<e);p+=4;I mk=*p=='t';
   p=strstr(p,"\"p\":\"");OK(p&&p<e);p+=5;I px=val(&p,2);
   p=strstr(p,"\"q\":\"");OK(p&&p<e);p+=5;I sz=val(&p,3);
   p=strstr(p,"\"t\":");OK(p&&p<e);p+=4;I id=val(&p,0);
   OK(tm>0&&id>0&&px>=0&&sz>=0&&n<cap);
   if(px&&sz){out[0]=id;out[1]=tm;out[2]=px;out[3]=sz;out[4]=mk;out+=5;n++;}
  }else{
   if(p[0]=='i'||p[0]=='a')continue;
   I id=val(&p,0);OK(id>0&&*p++==',');I px=val(&p,2);OK(px>=0&&*p++==',');I sz=val(&p,3);OK(sz>=0&&*p++==',');
   OK(n<cap);
   if(kind==1){p=memchr(p,',',e-p);OK(p);p++;I tm=val(&p,0);OK(tm>0&&*p++==',');
    OK(!memcmp(p,"true",4)||!memcmp(p,"false",5));out[0]=id;out[1]=tm;out[2]=px;out[3]=sz;out[4]=*p=='t';out+=5;
   }else{
    I lo=val(&p,0);OK(*p++==',');I hi=val(&p,0);OK(lo>0&&hi>=lo);out[0]=lo;out[1]=hi;out[2]=sz;out+=3;
   }
   n++;
  }
 }
 return n;
}
