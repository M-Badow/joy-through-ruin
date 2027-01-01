// Execute the release message handlers against an isolated, rollback-capable store.
const test=require('node:test'), assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path');
const src=file=>fs.readFileSync(path.join(__dirname,'../server/src',file+'.js'),'utf8');
const code=[src('bossloot'),src('progress'),src('index')].join('\n')
 .replace(/^import .*$/gm,'').replace('export default {','const worker = {').replace(/^export /gm,'');
const {World,LFG,WB,BOSSES}=new Function('DurableObject',code+'\nreturn {World,LFG,WB,BOSSES}')(class {});
function fixture(){
 const disk=new Map(),out=[],log=[];
 const storage={
  get:async k=>structuredClone(disk.get(k)),put:async(k,v)=>{for(const [key,val] of Object.entries(typeof k==="string"?{[k]:v}:k))disk.set(key,structuredClone(val))},
  async transaction(fn){
   const draft=structuredClone(disk);
   const value=await fn({get:async k=>structuredClone(draft.get(k)),put:async(k,v)=>{
    if(k===this.fail)throw Error('write failed');
    draft.set(k,structuredClone(v));
   }});
   if(this.fail==='commit')throw Error('write failed');
   disk.clear();for(const [k,v] of draft)disk.set(k,v);
   return value;
  }
 };
 const w=Object.assign(Object.create(World.prototype),{
  env:{},ctx:{storage},seq:1,rate:()=>true,att:ws=>ws,partyOf:()=>null,
  sock:id=>({id,n:id,serializeAttachment(){},s:{l:60,c:'warrior',mh:1200}}),to:(u,d)=>out.push([u,d]),all:()=>{},
  txAdd:async e=>log.push(e),name:u=>u,sys:()=>{},wb:{},lfg:new Map(),lfgOf:new Map(),
  trades:new Map(),tof:new Map(),commits:new Map(),mres:new Map(),mcu:new Map(),mkState:async()=>{}
 });
 const send=(id,m)=>w.onMsg(w.sock(id),JSON.stringify(m));
 return {disk,out,log,w,send,storage};
}
function trade(w){
 w.tof.set('a','T');w.tof.set('b','T');
 w.trades.set('T',{a:'a',b:'b',phase:'commit',cok:{a:true},off:{a:{gold:100},b:{items:{ore:1}}}});
}
for(const failure of ['pend:a','pend:b','commit'])test('trade rollback at '+failure,async()=>{
 const {w,disk,storage,send,out}=fixture();trade(w);storage.fail=failure;
 await assert.rejects(send('b',{t:'tcok',tid:'T'}),/write failed/);
 assert.equal(disk.size,0);assert.equal(w.trades.size,0);
 assert.deepEqual(out.map(x=>x[1].t),['tclose','tclose']);
});
test('both sides durable before delivery; repeated confirmations do nothing',async()=>{
 const {w,disk,send,out}=fixture();trade(w);w.env.RCPT_KEY='local-test-only';
 w.to=(u,d)=>out.push([u,d,disk.size]);
 await Promise.all([send('b',{t:'tcok',tid:'T'}),send('b',{t:'tcok',tid:'T'})]);
 assert.equal(out.length,2);assert.ok(out.every(row=>row[2]===2&&row[1].rc.s));
 const [a]=disk.get('pend:a'),[b]=disk.get('pend:b');
 assert.equal(a.tid,b.tid);assert.deepEqual(a.give,b.get);assert.deepEqual(b.give,a.get);
});
test('disconnect after commit leaves both pending',async()=>{
 const {w,disk,send}=fixture();trade(w);w.to=()=>{};
 await send('b',{t:'tcok',tid:'T'});assert.equal(disk.size,2);
});
function market(f){
 const {w,disk}=f;
 disk.set('mkt',{ls:[{id:'ore',u:'b',lid:'L1',sn:'Seller',p:100,n:1,t:Date.now()}],os:[]});
 w.mcu.set('a','C');w.mcEnd=()=>{w.mcu.delete('a');return {id:'ore',ref:'L1',n:1,k:'buy',p:100}};
}
for(const key of ['pend:a','pend:b','mkt','mh:b','commit'])test('market rollback at '+key,async()=>{
 const f=fixture();market(f);f.storage.fail=key;
 await assert.rejects(f.send('a',{t:'mcok',cid:'C'}),/write failed/);
 assert.equal(f.disk.size,1);assert.equal(f.disk.get('mkt').ls.length,1);
 assert.equal(f.w.mkt.ls.length,1);assert.equal(f.out.length,0);
});
test('market purchase commits item, net payment, histories and listing together',async()=>{
 const f=fixture();market(f);await f.send('a',{t:'mcok',cid:'C'});
 assert.equal(f.disk.get('mkt').ls.length,0);assert.equal(f.disk.get('pend:b')[0].get.gold,95);
 assert.equal(f.disk.get('pend:a')[0].get.items.ore,1);
 for(const u of ['a','b'])assert.equal(f.disk.get('mh:'+u).length,1);
});
test('market cancellation and expiration refund only once',async()=>{
 for(const mode of ['cancel','expire']){
  const f=fixture();market(f);
  if(mode==='expire')f.disk.get('mkt').ls[0].t=0;
  const message=mode==='expire'?{t:'mopen'}:{t:'mcancel',ref:'L1'};
  await Promise.all([f.send('b',message),f.send('b',message)]);
  assert.equal(f.disk.get('pend:b').length,1);assert.equal(f.disk.get('mkt').ls.length,0);
 }
});
test('failed boss reward preserves loot entitlement and retry pays once',async()=>{
 const {w,storage,disk}=fixture();w.bossRoll=()=>({ore:1});storage.fail='pend:a';
 const pay=()=>w.bossLoot(['a'],'thornmaw',{max:BOSSES.thornmaw.hp,wb:1});
 await assert.rejects(pay(),/write failed/);assert.equal(disk.size,0);
 storage.fail=null;await pay();await pay();assert.equal(disk.get('pend:a').length,1);
 assert.equal(disk.get('blk:a').wb.thornmaw,1);
});
test('random finder retains seven distinct dungeons and filters level and difficulty',async()=>{
 for(const [level,hx,count] of [[60,0,7],[60,1,1],[22,0,3],[9,0,0]]){
  const {w,send}=fixture();w.sock=id=>({id,n:id,s:{l:level}});
  const ds=[...Object.keys(LFG),'Not open','Cinder Hollow'];
  await send('a',{t:'lfgq',ds,roles:['dps'],hx,random:true});
  const output=[...w.lfg.values()][0]?.ds||[];
  assert.equal(output.length,count);assert.equal(new Set(output).size,count);
  if(count===7)assert.deepEqual(output.sort(),Object.keys(LFG).sort());
 }
});
test('world boss credit survives restoration exactly, expires at 180s, rejects token hits',()=>{
 const {w}=fixture(),e=w.wbGet('thornmaw'),now=Date.now();e.hp=32123;
 w.wbCredit(e,'a',199,now-180000);w.wbCredit(e,'a',1,now);w.wbCredit(e,'b',200,now-179999);
 w.wbCredit(e,'c',199,now);w.wbCredit(e,'d',1,now);
 const restored=w.restoreBoss(JSON.parse(JSON.stringify(w.wbSnap())).thornmaw);
 assert.equal(restored.hp,32123);assert.deepEqual(w.wbEligible(restored,now),['b']);
 assert.deepEqual(w.wbEligible(restored,now+1),[]);
 assert.deepEqual(w.wbEligible(w.restoreBoss({max:40000,dmg:{a:200}}),now),[]);
});
test('effective healing and absorption on a nearby fighter count, overhealing does not',async()=>{
 const {w,send}=fixture(),now=Date.now(),boss=Object.keys(WB).find(k=>WB[k].off===new Date().getUTCHours()%2);
 globalThis.__wbShift=WB[boss].off*3600000+10000-Date.now();
 try{
  w.partyOf=()=>({m:['a','b']});w.pos=()=>WB[boss];w.roomOf=()=>null;
  const e=w.wbGet(boss);w.wbCredit(e,'a',1000,now);
  await send('a',{t:'hack',to:'b',e:0,a:0,o:2000});assert.deepEqual(w.wbEligible(e,now),['a']);
  await send('a',{t:'hack',to:'b',e:600,a:400,o:0});assert.deepEqual(w.wbEligible(e,Date.now()),['a','b']);
 }finally{delete globalThis.__wbShift}
});

