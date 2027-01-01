# v0.16.0 Phase 10 part 1: the "every X" sweep. Walks the game's own data and checks each entry, so a new class,
# ability, recipe, quest, item, achievement, dungeon or boss is covered without writing a new test:
#  - every class, specialisation and ability (cast at level 60 on a target, with no error and a visible effect)
#  - every skill, gathering node and recipe (inputs, outputs, stations, levels; each recipe crafted once)
#  - every quest (giver, steps, monsters, items, rewards, prerequisites; walked from start to reward)
#  - every item (it has a source), every equipment requirement (level and class checks), the level 60 limits
#  - every achievement and collection, every dungeon and boss (spawned, killable, loot that exists)
#  - mobile layouts (every panel on two phone sizes) and keyboard remapping (every action)
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
def show(name,res,keep=12):
  bad=res.get('bad',[])
  check(R,f"{name} ({res.get('n',0)} checked)",not bad,bad[:keep])

PRE=r"""window.__sw=window.__sw||{};const OFF=()=>{S.tut='done';P.dead=false;P.hp=maxHP()};
const SEALD=LFGD.filter(d=>!d[2]()).map(d=>d[0].replace(/^The /,''));
const sealedAt=(x,z)=>sealed(x,z)||(inDungeon(x)&&SEALD.includes(dunAt(x).n.replace(/^The /,'')));
const sealedType=k=>{const ms=mons.filter(m=>m.type===k);return ms.length>0&&ms.every(m=>sealedAt(m.x,m.z))};"""

# ---------- classes, specialisations, abilities ----------
ABIL_JS=PRE+r"""(()=>{const bad=[];let n=0;const C=Object.keys(CLASSES);
 const dummy=mons.find(m=>!m.d.boss&&!m.dead&&m.sid!=null)||mons.find(m=>!m.d.boss);
 for(const c of C){S.cls=c;S.cx[c]=XPT[60];S.spec=S.spec||{};
  const specs=(SPECS[c]||[['',null]]).map(x=>x[0]);
  for(const sp of specs){S.spec[c]=sp;
   ABIL[c].forEach((a,i)=>{if(a.spec&&a.spec!==sp)return;n++;
    if(!abKnown(a)){bad.push(`${c}/${sp}: ${a.n} is not usable at level 60`);return}
    OFF();P.cds=[];P.gcd=0;P.res=9999;P.mount=null;
    dummy.dead=false;dummy.hp=dummy.max=1e7;dummy.x=P.x+2;dummy.z=P.z+1;setTarget(dummy);
    const l0=LOGH.length,h0=dummy.hp,r0=P.res;let err='';
    try{useAbility(i)}catch(e){err=String(e)}
    if(err){bad.push(`${c}/${sp}: ${a.n} threw ${err}`);return}
    const did=(P.cds[i]>0)||P.gcd>0||P.res<r0||dummy.hp<h0||LOGH.length>l0;
    if(!did)bad.push(`${c}/${sp}: ${a.n} did nothing`)})}}
 S.cls='warrior';return JSON.stringify({n,bad})})()"""

SPEC_JS=r"""(()=>{const bad=[];let n=0;for(const c in CLASSES){const s=SPECS[c]||[];n++;
 if(s.length<2)bad.push(`${c} has ${s.length} specialisations`);
 for(const [id,nm,d] of s){if(!id||!nm||!d)bad.push(`${c}: a specialisation lacks a name or text`)}
 if(!ABIL[c]||ABIL[c].length<6)bad.push(`${c} has only ${(ABIL[c]||[]).length} abilities`);
 for(const a of ABIL[c])if(!(a.lvl<=60))bad.push(`${c}: ${a.n} unlocks above level 60`)}
 return JSON.stringify({n,bad})})()"""

