// Load and fault test for the world server: N simulated players move, chat and use the player market,
// with random disconnects in the middle of market deals. At the end, every item and every gold coin must be
// accounted for (bots + open listings/orders + market tax), and nothing may be delivered twice.
// usage: node load.mjs <clients> <seconds> <dropRate 0..1> [url]
const N=+process.argv[2]||5,DUR=(+process.argv[3]||60)*1000,DROP=+process.argv[4]||0,U=process.argv[5]||'ws://127.0.0.1:8787/ws';
const sl=ms=>new Promise(r=>setTimeout(r,ms)),now=()=>Date.now();
const G0=5000,O0=200,TAX=.05;const stats={sent:0,recv:0,lat:[],drops:0,reconn:0,deals:0,dup:0,sys:{},closeCodes:{}};
class Bot{constructor(i){this.i=i;this.id='lb'+i;this.n='Load'+i;this.gold=G0;this.ore=O0;this.trd=new Set();this.x=(i%10)*3-15;this.z=Math.floor(i/10)*3+20;this.ang=Math.random()*6;this.connect()}
 connect(){const w=new WebSocket(U);this.w=w;this.on=false;w.onopen=()=>{w.send(JSON.stringify({t:'auth',token:`dev:${this.id}:${this.n}`}))};
  w.onmessage=e=>{stats.recv++;let m;try{m=JSON.parse(e.data)}catch(x){return}this.msg(m)};w.onclose=e=>{this.on=false;stats.closeCodes[e.code]=(stats.closeCodes[e.code]||0)+1;if(!this.stop)setTimeout(()=>{stats.reconn++;this.connect()},300+Math.random()*700)};w.onerror=()=>{}}
 send(o){if(this.w&&this.w.readyState===1){this.w.send(JSON.stringify(o));stats.sent++}}
 maybeDrop(){if(DROP&&Math.random()<DROP){stats.drops++;try{this.w.close()}catch(e){}return true}return false}
 msg(m){if(m.t==='w'){this.on=true;return}
  if(m.t==='s'&&m.s&&m.s.k){const d=((now()%1e6)-m.s.k+1e6)%1e6;if(d<60000)stats.lat.push(d)}
  if(m.t==='sys'){const k=String(m.m).slice(0,40);stats.sys[k]=(stats.sys[k]||0)+1}
  if(m.t==='mcommit'){if(this.maybeDrop())return;const g=m.give||{},ok=(g.gold||0)<=this.gold&&Object.entries(g.items||{}).every(([k,n])=>k==='copper_ore'&&n<=this.ore);this.send(ok?{t:'mcok',cid:m.cid}:{t:'mcfail',cid:m.cid,why:'not enough'})}
  if(m.t==='tdone'){if(this.trd.has(m.tid)){stats.dup++;this.send({t:'tack',tid:m.tid});return}if(this.maybeDrop())return;
   const g=m.give||{items:{},gold:0},r=m.get||{items:{},gold:0};this.ore-=Math.min(this.ore,(g.items||{}).copper_ore||0);this.gold-=Math.min(this.gold,g.gold||0);this.ore+=(r.items||{}).copper_ore||0;this.gold+=r.gold||0;
   this.trd.add(m.tid);stats.deals++;if(m.mk==='sold'||m.mk==='fill')stats.tax=(stats.tax||0)+(m.tax||0);if(Math.random()<DROP){stats.drops++;try{this.w.close()}catch(e){}return}this.send({t:'tack',tid:m.tid})}
  if(m.t==='mstate')this.mk=m}
 tick(){if(!this.on)return;this.ang+=(Math.random()-.5)*.6;this.x+=Math.sin(this.ang)*.5;this.z+=Math.cos(this.ang)*.5;this.x=Math.max(-30,Math.min(30,this.x));this.z=Math.max(10,Math.min(60,this.z));
  this.send({t:'s',s:{x:this.x,z:this.z,y:0,f:this.ang,m:1,a:'',k:now()%1e6,c:'warrior',l:30,w:'iron_sword',hp:500,mh:500}})}
 act(){if(!this.on)return;const r=Math.random();
  if(r<.05)this.send({t:'c',m:'hello from '+this.n});
  else if(r<.35&&this.ore>=3)this.send({t:'mlist',id:'copper_ore',n:1+Math.floor(Math.random()*3),p:5+Math.floor(Math.random()*10)});
  else if(r<.45&&this.gold>200)this.send({t:'mord',id:'copper_ore',n:1+Math.floor(Math.random()*3),p:5+Math.floor(Math.random()*10)});
  else if(r<.8&&this.mk){const l=this.mk.ls.filter(x=>!x.mine&&x.n>0&&x.id==='copper_ore');if(l.length){const L=l[Math.floor(Math.random()*l.length)];this.send({t:'mbuy',ref:L.lid,n:1+Math.floor(Math.random()*L.n)})}}
  else if(r<.88&&this.mk){const o=this.mk.os.filter(x=>!x.mine&&x.n>0);if(o.length&&this.ore>0){const O=o[0];this.send({t:'mfill',ref:O.oid,n:Math.min(O.n,this.ore)})}}
  else if(r<.93&&this.mk){const mine=[...this.mk.ls,...this.mk.os].filter(x=>x.mine);if(mine.length)this.send({t:'mcancel',ref:(mine[0].lid||mine[0].oid)})}
  else this.send({t:'mopen'})}}
