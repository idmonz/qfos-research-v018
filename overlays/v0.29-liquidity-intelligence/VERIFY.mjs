import fs from "node:fs/promises";
import crypto from "node:crypto";
const hash=x=>crypto.createHash("sha256").update(x).digest("hex");
const m=JSON.parse(await fs.readFile(new URL("./SHA256.json",import.meta.url),"utf8"));
for(const [p,h] of Object.entries(m.files)){if(!/^[A-Za-z0-9_.-]+(?:\/[A-Za-z0-9_.-]+)*$/.test(p)||p.split("/").some(x=>x==="."||x==="..")) throw new Error("unsafe manifest key");const b=await fs.readFile(new URL("./"+p,import.meta.url));if(hash(b)!==h)throw Error("byte mismatch: "+p);}
console.log("verified "+Object.keys(m.files).length+" research files (integrity only)");