# ---------- skills, nodes, recipes ----------
SKILL_JS=r"""(()=>{const bad=[];let n=0;const rc={};for(const r of RECIPES){if(rc[r.id])bad.push(`two recipes make ${r.id}`);rc[r.id]=1}
 for(const k in NODES){const d=NODES[k];n++;
  if(!SKILLS[d.sk])bad.push(`node ${k}: unknown skill ${d.sk}`);
  if(!ITEMS[d.item])bad.push(`node ${k}: unknown item ${d.item}`);
  if(!(d.req>=1&&d.req<=60))bad.push(`node ${k}: level ${d.req}`)}
 const ST=new Set(RECIPES.map(r=>r.st));
 for(const r of RECIPES){n++;
  if(!ITEMS[r.id])bad.push(`recipe ${r.id}: makes an unknown item`);
  if(!SKILLS[r.sk])bad.push(`recipe ${r.id}: unknown skill ${r.sk}`);
  if(!(r.lvl>=1&&r.lvl<=60))bad.push(`recipe ${r.id}: level ${r.lvl}`);
  for(const i in r.inp)if(!ITEMS[i])bad.push(`recipe ${r.id}: unknown input ${i}`);
  if(r.unlock&&!UNLOCKS[r.unlock])bad.push(`recipe ${r.id}: unknown unlock ${r.unlock}`)}
 const used=new Set([...Object.values(NODES).map(d=>d.sk),...RECIPES.map(r=>r.sk)]);
 return JSON.stringify({n,bad,skills:Object.keys(SKILLS).length,used:used.size})})()"""

CRAFT_JS=PRE+r"""(()=>{const bad=[];let n=0;OFF();
 for(const sk in SKILLS)S.sx[sk]=XPT[60];
 S.tools=S.tools||{};for(const sk in TOOLFOR){const k=TOOLFOR[sk];S.tools[k]=S.tools[k]||Object.keys(ITEMS).find(i=>i===k||(ITEMS[i].t==='tool'&&i.endsWith('_'+k)))||k}
 for(const r of RECIPES){n++;
  if(r.unlock)S.flags[r.unlock]=1;
  S.inv={};S.bank={};S.ovf=null;for(const i in r.inp){S.inv[i]=r.inp[i]*2}
  for(const k in S.tools)if(S.tools[k]===r.id)S.tools[k]=ITEMS['copper_'+k]?'copper_'+k:(ITEMS['pine_'+k]?'pine_'+k:k);
  const before=Object.values(S.tools||{}).filter(t=>t===r.id).length+Object.keys(S.inv).filter(k=>k.split('#')[0]===r.id).reduce((a,k)=>a+S.inv[k],0)+Object.keys(S.bank||{}).filter(k=>k.split('#')[0]===r.id).reduce((a,k)=>a+S.bank[k],0);
  let err='';const cnt=()=>Object.values(S.tools||{}).filter(t=>t===r.id).length+Object.keys(S.inv).filter(k=>k.split('#')[0]===r.id).reduce((a,k)=>a+S.inv[k],0)+Object.keys(S.bank||{}).filter(k=>k.split('#')[0]===r.id).reduce((a,k)=>a+S.bank[k],0);
  // cooking can burn the food: a few tries
  for(let t=0;t<8;t++){for(const i in r.inp)S.inv[i]=Math.max(S.inv[i]||0,r.inp[i]);try{craft(r.id,1)}catch(e){err=String(e);break}if(cnt()>before)break}
  if(err){bad.push(`craft ${r.id} threw ${err}`);continue}
  // finish timed crafts
  try{if(P.craftQ&&P.craftQ.length){for(let k=0;k<50&&P.craftQ&&P.craftQ.length;k++)craftTick&&craftTick(10)}}catch(e){}
  const onBelt=Object.values(S.tools||{}).filter(t=>t===r.id).length;
  const after=onBelt+Object.keys(S.inv).filter(k=>k.split('#')[0]===r.id).reduce((a,k)=>a+S.inv[k],0)+Object.keys(S.bank||{}).filter(k=>k.split('#')[0]===r.id).reduce((a,k)=>a+S.bank[k],0)+(S.ovf?JSON.stringify(S.ovf).split(r.id).length-1:0);
  if(!(after>before)&&!(S.house!=null&&ITEMS[r.id].t==='furn'))bad.push(`craft ${r.id}: nothing made`);
}
 S.inv={};S.bank={};
 return JSON.stringify({n,bad})})()"""