test('snapshot round trip for 100 players with many small contributions',async()=>{
 const {w,disk}=fixture(),e=w.wbGet('vaelzhar'),now=Date.now();
 for(let i=0;i<100;i++)for(let j=0;j<180;j++)w.wbCredit(e,'p'+i,3,now-179000+j*1000);
 const pt={seq:8,wb:w.wbSnap()};
 await w.writeSnapshot(pt);assert.ok(disk.get('pt').wbPages>1);
 const restored=await w.readSnapshot();assert.deepEqual(restored,pt);
 for(const v of disk.values())assert.ok(JSON.stringify(v).length<60000);
 await w.writeSnapshot({seq:9,wb:{}});assert.deepEqual(await w.readSnapshot(),{seq:9,wb:{}});
});
test('one locked member excludes Cinder Hollow from shared queue only',async()=>{
 const {w,send}=fixture();w.partyOf=()=>({leader:'a',m:['a','b']});w.pof=new Map();
 w.sock=id=>({id,n:id,s:{l:60,access:id==='a'?3:0}});
 await send('a',{t:'lfgq',ds:Object.keys(LFG),roles:['heal']});
 const list=[...w.lfg.values()][0].ds;assert.equal(list.length,6);assert.ok(!list.includes('Cinder Hollow'));
});
test('ineligible last hit gets no credit and no automatic loot',async()=>{
 const {w,send}=fixture();globalThis.__wbShift=10000-Date.now();
 try{
  w.pos=()=>WB.thornmaw;const e=w.wbGet('thornmaw');e.hp=1;
  w.wbCredit(e,'b',200,Date.now());let credited;
  w.bossLoot=async by=>{credited=by};
  await send('a',{t:'wbhit',b:'thornmaw',d:60});assert.deepEqual(credited,['b']);
 }finally{delete globalThis.__wbShift}
});
test('tanking credit requires a nearby active boss and has a per-hit bound',async()=>{
 const {w,send}=fixture();globalThis.__wbShift=10000-Date.now();
 try{
  w.pos=()=>WB.thornmaw;const e=w.wbGet('thornmaw');
  const hit=()=>send('a',{t:'wbtank',b:'thornmaw',d:500});
  await hit();assert.equal(e.credit.a,undefined);
  e.hp-=100;await hit();assert.equal(e.credit.a[0][1],48);
  w.pos=()=>({x:500,z:500});await hit();assert.equal(e.credit.a.length,1);
 }finally{delete globalThis.__wbShift}
});