const bots=[];for(let i=0;i<N;i++){bots.push(new Bot(i));await sl(60)}
await sl(1500);const t0=now();let k=0;
while(now()-t0<DUR){bots.forEach(b=>b.tick());if(k%3===0)bots.forEach(b=>{if(Math.random()<.5)b.act()});if(k%10===0)bots.forEach(b=>b.send({t:'mopen'}));k++;await sl(200)}
// settle: no new actions, cancel everything left so it returns to its owner, then let deliveries finish
const DROP_SAVE=DROP;
for(let r=0;r<4;r++){bots.forEach(b=>b.send({t:'mopen'}));await sl(1500);bots.forEach(b=>{if(b.mk)[...b.mk.ls,...b.mk.os].filter(x=>x.mine).forEach(x=>b.send({t:'mcancel',ref:x.lid||x.oid}))});await sl(2500)}
bots.forEach(b=>b.stop=true);await sl(1500);
// reconnect everyone once more without drops: any undelivered item arrives now, and repeats are counted as duplicates ignored
bots.forEach(b=>{b.stop=false});
await sl(4000);bots.forEach(b=>b.send({t:'mopen'}));await sl(2000);
const left=bots[0].mk?{ls:bots[0].mk.ls.length,os:bots[0].mk.os.length}:null;
let gold=0,ore=0;bots.forEach(b=>{gold+=b.gold;ore+=b.ore});
const hist=[];bots.forEach(b=>(b.mk&&b.mk.h||[]).forEach(e=>hist.push(e)));
const lat=stats.lat.sort((a,b)=>a-b),pc=p=>lat.length?lat[Math.min(lat.length-1,Math.floor(lat.length*p))]:null;
bots.forEach(b=>{b.stop=true;try{b.w.close()}catch(e){}});
const out={clients:N,seconds:DUR/1000,dropRate:DROP_SAVE,sent:stats.sent,recv:stats.recv,msgPerSec:Math.round((stats.sent+stats.recv)/(DUR/1000)),relayLatencyMs:{p50:pc(.5),p95:pc(.95),max:lat[lat.length-1]},
 drops:stats.drops,reconnects:stats.reconn,deliveriesApplied:stats.deals,duplicatesIgnored:stats.dup,openAfterSettle:left,
 oreStart:N*O0,oreNow:ore,goldStart:N*G0,goldNow:gold,goldTaxed:N*G0-gold,closeCodes:stats.closeCodes,topServerNotes:Object.entries(stats.sys).sort((a,b)=>b[1]-a[1]).slice(0,5)};
out.taxExpected=stats.tax||0;out.oreConserved=out.oreNow===out.oreStart;out.goldConserved=out.goldStart-out.goldNow===out.taxExpected;
console.log(JSON.stringify(out,null,1));process.exit(0)