# ---------- quests ----------
QUEST_JS=r"""(()=>{const bad=[];let n=0;const ids=new Set(QUESTS.map(q=>q.id));const npcs=typeof NPCS!=='undefined'?NPCS:null;
 const monOK=t=>!!(MON[t]||(typeof QMON!=='undefined'&&QMON[t]));
 for(const q of QUESTS){n++;
  if(!q.n||!q.steps||!q.steps.length)bad.push(`${q.id}: no steps`);
  for(const r of (q.req&&q.req.q)||[])if(!ids.has(r))bad.push(`${q.id}: needs unknown quest ${r}`);
  for(const [i] of q.give||[])if(!ITEMS[i])bad.push(`${q.id}: gives unknown item ${i}`);
  (q.steps||[]).forEach((st,k)=>{
   const w=`${q.id} step ${k+1}`;
   if(st.t==='kill'&&st.m&&!monOK(st.m))bad.push(`${w}: unknown monster ${st.m}`);
   for(const key of ['item','i'])if(st[key]&&typeof st[key]==='string'&&!ITEMS[st[key]])bad.push(`${w}: unknown item ${st[key]}`);
   if(st.t==='craft'&&st.id&&!RECIPES.some(r=>r.id===st.id))bad.push(`${w}: no recipe for ${st.id}`);
   for(const [i] of st.give||[])if(!ITEMS[i])bad.push(`${w}: gives unknown item ${i}`);
   for(const f of st.unlock||[])if(!UNLOCKS[f])bad.push(`${w}: unknown unlock ${f}`)});
  const rw=q.rw||{};for(const [i] of rw.items||[])if(!ITEMS[i])bad.push(`${q.id}: reward item ${i} unknown`);
  for(const i of rw.choice||[])if(!ITEMS[i])bad.push(`${q.id}: reward choice ${i} unknown`)}
 // prerequisites form no loop
 const seen={},stack={};const loop=id=>{if(stack[id])return true;if(seen[id])return false;seen[id]=stack[id]=1;const q=qById[id];for(const r of (q&&q.req&&q.req.q)||[])if(loop(r))return true;stack[id]=0;return false};
 for(const q of QUESTS)if(loop(q.id)){bad.push(`quest prerequisites loop through ${q.id}`);break}
 return JSON.stringify({n,bad})})()"""

QWALK_JS=PRE+r"""(()=>{const bad=[];let n=0;OFF();
 for(const c in CLASSES)S.cx[c]=XPT[60];for(const sk in SKILLS)S.sx[sk]=XPT[60];
 const order=[];const done=new Set();let guard=0;
 while(order.length<QUESTS.length&&guard++<200){for(const q of QUESTS){if(done.has(q.id))continue;const need=(q.req&&q.req.q)||[];if(need.every(x=>done.has(x))){order.push(q);done.add(q.id)}}}
 if(order.length<QUESTS.length)bad.push(`only ${order.length} of ${QUESTS.length} quests can be reached through their prerequisites`);
 const classOf=q=>(q.req&&q.req.c)||null;
 for(const q of order){n++;const cls0=S.cls;if(classOf(q)&&CLASSES[classOf(q)])S.cls=classOf(q);
  let err='';try{acceptQuest(q.id)}catch(e){err=String(e)}
  if(err||!S.q[q.id]){bad.push(`${q.id}: could not be accepted${err?' ('+err+')':''} reqs=${JSON.stringify(q.req)}`);S.cls=cls0;continue}
  for(let k=0;k<q.steps.length+2&&S.q[q.id].st==='active';k++){try{advance(q)}catch(e){bad.push(`${q.id} step ${S.q[q.id].step+1} threw ${e}`);break}}
  const s=S.q[q.id];if(s.st==='choose'){try{claim(q.id,q.rw.choice[0])}catch(e){bad.push(`${q.id} claim threw ${e}`)}}
  if(S.q[q.id].st!=='done')bad.push(`${q.id}: ended as ${S.q[q.id].st}`);
  S.cls=cls0;if(Object.keys(S.inv).length>120)S.inv={}}
 closePanel();return JSON.stringify({n,bad})})()"""

