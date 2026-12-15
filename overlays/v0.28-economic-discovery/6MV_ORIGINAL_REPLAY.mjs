// Node 18+; read exclusively 2 immutable 6MV workbooks, verify git blobs and zip CRC.
// 6MV publishedRepo rows: private-all, public-all, private-small, private-large day 0, -3,+3,-6,+6,-15,+15.
// corrected sensitivity: strict (1,20), genuine zeros retained, finite metrics, day 0,-3,+3,-7,+7,-15,+15.
// Negative windows as authors: P[t+w]/P[t]-1, NOT forward returns.
const parseZip=(b64)=>{
const chars='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/',buf=new Uint8Array(Math.floor(b64.length*3/4)+3);let v=0,bl=0,sz=0;for(const cc of b64){const z=chars.indexOf(cc);if(z<0)continue;v=(v<<6)|z;bl+=6;if(bl>=8){bl-=8;buf[sz++]=(v>>bl)&255;}}
function inflate(src,size){
let p=0,q=0;const o=new Uint8Array(size);
function bits(n){const k=p>>3;const x=(src[k]|src[k+1]<<8|src[k+2]<<16)>>(p&7);p+=n;return x&((1<<n)-1)}
function tree(lens){let n=Array(16).fill(0),next=n.slice(),c=0;for(const x of lens)if(x)n[x]++;for(let i=1;i<=15;i++)next[i]=c=(c+n[i-1])<<1;const t=Array.from({length:16},()=>[]);lens.forEach((l,i)=>{if(l)t[l][next[l]++]=i;});return ()=>{let x=0;for(let j=1;j<16;j++){x=x*2+bits(1);if(t[j][x]!==undefined)return t[j][x];}throw Error("huffman")};}
const lc=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
const dc=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577];
let done=0;do{done=bits(1);const typ=bits(2);let l,d;if(typ===0){p=(p+7)&~7;const n=bits(16);bits(16);for(let i=0;i<n;i++)o[q++]=bits(8);continue;}
if(typ===1){l=tree(Array.from({length:288},(_,i)=>i<144?8:i<256?9:i<280?7:8));d=tree(Array(32).fill(5));}
else if(typ===2){const nl=bits(5)+257,nd=bits(5)+1,nc=bits(4)+4,sl=Array(19).fill(0),seq=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15];for(let j=0;j<nc;j++)sl[seq[j]]=bits(3);
const codes=tree(sl),lens=[];while(lens.length<nl+nd){const s=codes(); if(s<16)lens.push(s);else{const repeat=s===16?bits(2)+3:s===17?bits(3)+3:bits(7)+11;for(let i=0;i<repeat;i++)lens.push(s===16?lens.at(-1):0);}}l=tree(lens.slice(0,nl));d=tree(lens.slice(nl));}else throw Error("reserved");
while(1){const s=l();if(s<256)o[q++]=s;else if(s===256)break;else{const i=s-257,k=lc[i]+bits(i<8||i===28?0:(i>>2)-1),ci=d(),a=dc[ci]+bits(ci<4?0:(ci>>1)-1);if(a>q)throw Error("bad distance");for(let m=0;m<k;m++){o[q]=o[q-a];q++;}}if(q>size)throw Error("overrun");}
}while(!done);if(q!==size)throw Error("size "+q+"/"+size);return o;}
const txt=x=>{let s="";for(let i=0;i<x.length;i+=32000)s+=String.fromCharCode(...x.subarray(i,i+32000));return s};
const read16=p=>buf[p]+256*buf[p+1],read32=p=>read16(p)+65536*read16(p+2);
function crc(a){let c=-1;for(const y of a){c^=y;for(let b=0;b<8;b++)c=c&1?(c>>>1)^0xedb88320:c>>>1;}return (c^-1)>>>0;}
let e=sz-22;while(e>=0&&read32(e)!==0x06054b50)e--;if(e<0)throw Error("missing central");let p=read32(e+16);const files={};for(let i=0;i<read16(e+10);i++){if(read32(p)!==0x02014b50)throw Error("central");const n=read16(p+28),path=txt(buf.slice(p+46,p+46+n)),z=read32(p+42),start=z+30+read16(z+26)+read16(z+28),c=read32(p+20),u=read32(p+24),m=read16(p+10);if(u>40e6)throw Error("too big");const data=m===8?inflate(buf.subarray(start,start+c),u):buf.slice(start,start+c);if(crc(data)!==read32(p+16))throw Error("CRC "+path);files[path]=txt(data);p+=46+n+read16(p+30)+read16(p+32);}
return files;
};
const parseBook=book=>{
const names=[...book["xl/workbook.xml"].matchAll(/<sheet name="(.+?)"/g)].map(x=>x[1]),dict=[...book["xl/sharedStrings.xml"].matchAll(/<t>(.*?)<\/t>/g)].map(x=>x[1]);return Object.fromEntries(names.map((name,j)=>{const sheet=book["xl/worksheets/sheet"+(j+1)+".xml"];const r=[...sheet.matchAll(/<row [^>]*>(.*?)<\/row>/g)].map(z=>Object.fromEntries([...z[1].matchAll(/<c r="([A-Z]+)[0-9]+"([^>]*)><v>(.*?)<\/v><\/c>/g)].map(x=>[x[1],x[2].includes('t="s"')?dict[+x[3]]:+x[3]])));const [h,...rows]=r;return [name,rows.map(x=>Object.fromEntries(Object.entries(x).map(([k,v])=>[h[k],v])))];}));};
const compute=(books)=>{
const summ=(book,w,lo=0,hi=20,fix=false)=>{
const pts=[];for(const [sym,a] of Object.entries(book))for(let i=0;i<a.length;i++){
const d=a[i],x=d.p_change_supply;if(!(x<hi&&x>lo&&d.circulating_supply>0&&d["Daily Vest"]>0&&a[i+w]))continue;
const y=w?(a[i+w].price/d.price-1)*100:d.p_change_price;
if(fix?!Number.isFinite(y):y===0)continue;
pts.push([x,Number.isFinite(y)?y:0,sym,d.Date]);
}
const n=pts.length,s=f=>pts.reduce((s,q)=>s+f(...q),0),mx=s(x=>x)/n,my=s((x,y)=>y)/n,sxy=s((x,y)=>(x-mx)*(y-my)),sxx=s(x=>(x-mx)**2),syy=s((x,y)=>(y-my)**2),r=sxy/Math.sqrt(sxx*syy),slope=sxy/sxx;
return {n,slope,intercept:my-slope*mx,r,R2:r*r,uniqueDates:new Set(pts.map(q=>q[3])).size,perToken:Object.fromEntries([...new Set(pts.map(q=>q[2]))].map(t=>[t,pts.filter(q=>q[2]===t).length]))}
};
const [a,b]=books;
return {sheets:[Object.keys(a).length,Object.keys(b).length,new Set([...Object.keys(a),...Object.keys(b)]).size],publishedRepo:[summ(a,0),summ(b,0),summ(a,0,0,1),...[0,-3,3,-6,6,-15,15].map(w=>summ(a,w,.95))],corrected:[0,-3,3,-7,7,-15,15].map(w=>summ(a,w,1,20,true))};
};
(async()=>{
const sha="7d2bf881ca3c6ffe7c30ab34889bb92c08b1904a",base="https://raw.githubusercontent.com/6th-Man-Ventures/token-vesting/"+sha+"/data/daily_unlocks/daily_tables_";
const {createHash}=await import("node:crypto");const books=[];
for(const [name,blob] of [["internal","b2a4ebf8a188a5698c648b8faa823c73007648d1"],["external","e2d616e40b421bc01c3ae0d15b7d8be4a7e2f858"]]){
const resp=await fetch(base+name+".xlsx");if(!resp.ok)throw Error(resp.status);
const b=Buffer.from(await resp.arrayBuffer());if(createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex")!==blob)throw Error("Git blob mismatch");
books.push(parseBook(parseZip(b.toString("base64"))));}
const result=compute(books);
const rr=[-.025081476034706916,null,.022321597730048555,-.1244872484289621,.1808816837272059,-.030676014118860253,.22186441443635502,-.10284647496016396,-.017269755041556877,-.1366234209103477];
if(result.publishedRepo.some((q,j)=>q.n!==[5529,2244,5344,213,206,215,197,215,177,215][j]||(rr[j]!==null&&Math.abs(q.r-rr[j])>1e-10)))throw Error("replication mismatch");
console.log(JSON.stringify(result));
})();