import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
const read=n=>readFile(new URL(n,import.meta.url));
const man=JSON.parse(await read('./SHA256.json'));
for(const [path,expect] of Object.entries(man.files)) {
 if(!/^[A-Za-z0-9_.-]+$/.test(path)) throw Error('Unexpected manifest path: '+path);
 const sha=createHash('sha256').update(await read('./'+path)).digest('hex');
 if(sha!==expect) throw Error(path+' hash mismatch');
}
console.log(Object.keys(man.files).length+' exact matches; audit only, not a trading action');