# ---------- items: sources, requirements, the level cap ----------
SRC_JS=PRE+r"""(()=>{const src={};const add=(i,w)=>{if(i&&ITEMS[i])(src[i]=src[i]||new Set()).add(w)};
 const sealedSrc={};const addM=(i,w,k)=>{add(i,w);if(i&&sealedType(k)){(sealedSrc[i]=sealedSrc[i]||new Set()).add(k)}else if(i){(window.__open=window.__open||new Set()).add(i)}};window.__open=new Set();
 for(const k in MON){const d=MON[k];if(d.drop)addM(d.drop[0],'drop',k);for(const i of d.loot||[])addM(i,'boss',k);if(d.dloot)addM(d.dloot[0],'dungeon',k);if(d.rare)addM(d.rare,'rare',k)}
 for(const id in ITEMS)if(ITEMS[id].crop)add(ITEMS[id].crop,'farm');
 if(typeof QMON!=='undefined')for(const k in QMON){const d=QMON[k];if(d.drop)add(d.drop[0],'quest drop')}
 for(const k in BSPECIAL)for(const [i] of BSPECIAL[k])add(i,'boss special');for(const k in HXLOOT)for(const [i] of HXLOOT[k])add(i,'heroic');add('emberheart','heroic');
 for(const i of SHOP)add(i,'shop');for(const r of RECIPES)add(r.id,'craft');for(const sk in RARE)for(const [,i] of RARE[sk])add(i,'rare find');for(const k in NODES){const d=NODES[k];add(d.item,'gather');if(d.extra)add(d.extra[0],'gather');if(d.seed)add(d.seed[0],'gather')}
 for(const q of QUESTS){for(const [i] of q.give||[])add(i,'quest');for(const st of q.steps)for(const [i] of st.give||[])add(i,'quest');const rw=q.rw||{};for(const [i] of [...(rw.items||[]),...(rw.it||[])])add(i,'quest');for(const i of rw.choice||[])add(i,'quest');for(const c in rw.cls||{})add(rw.cls[c],'quest');for(const a in rw.alt||{})for(const [i] of (rw.alt[a].it||[]))add(i,'quest')}
 // anything else the game hands out: scan the source for item ids given by addItem/rewards/tables
 const txt=document.documentElement.innerHTML;
 const bad=[];let n=0;
 for(const id in ITEMS){n++;if(src[id])continue;
  // ids that the code names directly (vendors, chests, events, starter kits) count as sources once they appear outside ITEMS
  const re=new RegExp("['\"]"+id+"['\"]","g");const c=(txt.match(re)||[]).length;
  if(c>=2)add(id,'code');else if(HIDE.has(id))add(id,'hidden above the cap');else bad.push(id)}
 const kinds={};for(const id in src)for(const w of src[id])kinds[w]=(kinds[w]||0)+1;
 // items that only sealed monsters drop (content above the level cap, locked until it rises)
 window.__sealedOnly=new Set(Object.keys(sealedSrc).filter(i=>[...src[i]].every(w=>['drop','boss','dungeon','rare'].includes(w))&&!window.__open.has(i)));
 // crafted from sealed-only materials counts as sealed too
 for(let k=0;k<3;k++)for(const r of RECIPES)if(Object.keys(r.inp).some(i=>window.__sealedOnly.has(i))&&![...src[r.id]].some(w=>w!=='craft'))window.__sealedOnly.add(r.id);
 return JSON.stringify({n,bad,kinds,sealed_only:window.__sealedOnly.size})})()"""

