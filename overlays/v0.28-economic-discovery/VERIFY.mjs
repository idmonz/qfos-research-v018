import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
const at=n=>new URL(n,import.meta.url), m=JSON.parse(readFileSync(at("SHA256.json"),"utf8"));
for(const [n,h] of Object.entries(m)){if(createHash("sha256").update(readFileSync(at(n))).digest("hex")!==h)throw new Error("mismatch "+n);}
console.log(Object.keys(m).length+" SHA-256 OK; no trading authorization");
