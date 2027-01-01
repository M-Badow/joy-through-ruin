# v0.9.13: fixes from the v0.9.12 audit (market sellers, quest texts and rewards, zone names, overflow, bounty clock, sell-back price)
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
URL='http://127.0.0.1:8766/tests/_t.html'
async def load(pg,sv):
    await pg.goto(URL);await pg.wait_for_timeout(600)
    await pg.evaluate("s=>{localStorage.clear();localStorage.setItem('emberfall-save-v1',s)}",sv);await pg.reload();await pg.wait_for_timeout(1200)
    await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await pg.wait_for_timeout(3600)
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'ranger')
    st=json.loads(await ev(pg,"(()=>{const o=[];for(let i=0;i<40;i++){restock();o.push(...MK.stock)}return JSON.stringify(o)})()"))
    check(R,'every market listing has a seller name',all(isinstance(x['by'],str) and x['by'] for x in st),[x['by'] for x in st[:5]])
    gifts=json.loads(await ev(pg,"JSON.stringify([...QREWARD].filter(k=>!HIDE.has(k)))"))
    check(R,'no quest reward is ever sold on the market',not any(x['id'] in gifts for x in st),[x['id'] for x in st if x['id'] in gifts][:5])
    g=json.loads(await ev(pg,"JSON.stringify(QUESTS.find(q=>q.id==='q2').steps.find(s=>s.t==='goto'))"))
    check(R,'quest 2 sends players to the real Copperback Mines',abs(g['x']-58)<10 and abs(g['z']+91)<10,g)
    t=await ev(pg,"JSON.stringify(QUESTS)+JSON.stringify(GREET)")
    check(R,'no quest text mentions the old north road or forest edge',not any(w in t for w in ['north road','edge of the Whisperpine','edge of the Ashwood','east meadow']))
    z=json.loads(await ev(pg,"JSON.stringify([zoneOf(30,-112),zoneOf(0,-135),zoneOf(-114,-49),zoneOf(-29,63),zoneOf(10,95),zoneOf(58,-91),zoneOf(10,125)])"))
    check(R,'zone names match the map',z[1]=='Cinder Hollow' and z[2]=='Wolf Run' and z[3]=='First Meadow' and z[4]=='Glimmer Isle' and z[5]=='Copperback Mines' and z[6]=='Mirrorglass Lake' and z[0]!='Mirrorglass Lake',z)
    nosrc=json.loads(await ev(pg,"(buildSources(),JSON.stringify(Object.keys(ITEMS).filter(k=>!HIDE.has(k)&&!(ISRC[k]&&ISRC[k].length))))")) if await ev(pg,"typeof ISRC!=='undefined'") else None
    if nosrc is not None: check(R,'every item except the sealed void gem has a source',set(nosrc)<= {'void_gem'},nosrc)
    # class reward
    r=json.loads(await ev(pg,"(()=>{S.q.q5={st:'turn'};const b=S.bank.varro_bow||0,i=S.inv.varro_bow||0;claim('q5');return JSON.stringify([(S.bank.varro_bow||0)+(S.inv.varro_bow||0)-b-i,S.inv.guard_helm||S.bank.guard_helm||0])})()"))
    check(R,'quest 5 gives the ranger her own class weapon plus the shared rewards',r==[1,1],r)
    # overflow goes to the reward inbox (v0.11.2; before, over the bank limit), never the ground
    o=json.loads(await ev(pg,"(()=>{for(let i=0;i<40;i++)S.inv['dummy'+i]=0;const ks=Object.keys(ITEMS).filter(k=>!stacks(k)&&ITEMS[k].t!=='quest').slice(0,200);S.inv={};let j=0;while(bagFree()>0)S.inv[ks[j++]]=1;S.bank={};while(Object.keys(S.bank).length<bankSlots())S.bank[ks[j++]]=1;S.ibxL=[];const n=LOOT.length;addItem('trout',3);return JSON.stringify([(S.ibxL.find(e=>e.items.trout)||{items:{}}).items.trout||0,LOOT.length-n,bankUsed()<=bankSlots()])})()"))
    check(R,'when bag and bank are full, a reward goes to the reward inbox, never the ground or over the bank limit (v0.11.2)',o==[3,0,True],o)
    # sell back price
    pr=json.loads(await ev(pg,"(()=>{S.flags.pellbonus=1;MK.f={};const id=SHOP.find(k=>ITEMS[k].v>=20);return JSON.stringify([id,price(id),ITEMS[id].v])})()"))
    check(R,'Pell never pays more for his own stock than he charges',pr[1]<pr[2],pr)
    # bounty uses the server clock and cannot be repeated by rolling the device clock
    bt=json.loads(await ev(pg,"(()=>{const D=dialog;dialog=(l,cb)=>{cb&&cb()};S.q.q12={st:'done'};S.flags.bounty=1;S.inv.frost_heart=3;S.bty=null;S.btyT=null;const g=S.gold;bounty();const g1=S.gold;SRVDT=-3*864e5;bounty();const g2=S.gold;SRVDT=864e5+60e3;bounty();dialog=D;return JSON.stringify([g1-g,g2-g1,S.gold-g2])})()"))
    check(R,'the daily bounty cannot be repeated by setting the clock back, and works the next day',bt[0]==600 and bt[1]==0 and bt[2]==600,bt)
    await b.close()
    # existing players who finished quests get the new rewards once, in the bank
    b,ctx,pg=await page(p,1366,768)
    old={"name":"Vet","cls":"mage","cx":{"mage":200000},"sx":{},"gold":10,"inv":{},"bank":{"merchant_ring":1},"eq":{},"tools":{},"q":{"q1":{"st":"done"},"q2":{"st":"done"},"q9":{"st":"done"}},"flags":{},"qv":2,"tut":"done","pos":{"x":0,"z":9,"f":0},"v":10}
    await load(pg,json.dumps(old))
    st=json.loads(await ev(pg,"JSON.stringify({bank:S.bank,v:S.v,log:LOGH.join('|')})"))
    check(R,'finished quests deliver their new rewards (and the class weapon) to the bank',all(st['bank'].get(k)==1 for k in ['ashford_signet','torvalds_hammer','firestarter_wand']),st['bank'])
    check(R,'items the player already has are not given twice',st['bank'].get('merchant_ring')==1 and 'hearth_charm' not in st['bank'],st['bank'])
    check(R,'the player is told',"extra rewards" in st['log'],st['log'][-200:])
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