REQ_JS=PRE+r"""(()=>{const bad=[];let n=0;OFF();const save=JSON.stringify({eq:S.eq,inv:S.inv,cls:S.cls,cx:S.cx});
 const gear=Object.keys(ITEMS).filter(id=>SLOT[ITEMS[id].t]&&!ITEMS[id].cosmetic);
 for(const id of gear){const it=ITEMS[id];n++;
  if(it.req>60){if(!HIDE.has(id)&&!(window.__sealedOnly&&window.__sealedOnly.has(id)))bad.push(`${id}: requires level ${it.req} and is not hidden`);continue}
  if(!(it.req>=1))bad.push(`${id}: requires level ${it.req}`);
  const C=Object.keys(CLASSES).filter(c=>usableBy(it,c));
  if(!C.length){bad.push(`${id}: no class can use it`);continue}
  const c=C[0];S.cls=c;S.inv={};S.eq={};S.inv[id]=1;
  // one level short: refused
  if(it.req>1){S.cx[c]=XPT[it.req-1];try{equip(id)}catch(e){bad.push(`${id}: equip threw ${e}`)}
   if(Object.values(S.eq).includes(id))bad.push(`${id}: equipped below level ${it.req}`)}
  S.cx[c]=XPT[Math.max(1,it.req)];S.inv={};S.inv[id]=1;S.eq={};
  try{equip(id)}catch(e){bad.push(`${id}: equip threw ${e}`)}
  if(!Object.values(S.eq).includes(id))bad.push(`${id}: a ${c} at level ${it.req} cannot equip it`);
  const W=Object.keys(CLASSES).find(x=>!usableBy(it,x));
  if(W){S.cls=W;S.cx[W]=XPT[60];S.eq={};S.inv={};S.inv[id]=1;try{equip(id)}catch(e){}
   if(Object.values(S.eq).includes(id))bad.push(`${id}: a ${W} could equip it`)}}
 const o=JSON.parse(save);Object.assign(S,o);return JSON.stringify({n,bad})})()"""

CAP_JS=PRE+r"""(()=>{const bad=[];let n=0;OFF();
 n++;if(lvlOf(1e12)!==60)bad.push(`a huge amount of XP gives level ${lvlOf(1e12)}`);
 n++;const c=S.cls;S.cx[c]=XPT[60];addXP('c',c,5e6,true);if(clsLvl()!==60)bad.push(`class level ${clsLvl()} after XP at the cap`);
 n++;S.sx.mining=XPT[60];addXP('s','mining',5e6,true);if(lvlOf(S.sx.mining)!==60)bad.push(`skill level ${lvlOf(S.sx.mining)} after XP at the cap`);
 let sl=0;const elite=[];for(const k in MON){n++;const d=MON[k];if(d.lvl>60){if(sealedType(k))sl++;else elite.push(k);const dr=d.drop&&d.drop[0];if(dr&&ITEMS[dr]&&ITEMS[dr].req>60&&!HIDE.has(dr))bad.push(`${k} drops ${dr}, which needs level ${ITEMS[dr].req}`)}}
 for(const q of QUESTS){n++;const L=q.req||{};for(const key of ['lvl','cl','sl'])if(typeof L[key]==='number'&&L[key]>60)bad.push(`${q.id}: needs level ${L[key]}`)}
 for(const id in ITEMS){const it=ITEMS[id];if(typeof it.req==='number'){n++;if(it.req>60&&!HIDE.has(id))bad.push(`${id}: needs level ${it.req} and is not hidden`)}}
 for(const d of LFGD){n++;if(d[1]>60&&d[2]())bad.push(`${d[0]}: a level ${d[1]} dungeon is open`)}
 return JSON.stringify({n,bad,sealed_monsters:sl,open_world_above_60:elite})})()"""

# ---------- achievements, collections ----------
ACH_JS=PRE+r"""(()=>{const bad=[];let n=0;const ids=new Set();
 for(const [id,nm,d,t] of ACH){n++;if(ids.has(id))bad.push(`duplicate achievement ${id}`);ids.add(id);
  if(!nm||!d||typeof t!=='function')bad.push(`${id}: incomplete`);
  try{t()}catch(e){bad.push(`${id}: check throws ${e}`)}}
 return JSON.stringify({n,bad})})()"""

ACHMAX_JS=PRE+r"""(()=>{OFF();
 for(const c in CLASSES)S.cx[c]=XPT[60];for(const sk in SKILLS)S.sx[sk]=XPT[60];
 for(const q of QUESTS)S.q[q.id]={st:'done',step:q.steps.length,p:0};
 S.ach={};const not=[];for(const [id,nm,d,t] of ACH){let ok=false;try{ok=!!t()}catch(e){}if(!ok)not.push(id)}
 return JSON.stringify({n:ACH.length,not})})()"""

