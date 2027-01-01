# v0.11.0 Phase 3.3/3.4: individual equipment records and rarity. Old saves move their upgrades onto every copy they
# owned; enhancing, socketing and enchanting change one item; rarity rolls on drops and crafting; soulbound items stay
# with their owner; quests, presets and the bank work with item instances.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
URL='http://127.0.0.1:8766/tests/_t.html'
async def load(pg,sv):
    await pg.goto(URL);await pg.wait_for_timeout(600)
    await pg.evaluate("s=>{localStorage.clear();localStorage.setItem('emberfall-save-v1',s)}",sv);await pg.reload();await pg.wait_for_timeout(1200)
    await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn')
    await until(pg,"typeof S!=='undefined'&&!!S&&state==='play'",30000);await pg.wait_for_timeout(800)
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    ids=json.loads(await ev(pg,"""JSON.stringify((()=>{const ok=k=>usableBy(ITEMS[k],'warrior');
      const W=Object.keys(ITEMS).filter(k=>ITEMS[k].t==='weapon'&&ok(k)&&ITEMS[k].req<=10&&ITEMS[k].pow>0).sort((a,b)=>ITEMS[a].req-ITEMS[b].req)[0];
      const B=Object.keys(ITEMS).filter(k=>ITEMS[k].t==='body'&&ok(k)&&ITEMS[k].req<=10).sort((a,b)=>ITEMS[a].req-ITEMS[b].req)[0];
      const H=Object.keys(ITEMS).filter(k=>ITEMS[k].t==='head'&&ok(k)&&ITEMS[k].req<=10)[0];
      return {W,B,H,wpow:ITEMS[W].pow,bdef:ITEMS[B].def}})())"""))
    W,B,H=ids['W'],ids['B'],ids['H']
    # 1. an old save: upgrades per item type become upgrades on each copy
    old={"name":"Oldie","cls":"warrior","cx":{"warrior":60000},"sx":{"smithing":200000},"gold":5000,"inv":{W:2,B:2,"iron_bar":40,"ruby":2},"bank":{W:1},
         "eq":{"weapon":W},"q":{},"flags":{},"qv":2,"v":11,"tut":"done","enh":{W:3},"sock":{W:"ruby"},"ench":{W:2},"pos":{"x":0,"z":6,"f":0}}
    await load(pg,json.dumps(old))
    st=json.loads(await ev(pg,f"""JSON.stringify((()=>{{const ws=[S.eq.weapon,...Object.keys(S.inv).filter(k=>ibase(k)==='{W}'),...Object.keys(S.bank).filter(k=>ibase(k)==='{W}')];
      return {{v:S.v,n:ws.length,allInst:ws.every(isInst),uids:new Set(ws.map(k=>iinfo(k).u)).size,mods:ws.every(k=>iinfo(k).e===3&&iinfo(k).g==='ruby'&&iinfo(k).n===2),
       legacy:Object.keys(S.enh).length+Object.keys(S.sock).length+Object.keys(S.ench).length,kept:S.mods11&&S.mods11.enh['{W}'],B:S.inv['{B}'],
       pow:wPow(),expect:Math.round({ids['wpow']}*1.18)+2+3,backup:backups().some(x=>/before update/.test(x.why))}}}})())"""))
    check(R,'old save: every copy (equipped, bag, bank) keeps its +3, ruby and enchantment as its own record',st['v']>=12 and st['n']==4 and st['allInst'] and st['uids']==4 and st['mods'],st)
    check(R,'old save: the per-type tables are emptied and kept aside; unmodified items stay plain',st['legacy']==0 and st['kept']==3 and st['B']==2,st)
    check(R,'old save: weapon power is unchanged by the move',st['pow']==st['expect'],st)
    check(R,'a backup of the old save is kept before the update',st['backup'])
    # 2. enhancing one copy changes only that copy
    await ev(pg,f"equip('{B}');openPanel('enhance')")
    await until(pg,"!!document.querySelector('#pc [data-act=enh]')",5000)
    bid=await ev(pg,"S.eq.body");await ev(pg,"(()=>{const c=enhCost(S.eq.body);S.inv[c.bar]=60;S.gold=1e5;refreshPanel()})()");await pg.wait_for_timeout(300)
    await ev(pg,f"document.querySelector('#pc [data-act=enh][data-id=\"{bid}\"]').click()")
    st=json.loads(await ev(pg,f"JSON.stringify({{eq:S.eq.body,e:iinfo(S.eq.body).e,other:S.inv['{B}'],def:armorDef(),name:$('#pc').textContent.includes('+1')}})"))
    check(R,'enhancing the worn body armour makes that copy +1',st.get('e')==1 and isinstance(st['eq'],str) and '#' in st['eq'],st)
    check(R,'the other copy in the bag stays +0',st['other']==1,st)
    await ev(pg,f"S.inv['sapphire']=1;refreshPanel()");await until(pg,"!!document.querySelector('#pc [data-act=sock]')",5000)
    await ev(pg,"document.querySelector(`#pc [data-act=sock][data-s=sapphire][data-id=\"${S.eq.body}\"]`).click()")
    check(R,'socketing a gem goes into that copy only',await ev(pg,"iinfo(S.eq.body).g==='sapphire'&&iinfo(S.eq.body).e===1"),await ev(pg,"S.eq.body"))
    # 3. presets follow the upgraded item across a class change
    body=await ev(pg,"S.eq.body")
    await ev(pg,"P.combatT=99;switchClass('mage')");await ev(pg,"P.combatT=99;switchClass('warrior')")
    check(R,'switching class and back puts the same upgraded copy back on',await ev(pg,f"S.eq.body==='{body}'"),await ev(pg,"S.eq.body"))
    # 4. bank keeps the instance
    await ev(pg,f"S.bank['{body}']=1;S.eq.body=null;takeItem('{body}',1)")
    check(R,'an instance can sit in the bank and come back unchanged',await ev(pg,f"!S.bank['{body}']"))
    # 5. rarity rolls
    rolls=json.loads(await ev(pg,f"""JSON.stringify((()=>{{const b=baseQ('{W}'),o={{mon:[0,0,0,0,0,0,0],boss:[0,0,0,0,0,0,0],hboss:[0,0,0,0,0,0,0],craft0:0,craft40:0,bound:0,mythicBound:true}};
      for(let i=0;i<3000;i++){{o.mon[rarOf(rollGear('{W}',{{}}))]++;const bb=rollGear('{W}',{{boss:1}});o.boss[rarOf(bb)]++;const h=rollGear('{W}',{{boss:1,hx:1}});o.hboss[rarOf(h)]++;if(rarOf(h)===6&&!isBound(h))o.mythicBound=false;
        if(rarOf(rollGear('{W}',{{craft:1,margin:0}}))>b)o.craft0++;if(rarOf(rollGear('{W}',{{craft:1,margin:40}}))>b)o.craft40++;if(isBound(bb))o.bound++}}
      o.b=b;o.monMin=o.mon.findIndex(x=>x>0);return o}})())"""))
    bq=rolls['b']
    check(R,'monster drops are never below the item\'s usual rarity and mostly keep it',rolls['monMin']==bq and rolls['mon'][bq]>2000,rolls)
    check(R,'boss drops are always better than usual',rolls['boss'][bq]==0,rolls['boss'])
    check(R,'only heroic bosses drop Mythic, and Mythic is soulbound',sum(rolls['boss'][6:])==0 and (bq<4 or rolls['hboss'][6]>0) and rolls['mythicBound'],rolls['hboss'])
    check(R,'a skilled crafter makes better copies more often',rolls['craft40']>rolls['craft0']*2,[rolls['craft0'],rolls['craft40']])
    st=json.loads(await ev(pg,f"JSON.stringify((()=>{{const S2=Object.keys(ITEMS).filter(k=>ITEMS[k].t==='weapon'&&ITEMS[k].pow>=40&&baseQ(k)<=3)[0],b=baseQ(S2),hi=imake(S2,{{r:Math.min(6,b+2)}});return {{base:effStats(S2).pow,hi:effStats(hi).pow,col:QCOL[quality(hi)],name:qn(hi)}}}})())"))
    check(R,'a rarer copy has higher stats (about 6% a step)',st['hi']>st['base'] and st['hi']<=st['base']*1.2+1,st)
    # 6. soulbound items cannot be traded or listed
    bound=await ev(pg,f"imake('{W}',{{r:5,b:1}})")
    await ev(pg,f"S.inv['{bound}']=1")
    check(R,'soulbound items cannot be listed on the market',not await ev(pg,f"mkTradeable('{bound}')") and await ev(pg,f"mkTradeable('{W}')"))
    check(R,'the tooltip names rarity and soulbound',await ev(pg,f"/Legendary copy/.test(itemTip('{bound}'))&&/Soulbound/.test(itemTip('{bound}'))"),await ev(pg,f"itemTip('{bound}').slice(0,300)"))
    # 7. a base-item quest step accepts any copy; base counts include copies
    await ev(pg,f"for(const k of Object.keys(S.inv))if(ibase(k)==='{H}')delete S.inv[k];S.inv[imake('{H}',{{r:3}})]=1")
    check(R,'counting an item by its base id includes upgraded copies',await ev(pg,f"haveAll('{H}')===1"))
    await ev(pg,f"takeItem('{H}',1)")
    check(R,'taking an item by its base id takes a copy',await ev(pg,f"haveAll('{H}')===0"))
    # 8. crafting gear can make a rarer copy; drops from a boss arrive as instances on the ground
    await ev(pg,"const r=Math.random;Math.random=()=>0.001;window.__g=rollGear(Object.keys(ITEMS).find(k=>ITEMS[k].t==='weapon'),{craft:1,margin:50});Math.random=r")
    check(R,'a crafted piece can come out rarer than usual',await ev(pg,"isInst(window.__g)&&rarOf(window.__g)>baseQ(window.__g)"))
    check(R,'names of upgraded copies show their level',await ev(pg,f"/\\+3/.test(qn(imake('{W}',{{e:3}})))"))
    # 9. the save stays valid: reload keeps every instance
    await ev(pg,"save()");keys=await ev(pg,"JSON.stringify(Object.keys(S.inv).filter(isInst).sort())")
    await pg.reload();await pg.wait_for_timeout(1200);await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await until(pg,"typeof S!=='undefined'&&!!S&&state==='play'",30000)
    check(R,'instances survive saving and loading',await ev(pg,"JSON.stringify(Object.keys(S.inv).filter(isInst).sort())")==keys and await ev(pg,"S.v===SAVE_V"))
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
