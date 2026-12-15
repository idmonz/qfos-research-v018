import {readFileSync,readdirSync} from "node:fs";
import {createHash} from "node:crypto";
const sha=(b,k="sha256")=>createHash(k).update(b).digest("hex");
const get=n=>readFileSync(new URL(n,import.meta.url));
const json=n=>JSON.parse(get(n));
const mf=json("SHA256.json");
const all=readdirSync(new URL(".",import.meta.url),{withFileTypes:true}).filter(x=>x.isFile()&&x.name!=="SHA256.json").map(x=>x.name).sort();
if(JSON.stringify(all)!==JSON.stringify(Object.keys(mf).sort()))throw Error("file scope");
for(const [p,k] of Object.entries(mf))if(sha(get(p))!==k)throw Error(p);
const m=json("MEMORY_APPROVED.json"), f=json("FRONTIER_MEMORY.json"), a=json("FRONTIER_ANCHORS.json");
for(const s of m.sources){const b=get(s.name);if(sha(b)!==s.sha256||sha(Buffer.concat([Buffer.from("blob "+b.length+"\x00"),b]),"sha1")!==s.blob)throw Error("memory pointer "+s.name);}
if(f.length!==new Set(f.map(x=>x.id)).size||f.some(x=>x.authority!==0||x.official_ledger_seq!==null)||a.authority!==0||a.lab.economic_T0!==null||a.lab.qualified_independent_days!==0)throw Error("registry invariants");
console.log("PASS "+all.length+" files; "+f.length+" unique frontier IDs; no official sequence or operating authority.");