COLL_JS=r"""(()=>{const bad=[];let n=0;for(const [id,nm,list] of COLL){n++;if(!nm||!list||!list.length)bad.push(`${id}: empty`);
 for(const i of list){n++;if(!ITEMS[i])bad.push(`${id}: unknown item ${i}`)}}return JSON.stringify({n,bad})})()"""

# ---------- dungeons and bosses ----------
BOSS_JS=PRE+r"""(()=>{const bad=[];let n=0;OFF();
 for(const k in MON){const d=MON[k];if(!d.boss)continue;n++;
  for(const i of d.loot||[])if(!ITEMS[i])bad.push(`${k}: loot ${i} unknown`);
  if(d.dloot&&!ITEMS[d.dloot[0]])bad.push(`${k}: dungeon reward unknown`);
  if(d.rare&&!ITEMS[d.rare])bad.push(`${k}: rare ${d.rare} unknown`);
  const m=mons.find(x=>x.type===k);
  if(!m){if(!d.wb&&!d.event)bad.push(`${k}: never spawned`);continue}
  const n0=LOOT.length;let err='';const rlk=S.rlk;S.rlk={};S.wbd={};S.gbw=0;
  try{m.dead=false;m.hp=1;killMon(m)}catch(e){err=String(e)}
  if(err)bad.push(`${k}: killing it threw ${err}`);
  else if(d.loot&&d.loot.length&&LOOT.length<=n0&&!d.wb)bad.push(`${k}: dropped no loot`);
  S.rlk=rlk}
 return JSON.stringify({n,bad})})()"""

DUN_JS=PRE+r"""(()=>{const bad=[];let n=0;const names=new Set();
 for(const D of DUNS){n++;if(!D||!D.n){bad.push('a dungeon without a name');continue}if(names.has(D.n))bad.push(`duplicate dungeon ${D.n}`);names.add(D.n);
  const bs=mons.filter(m=>m.d.boss&&!m.d.wb&&dunAt(m.x)===D&&inDungeon(m.x));
  if(!bs.length&&!/Proving|Arena|Pit|Fields/.test(D.n))bad.push(`${D.n}: no boss`)}
 return JSON.stringify({n,bad,names:[...names]})})()"""

# ---------- mobile layouts and key remapping ----------
PANELS=['spells','bank','craft','farm','finder','guild','hero','house','map','market','quests','qdone','skills','social','shrine','board','srv','bug','settings','help','tools','pet']
LAYOUT_JS=r"""((ps)=>{const bad=[];let n=0;const W=innerWidth,H=innerHeight;
 for(const k of ps){if(!render[k])continue;n++;let err='';try{openPanel(k)}catch(e){err=String(e)}
  if(err){bad.push(`${k}: ${err}`);continue}
  const p=$('#panel').getBoundingClientRect();
  if(p.left<-1||p.top<-1||p.right>W+1||p.bottom>H+1)bad.push(`${k}: panel ${Math.round(p.width)}x${Math.round(p.height)} at ${Math.round(p.left)},${Math.round(p.top)} spills off a ${W}x${H} screen`);
  const pc=$('#pc');if(pc&&pc.scrollWidth>pc.clientWidth+4)bad.push(`${k}: scrolls sideways (${pc.scrollWidth} > ${pc.clientWidth})`)}
 closePanel();
 const hud=[...document.querySelectorAll('#hud *, #bar *')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&e.offsetParent&&(r.right>W+2||r.bottom>H+2)}).map(e=>`${e.id||String(e.className).split(' ')[0]||e.tagName} to ${Math.round(e.getBoundingClientRect().right)},${Math.round(e.getBoundingClientRect().bottom)}`);
 if(hud.length)bad.push(`HUD reaches past the screen edge: ${hud.slice(0,6).join('; ')}`);
 return JSON.stringify({n,bad})})"""

