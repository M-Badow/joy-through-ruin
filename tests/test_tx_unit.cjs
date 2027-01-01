// v0.16.2 the paged transaction log and dungeon-copy bookkeeping of the world server (node tests/test_tx_unit.cjs)
const fs=require('fs'),path=require('path'),os=require('os');
let src=fs.readFileSync(path.join(__dirname,'..','server','src','index.js'),'utf8');
src=src.replace('import { DurableObject } from "cloudflare:workers";','class DurableObject{constructor(ctx,env){this.ctx=ctx;this.env=env}}').replace('import { BOSSES, LOOTIT } from "./bossloot.js";',fs.readFileSync(path.join(__dirname,'..','server','src','bossloot.js'),'utf8').replace(/export const/g,'const')).replace('import { QUESTS, ACHK } from "./progress.js";',fs.readFileSync(path.join(__dirname,'..','server','src','progress.js'),'utf8').replace(/export const/g,'const')).replace('export default {','const _def = {').replace('export class World','class World')+'\nmodule.exports={World,cleanOffer,itemId,isBound,isInst};\n';
const tmp=path.join(os.tmpdir(),'jtr_srv_tx.cjs');fs.writeFileSync(tmp,src);
const {World}=require(tmp);
let ok=0,bad=0;const chk=(n,c,d)=>{c?ok++:bad++;console.log((c?'PASS ':'FAIL ')+n+(c?'':' — '+JSON.stringify(d)))};
function store(init){const m=new Map(Object.entries(init||{})),w=[];const cp=v=>v===undefined?v:structuredClone(v);
 return {m,w,get:async k=>cp(m.get(k)),put:async(k,v)=>{const o=typeof k==='object'?k:{[k]:v};if(Object.keys(o).length>128)throw new Error('too many');for(const x in o){w.push([x,JSON.stringify(o[x]).length]);m.set(x,cp(o[x]))}},
  delete:async k=>{for(const x of [].concat(k))m.delete(x)},list:async o=>new Map([...m.entries()].filter(([k])=>k.startsWith((o||{}).prefix||'')).sort((a,b)=>a[0]<b[0]?-1:1).map(([k,v])=>[k,cp(v)]))}}
async function world(init){const st=store(init);let p;st.transaction=f=>f(st);const ctx={storage:st,getWebSockets:()=>[],blockConcurrencyWhile:f=>{p=f()},setWebSocketAutoResponse(){}};
 global.WebSocketRequestResponsePair=class{};const w=new World(ctx,{});await p;return {w,st}}
