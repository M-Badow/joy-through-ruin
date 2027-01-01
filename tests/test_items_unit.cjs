// v0.11.0 item instances on the world server: ids, trade offers, soulbound items (node tests/test_items_unit.cjs)
const fs=require('fs'),path=require('path'),os=require('os');
let src=fs.readFileSync(path.join(__dirname,'..','server','src','index.js'),'utf8');
src=src.replace('import { DurableObject } from "cloudflare:workers";','class DurableObject{constructor(ctx,env){this.ctx=ctx;this.env=env}}').replace('import { BOSSES, LOOTIT } from "./bossloot.js";',fs.readFileSync(path.join(__dirname,'..','server','src','bossloot.js'),'utf8').replace(/export const/g,'const')).replace('import { QUESTS, ACHK } from "./progress.js";',fs.readFileSync(path.join(__dirname,'..','server','src','progress.js'),'utf8').replace(/export const/g,'const')).replace('export default {','const _def = {').replace('export class World','class World')+'\nmodule.exports={World,cleanOffer,itemId,isBound,isInst};\n';
const tmp=path.join(os.tmpdir(),'jtr_srv_items.cjs');fs.writeFileSync(tmp,src);
const {cleanOffer,itemId,isBound}=require(tmp);
let ok=0,bad=0;const chk=(n,c,d)=>{c?ok++:bad++;console.log((c?'PASS ':'FAIL ')+n+(c?'':' — '+JSON.stringify(d)))};
const inst='mithril_greatsword#5ngr89mbe.e3.r4.gruby.n2',bound='mithril_greatsword#5ngr89mbf.r6.b';
chk('a plain item id is accepted',itemId('copper_ore')==='copper_ore');
chk('an item instance id is accepted whole',itemId(inst)===inst);
chk('malformed ids are refused',itemId('Copper ore')===''&&itemId('x#')===''&&itemId('a'.repeat(30))===''&&itemId('copper#a<b')==='');
chk('soulbound is recognised',isBound(bound)&&!isBound(inst));
const o=cleanOffer({items:{[inst]:5,[bound]:1,copper_ore:7},gold:10});
chk('a trade offer keeps an instance id intact, one copy at a time',o.items[inst]===1,o);
chk('a trade offer drops soulbound items',!(bound in o.items),o);
chk('ordinary items in an offer are unchanged',o.items.copper_ore===7&&o.gold===10,o);
console.log(`\n${ok}/${ok+bad} passed`);process.exit(bad?1:0);
