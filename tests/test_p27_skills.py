# v0.11.1 Phase 4: skills and economy. Unlocks every few levels in every skill (rare finds, new recipes, house stages,
# farming fixed below the cap), level-60 skill capes, enhancement to +10 and reforging with profession materials,
# feasts and elixirs, bank expansion and new gold sinks; old saves load unchanged.
import asyncio,sys,json,re
from playwright.async_api import async_playwright
from harness import *
R=[]
URL='http://127.0.0.1:8766/tests/_t.html'
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    # 1. content is complete and inside the level cap
    st=json.loads(await ev(pg,"""JSON.stringify({recipes:RECIPES.filter(r=>!ITEMS[r.id]||Object.keys(r.inp).some(k=>!ITEMS[k])).map(r=>r.id),
      sun:ITEMS.sunfruit_seed.req,sunHidden:HIDE.has('sunfruit_seed'),seeds:Object.keys(ITEMS).filter(k=>ITEMS[k].t==='seed'&&!HIDE.has(k)).map(k=>ITEMS[k].req).sort((a,b)=>a-b),
      rareUsed:Object.values(RARE).flat().map(x=>x[1]).filter(id=>id!=='ascendant_shard'&&!RECIPES.some(r=>r.inp[id])&&!HOUSE.some(h=>h.inp[id]))})"""))
    check(R,'every recipe uses and makes real items',not st['recipes'],st['recipes'])
    check(R,'Sunfruit is plantable within the level cap (Farming 55, was 65)',st['sun']==55 and not st['sunHidden'],st)
    check(R,'farming has seeds at 1, 12, 25, 33, 40, 47 and 55',st['seeds']==[1,12,25,33,40,47,55],st['seeds'])
    check(R,'every rare find is used in a recipe or a house stage',not st['rareUsed'],st['rareUsed'])
    # 2. unlock gaps: every skill has unlocks every 11 levels or less up to 60, and a level-60 reward
    gaps=json.loads(await ev(pg,"""JSON.stringify(Object.keys(SKILLS).map(k=>{const ls=[...new Set([...unlockList(k).matchAll(/class="lv">(?:✓ )?(\\d+)/g)].map(m=>+m[1]).filter(l=>l<=60))].sort((a,b)=>a-b);
      let g=0;for(let i=1;i<ls.length;i++)g=Math.max(g,ls[i]-ls[i-1]);return [k,g,ls.includes(60),ls.filter(l=>l>=50).length,/cape/.test(unlockList(k))]}))"""))
    bad=[x for x in gaps if x[1]>11 or not x[2] or not x[4]]
    check(R,'all 24 skills: no gap over 11 levels between unlocks, and a cape at 60',len(gaps)==24 and not bad,bad or gaps)
    nc=[x for x in gaps if x[0] not in ('attack','strength','defence','ranged','magic','vitality','faith','summoning','assassination') and x[3]<2]
    check(R,'every gathering and production skill has at least two unlocks from 50 to 60',not nc,nc)
    # 3. rare finds
    r=json.loads(await ev(pg,"""(()=>{const o=Math.random;Math.random=()=>0;const out=[];for(const L of [10,20,40,60]){S.sx.mining=XPT[L];out.push(rareRoll('mining'))}Math.random=()=>0.99;out.push(rareRoll('mining'));Math.random=o;return JSON.stringify({out,inv:S.inv.ascendant_shard||0})})()"""))
    check(R,'mining rare finds: none at 10, geode at 20, star iron at 40, Ascendant shard at 60, none on a bad roll',r['out']==[None,'geode','star_iron','ascendant_shard',None] and r['inv']>=1,r)
    h=json.loads(await ev(pg,"""(()=>{S.sx.farming=XPT[30];S.tools.trowel=Object.keys(ITEMS).find(k=>ITEMS[k].tool==='trowel');S.farm[0]={s:'potato_seed',t:0};const n=S.inv.honeycomb||0,o=Math.random;Math.random=()=>0;harvest(0);Math.random=o;return JSON.stringify([n,S.inv.honeycomb||0,S.farm[0]])})()"""))
    check(R,'harvesting can turn up honeycomb (Farming 18+)',h[1]==h[0]+1 and h[2] is None,h)
    # 4. enhancement past +5 needs master materials and Ascendant shards
    await ev(pg,"""(()=>{S.inv={};const id=imake('mithril_sword',{e:5,r:2});S.inv[id]=1;S.cx.warrior=XPT[60];equip(id);S.gold=2e5;S.sx.smithing=XPT[40];openPanel('enhance')})()""")
    await until(pg,"!!document.querySelector('#pc [data-act=enh]')",5000)
    c=json.loads(await ev(pg,"JSON.stringify(Object.assign(enhCost(S.eq.weapon),{dis:document.querySelector('#pc [data-act=enh]').disabled,txt:$('#pc').innerText.includes('Tempered ingot')}))"))
    check(R,'+6 needs a Tempered ingot, an Ascendant shard, gold and Smithing 50',c['bar']=='tempered_ingot' and c['shard']==1 and c['sk']=='smithing' and c['txt'],c)
    check(R,'without Smithing 50 the Enhance button is disabled',c['dis'],c)
    await ev(pg,"S.sx.smithing=XPT[50];S.inv.tempered_ingot=3;S.inv.ascendant_shard=3;refreshPanel()");await pg.wait_for_timeout(300)
    g0=await ev(pg,"S.gold");await ev(pg,"document.querySelector('#pc [data-act=enh]').click()");await pg.wait_for_timeout(300)
    e=json.loads(await ev(pg,"JSON.stringify({e:iinfo(S.eq.weapon).e,ti:S.inv.tempered_ingot,sh:S.inv.ascendant_shard,g:S.gold})"))
    check(R,'enhancing to +6 uses the ingot, a shard and gold',e['e']==6 and e['ti']==2 and e['sh']==2 and e['g']<g0,e)
    check(R,'enhancement stops at +10',await ev(pg,"(()=>{const id=imake('mithril_sword',{e:10});return iinfo(id).e===10&&!/data-act=\"enh\" data-id=\"'+id/.test('')})()") and await ev(pg,"iinfo(imake('mithril_sword',{e:12})).e===10"))
    rr=json.loads(await ev(pg,"(()=>{const a=rarOf(S.eq.weapon),c=refCost(S.eq.weapon);document.querySelector('#pc [data-act=refo]').click();return JSON.stringify({a,b:rarOf(S.eq.weapon),c,sh:S.inv.ascendant_shard,e:iinfo(S.eq.weapon).e})})()"))
    check(R,'reforging raises quality one step and keeps the enhancement',rr['b']==rr['a']+1 and rr['sh']==2-rr['c']['shard'] and rr['e']==6,rr)
    check(R,'reforging stops at Legendary (Mythic only drops from bosses)',await ev(pg,"refCost(imake('mithril_sword',{r:5}))===null"))
    # 5. elixirs and feasts
    d=json.loads(await ev(pg,"""(()=>{S.bf={};const d0=dmgMul(null),h0=maxHP();S.inv.fury_elixir=1;S.inv.bastion_elixir=1;useItem('fury_elixir');useItem('bastion_elixir');
      return JSON.stringify({dr:dmgMul(null)/d0,hr:maxHP()/h0,fury:Math.round(bfLeft('fury')),gone:!S.inv.fury_elixir})})()"""))
    check(R,'Elixir of fury: +10% damage for 15 minutes',abs(d['dr']-1.1)<.001 and 890<=d['fury']<=900 and d['gone'],d)
    check(R,'Elixir of the bastion: +12% health',abs(d['hr']-1.12)<.01,d)
    f=json.loads(await ev(pg,"""(()=>{S.bf={};P.hp=maxHP();S.inv.abyssal_feast=1;const d0=dmgMul(null);useItem('abyssal_feast');return JSON.stringify({ate:!S.inv.abyssal_feast,fed:Math.round(bfLeft('fed')/60),v:S.bf.fedv,dr:dmgMul(null)/d0,tip:/shared with party/.test(itemDesc('abyssal_feast'))})})()"""))
    check(R,'a feast can be eaten at full health: Well fed (+8%) for 20 minutes',f['ate'] and f['fed']==20 and f['v']==2 and abs(f['dr']-1.08)<.001 and f['tip'],f)
    check(R,'long buffs show in the buff bar with minutes left',await until(pg,"/🍖/.test($('#buffs').innerText)&&/\\d+m/.test($('#buffs').innerText)",4000),await ev(pg,"$('#buffs').innerText"))
    await ev(pg,"S.house=8;S.bf={};S.inv.hearth_feast=1;useItem('hearth_feast')")
    check(R,'the Feast hall doubles feast time',round(await ev(pg,"bfLeft('fed')/60"))==20)
    # 6. skill capes
    await ev(pg,"S.house=0;S.sx.mining=XPT[60];S.gold=30000;openPanel('skill','mining')")
    await until(pg,"!!document.querySelector('#pc [data-act=cape]')",5000)
    cp=json.loads(await ev(pg,"(()=>{document.querySelector('#pc [data-act=cape]').click();return JSON.stringify({g:S.gold,has:!!S.capes.mining,on:S.cape,p:capeP('rare','mining'),p2:capeP('rare','fishing')})})()"))
    check(R,'Mining 60 buys the Mining cape for 20,000 gold and wears it',cp['g']==10000 and cp['has'] and cp['on']=='mining',cp)
    check(R,'the Mining cape gives +50% rare finds in Mining only',cp['p']==.5 and cp['p2']==0,cp)
    await ev(pg,"openPanel('skill','attack')");await pg.wait_for_timeout(300)
    check(R,'below 60 there is no buy button',not await ev(pg,"!!document.querySelector('#pc [data-act=cape]')"))
    a=json.loads(await ev(pg,"(()=>{S.bf={};S.sx.attack=XPT[60];S.gold=25000;refreshPanel();const d0=dmgMul(null);document.querySelector('#pc [data-act=cape]').click();return JSON.stringify({dr:dmgMul(null)/d0,on:S.cape,both:Object.keys(S.capes).length})})()"))
    check(R,'one cape worn at a time; the Attack cape adds 3% damage',a['on']=='attack' and a['both']==2 and abs(a['dr']-1.03)<.001,a)
    # 7. bank expansion and the Vault
    await ev(pg,"S.gold=6000;S.bankX=0;openPanel('bank')");await until(pg,"!!document.querySelector('#pc [data-act=bankx]')",5000)
    bx=json.loads(await ev(pg,"(()=>{const s0=bankSlots();document.querySelector('#pc [data-act=bankx]').click();return JSON.stringify({s0,s1:bankSlots(),g:S.gold,x:S.bankX,dis:document.querySelector('#pc [data-act=bankx]').disabled})})()"))
    check(R,'a bank expansion costs 5,000 gold and adds 20 slots; the next costs more',bx['s0']==120 and bx['s1']==140 and bx['g']==1000 and bx['x']==1 and bx['dis'],bx)
    check(R,'the Vault (house stage 7) adds 40 bank slots',await ev(pg,"(()=>{S.house=7;const n=bankSlots();S.house=0;return n===180})()"))
    # 8. house stages 6-8 cost gold as well as materials
    hs=json.loads(await ev(pg,"""(()=>{S.house=5;S.sx.construction=XPT[60];S.tools.saw=Object.keys(ITEMS).find(k=>ITEMS[k].tool==='saw');Object.assign(S.inv,{frostpine_plank:8,heartwood:3,nails:40});S.gold=4999;const a=canBuild();S.gold=5000;const b=canBuild();build();return JSON.stringify({a,b,h:S.house,g:S.gold,n:HOUSE.length})})()"""))
    check(R,'the Workshop needs 5,000 gold and the materials',not hs['a'] and hs['b'] and hs['h']==6 and hs['g']==0 and hs['n']==8,hs)
    check(R,'the Workshop adds 5% production experience',await ev(pg,"(()=>{const a=S.sx.cooking;addXP('s','cooking',1000,1);const d1=S.sx.cooking-a;S.house=5;const b=S.sx.cooking;addXP('s','cooking',1000,1);const d2=S.sx.cooking-b;return Math.abs(d1/d2-1.05)<.001})()"))
    # 9. crafting a new recipe; production capes can add an extra item
    cr=json.loads(await ev(pg,"""(()=>{S.sx.smithing=XPT[60];S.tools.hammer=Object.keys(ITEMS).find(k=>ITEMS[k].tool==='hammer');Object.assign(S.inv,{star_iron:4,mithril_bar:2,adamant_bar:2,tempered_ingot:0});S.capes.smithing=1;S.cape='smithing';
      const o=Math.random;Math.random=()=>0;craft('tempered_ingot',1);Math.random=o;return JSON.stringify({ti:S.inv.tempered_ingot,si:S.inv.star_iron})})()"""))
    await pg.wait_for_timeout(1500)
    cr2=json.loads(await ev(pg,"JSON.stringify({ti:S.inv.tempered_ingot||0,si:S.inv.star_iron})"))
    check(R,'Smithing 50 makes a Tempered ingot; the Smithing cape can make an extra one',cr2['si']==2 and cr2['ti']==2,[cr,cr2])
    # 10. an old (v12) save loads as v13 with the new fields
    await ev(pg,"save()");sv=await ev(pg,"(()=>{const o=JSON.parse(JSON.stringify(S));o.v=12;delete o.capes;delete o.cape;delete o.bankX;delete o.bf;return JSON.stringify(o)})()")
    await pg.evaluate("s=>{localStorage.setItem('emberfall-save-v1',s)}",sv);await pg.reload();await pg.wait_for_timeout(1200)
    await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await until(pg,"typeof S!=='undefined'&&!!S&&state==='play'",30000)
    mg=json.loads(await ev(pg,"JSON.stringify({v:S.v,capes:S.capes,bx:S.bankX,bf:S.bf,g:S.gold,lv:skLvl('mining')})"))
    check(R,'a v0.11.0 save loads as v13 with empty capes, bank expansions and buffs; nothing else changes',mg['v']>=13 and mg['capes']=={} and mg['bx']==0 and mg['bf']=={} and mg['lv']==60,mg)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