(async()=>{
 const e=i=>({t:i,u:'u'+i%3,tid:'t'+i,give:{},get:{}});
 {const {w,st}=await world();for(let i=1;i<=2600;i++)await w.txAdd(e(i));const a=await w.txAll();
  chk('the log keeps the last 2000 entries in order',a.length===2000&&a[0].t===601&&a[1999].t===2600,[a.length,a[0].t]);
  const big=Math.max(...st.w.map(x=>x[1]));chk('a delivery writes one small page, not the whole log',big<6000,big);
  const n=[...st.m.keys()].filter(k=>k.startsWith('txp:')).length;chk('old pages are removed',n<=41,n);
  const again=await world(Object.fromEntries(st.m));await again.w.txAdd(e(2601));const b=await again.w.txAll();
  chk('after a restart the log continues where it was',b.length===2000&&b[1999].t===2601&&b[0].t===602,[b.length,b[0].t,b[1999].t])}
 {const {w,st}=await world({tx:Array.from({length:1990},(_,i)=>e(i+1))});await w.txAdd(e(5000));const a=await w.txAll();
  chk('the old single log is split into pages, nothing lost',a.length===1991&&a[0].t===1&&a[1990].t===5000&&!st.m.has('tx'),[a.length,st.m.has('tx')])}
 {const {w}=await world({tx:Array.from({length:1990},(_,i)=>e(i+1))});const a=await w.txAll();chk('reading alone converts the old log too',a.length===1990&&a[0].t===1,a.length)}
 {const {w,st}=await world();await w.txAdd(e(10));await w.txAdd(e(11));await st.put('bakidx',[{day:'2026-12-20'}]);await st.put('bak/2026-12-20/tx',[e(1),e(2)]);
  await w.restore('2026-12-20','tx');await w.txAdd(e(12));const a=await w.txAll();
  chk('an old log put back by /restore joins the current one, in time order',JSON.stringify(a.map(x=>x.t))==='[1,2,10,11,12]',a.map(x=>x.t))}
 {const {w,st}=await world();for(let i=1;i<=100;i++)await w.txAdd(e(i));const r=await world(Object.fromEntries(st.m));await r.w.txAdd(e(101));const b=await r.w.txAll();
  chk('a restart exactly when a page is full starts a new page and overwrites nothing',b.length===101&&b[0].t===1&&r.st.m.has('txp:000003'),[b.length,[...r.st.m.keys()]])}
 {const {w}=await world();await w.txAdd(e(1));const big={items:Object.fromEntries(Array.from({length:40},(_,i)=>['item_number_'+i,99]))};
  for(let i=2;i<2100;i++)await w.txAdd({...e(i),give:big,get:big});const p=Math.max(...[...(await w.ctx.storage.list({prefix:'txp:'})).values()].map(x=>JSON.stringify(x).length));
  chk('even with the largest trades a page stays far below the 2 MB limit',p<200000,p)}
 {const {w}=await world();const now=Date.now();w.insts.set('i1',{d:'Cinder Hollow',hx:0,key:'uA|x',gate:{},empty:now-7e5,created:now-8e5});w.ikey.set('uA|x','i1');w.ikey.set('p7|x','i1');w.isweep(true);
  chk('closing a dungeon copy removes every group entry that points to it',w.insts.size===0&&w.ikey.size===0,[...w.ikey])}
 {const {w}=await world({pt:{seq:5,parties:[],insts:[],ikey:[['p1|x','gone']],igrace:[],wb:{}}});chk('leftover entries from before the update are dropped at start',w.ikey.size===0,[...w.ikey])}
 {const {w,st}=await world();await w.ptSave('x');w.parties.set('p1',{leader:'a',m:['a'],rc:null});await w.ptSave('s');const before=JSON.stringify(st.m.get('pt').parties);await w.ptSave('pinv');const after=JSON.stringify(st.m.get('pt').parties);
  chk('a change is stored at once after any message that can cause it',before==='[]'&&after.includes('p1'),[before,after]);
  w.parties.delete('p1');w.ptAt=0;await w.ptSave('s');chk('and within a second when only position updates arrive',JSON.stringify(st.m.get('pt').parties)==='[]')}
 // v0.16.3 boss gear that waits in the reward inbox is still boss gear when it is claimed
 {const out=[],ws={deserializeAttachment:()=>({id:'u1',n:'Ann',s:{x:0,z:0}}),serializeAttachment(){},send:m=>out.push(JSON.parse(m)),close(){}};
  const {w,st}=await world({'ibx:u1':[{iid:'d:old',src:'Market',n:'Gutrot',items:{gob_mace:1},gold:0,ts:1,sv:1,mk:'boss'},{iid:'d:mk',src:'Market',n:'x',items:{iron_helm:1},gold:0,ts:1,sv:1,mk:'buy'}]});
  w.ctx.getWebSockets=()=>[ws];const say=m=>w.onMsg(ws,JSON.stringify(m)),last=t=>out.filter(m=>m.t===t).pop();
  await w.settle([['u1',{tid:'bl1',n:'Grizzik',mk:'boss',ty:'grizzik',hx:1,give:{items:{},gold:0},get:{items:{hex_charm:1},gold:0}}]]);
  await say({t:'tack',tid:'bl1',ovf:{hex_charm:1}});let L=(await st.get('ibx:u1')).find(e=>e.iid==='d:bl1');
  chk('boss loot that does not fit waits in the inbox, marked as boss loot and heroic',L&&L.items.hex_charm===1&&L.bg===1&&L.hx===1&&L.src==='Boss loot',L);
  await say({t:'iclaim',iid:'d:bl1'});let d=last('tdone');chk('claiming it tells the game to give it stats',d.tid==='ib:d:bl1'&&d.bg===1&&d.hx===1&&d.get.items.hex_charm===1,d);
  await say({t:'tack',tid:'ib:d:bl1',ovf:{hex_charm:1}});L=(await st.get('ibx:u1')).find(e=>e.iid==='d:ib:d:bl1');chk('if it still does not fit it goes back, still marked',L&&L.bg===1&&L.hx===1,L);
  await say({t:'iclaim',iid:'d:old'});d=last('tdone');chk('boss loot stored by the previous version is recognised too',d.bg===1&&d.hx===0&&d.get.items.gob_mace===1,d);
  await say({t:'iclaim',iid:'d:mk'});d=last('tdone');chk('a market purchase from the inbox is delivered as it was bought',d.bg===undefined&&d.get.items.iron_helm===1,d)}
 console.log(`\n${ok}/${ok+bad} passed`);process.exit(bad?1:0);
})().catch(e=>{console.log('FAIL crashed',e);process.exit(1)});
