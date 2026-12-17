import {readFile} from 'node:fs/promises';
import session from './session.mjs'; import ml from './ml.mjs'; import micro from './micro.mjs'; import lead from './micro_lead.mjs'; import ibs from './ibs_transfer.mjs'; import portfolio from './portfolio.mjs';
if(process.argv.length!==3) throw Error('Usage: node REPLAY.mjs inputs.json; canonical input schemas in REPLAY_KO.md');
const x=JSON.parse(await readFile(process.argv[2],'utf8'));
const clock=session(x.marketPages);
const result={session:clock.cells,ml:ml(x.marketPages).result,ibs:ibs(x.marketPages,x.ibsFunding).opt,micro:micro(x.aggregateTrades),lead:lead(x.aggregateTrades).out,portfolio:portfolio(clock,x.matrices).outputs};
console.log(JSON.stringify(result,null,2));