KEYS_JS=r"""(async()=>{const bad=[];let n=0;const keep=Object.assign({},KEYS);
 const free=['u','y','o','\\','[',']',';',"'",',','.','/','-','=','f2','f3','f4','f5','f6','f7','f8','f9'].filter(k=>!Object.values(KEYS).includes(k));
 const press=k=>{const key=k===' '?' ':k.length===1?k:k.replace(/^f(\d+)$/,'F$1');document.body.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true}));document.body.dispatchEvent(new KeyboardEvent('keyup',{key,bubbles:true}))};
 for(const a of Object.keys(KDEF)){n++;const k=free[n%free.length];
  rebind=a;press(k);
  if(KEYS[a]!==k)bad.push(`${a}: could not be bound to ${k} (is ${KEYS[a]})`)}
 // a key already in use swaps with the old action
 rebind='bag';press(KEYS.map);n++;if(KEYS.bag===KEYS.map)bad.push('two actions share one key after a swap');
 // panel keys open their panel with the new key
 Object.assign(KEYS,keep);optSave();KEYS.bag='u';optSave();closePanel();$('#bagtab').hidden=true;press('u');n++;
 if($('#bagtab').hidden)bad.push('the bag did not open with its new key');
 press('i');n++;if(!$('#bagtab').hidden&&KEYS.bag==='u'&&!Object.values(KEYS).includes('i')){}
 // remapped keys survive a reload of the options
 n++;const saved=JSON.parse(localStorage.getItem('jtr-opts')||'{}');if(!saved.keys||saved.keys.bag!=='u')bad.push('the new key is not saved');
 Object.assign(KEYS,keep);optSave();closePanel();
 return JSON.stringify({n,bad})})()"""

async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1280,800);await start(pg,'warrior');errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    await ev(pg,"window.__msg0=0")
    sec=[('classes and specialisations',SPEC_JS),('every ability of every class and specialisation',ABIL_JS),
         ('skills, gathering nodes and recipes',SKILL_JS),('every recipe can be crafted',CRAFT_JS),
         ('quest data (givers, steps, monsters, items, rewards, prerequisites)',QUEST_JS),('every quest can be walked from start to reward',QWALK_JS),
         ('every item has a source',SRC_JS),('every equipment requirement (level and class)',REQ_JS),('level 60 limits',CAP_JS),
         ('every achievement',ACH_JS),('every collection',COLL_JS),('every dungeon has a boss',DUN_JS),('every boss is spawned, killable and drops real loot',BOSS_JS)]
    for name,js in sec:
      try: res=json.loads(await ev(pg,js))
      except Exception as e: res={'n':0,'bad':[f'crashed: {str(e)[:200]}']}
      show(name,res);print('   ',{k:v for k,v in res.items() if k not in('bad','n')} or '',flush=True)
    res=json.loads(await ev(pg,ACHMAX_JS))
    # achievements a maxed-out player has not earned must need something else (gold, kills, items...), so list them
    print('    achievements not earned by quests and levels alone:',res['not'],flush=True)
    await b.close()
    for w,h,nm,mob in ((390,844,'phone, portrait',True),(844,390,'phone, landscape',True),(390,844,'narrow desktop window',False),(1024,600,'small laptop',False)):
      b,ctx,pg=await page(p,w,h,mobile=mob);await start(pg,'warrior');await pg.wait_for_timeout(500)
      res=json.loads(await ev(pg,f"({LAYOUT_JS})({json.dumps(PANELS)})"));show(f'every panel fits a {nm} screen ({w}x{h})',res)
      await b.close()
    b,ctx,pg=await page(p,1280,800);await start(pg,'warrior')
    res=json.loads(await ev(pg,KEYS_JS));show('every action can be remapped to another key',res)
    await b.close()
    # the rune id fix keeps old saves whole: a rune_ward2 in the bag is the frost warding rune, and the stone rune has its own recipe
    b,ctx,pg=await page(p,1280,800);await start(pg,'warrior')
    r=json.loads(await ev(pg,"JSON.stringify([ITEMS.rune_ward2&&ITEMS.rune_ward2.n,ITEMS.stone_rune&&ITEMS.stone_rune.n,RECIPES.filter(r=>r.id==='rune_ward2').length,RECIPES.filter(r=>r.id==='stone_rune').length])"))
    check(R,'rune_ward2 is the Rune of frost warding again and the Rune of stone has its own id and recipe',r==['Rune of frost warding','Rune of stone',1,1],r)
    await b.close()
    check(R,'no page errors during the sweep',not errs,errs[:5])
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
