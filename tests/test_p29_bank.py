# v0.11.2 Phase 5: bank tabs with names, placeholders, filters, sorting, 1/5/10/X/All, deposit equipment, equipment
# presets, item comparisons, and the reward inbox when playing without an account (rewards that fit neither bag nor bank).
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior')
    ok=await ev(pg,"(()=>{const e=BANKE,b=BLDI.S02;P.x=e.x+(b.x-e.x)*.4;P.z=e.z+(b.z-e.z)*.4;S.inv={};S.bank={};S.bph={};S.btab={};S.btabs=[{n:'Main'}];BT=-1;return nearBank()})()")
    check(R,'standing at the bank chest',ok)
    async def act(sel):
      await ev(pg,"document.querySelector("+json.dumps('#pc '+sel)+").click()");await pg.wait_for_timeout(150)
    await ev(pg,"openPanel('bank')");await until(pg,"!!document.querySelector('#pc [data-act=btadd]')",5000)
    # 1. tabs and names
    await act("[data-act=btadd]")
    await ev(pg,"$('#btname').value='Ores'");await act("[data-act=btren]")
    t=json.loads(await ev(pg,"JSON.stringify({tabs:S.btabs.map(x=>x.n),bt:BT})"))
    check(R,'a new bank tab can be added and renamed',t=={'tabs':['Main','Ores'],'bt':1},t)
    # 2. deposits go into the open tab; 1/5/10/All buttons
    await ev(pg,"S.inv={copper_ore:12};refreshPanel()");await pg.wait_for_timeout(200)
    btn=json.loads(await ev(pg,"JSON.stringify([...document.querySelectorAll('#pc [data-act=bdep][data-id=copper_ore]')].map(b=>b.textContent))"))
    check(R,'deposit buttons: 1, 5, 10 and All',btn==['1','5','10','All'],btn)
    await act("[data-act=bdep][data-id=copper_ore][data-n=\"5\"]")
    d=json.loads(await ev(pg,"JSON.stringify({bag:S.inv.copper_ore,bank:S.bank.copper_ore,tab:S.btab.copper_ore})"))
    check(R,'deposit 5 puts them in the open Ores tab',d=={'bag':7,'bank':5,'tab':1},d)
    await act("[data-act=bdep][data-id=copper_ore]:last-of-type")
    check(R,'deposit All moves the rest',await ev(pg,"!S.inv.copper_ore&&S.bank.copper_ore===12"))
    # 3. tab views
    await ev(pg,"S.inv={iron_ore:4};BT=0;refreshPanel()");await pg.wait_for_timeout(200);await act("[data-act=bdep][data-id=iron_ore][data-n=\"4\"]")
    v=json.loads(await ev(pg,"(()=>{const ids=()=>[...document.querySelectorAll('#pc [data-act=bwd]')].map(b=>b.dataset.id).filter((x,i,a)=>a.indexOf(x)===i);BT=0;refreshPanel();const a=ids();BT=1;refreshPanel();const b=ids();BT=-1;refreshPanel();const c=ids();return JSON.stringify({main:a,ores:b,all:c,cnt:$('#pc .btabs').innerText})})()"))
    check(R,'each tab shows only its own items; All shows everything',v['main']==['iron_ore'] and v['ores']==['copper_ore'] and sorted(v['all'])==['copper_ore','iron_ore'],v)
    await ev(pg,"(()=>{const s=document.querySelector('#pc select.btmv[data-id=copper_ore]');s.value='0';s.onchange()})()");await pg.wait_for_timeout(200)
    check(R,'an item can be moved to another tab',await ev(pg,"!('copper_ore' in S.btab)"))
    # 4. withdraw X
    await ev(pg,"(()=>{const x=$('#bxn');x.value='3';x.onchange()})()");await pg.wait_for_timeout(200)
    await act("[data-act=bwd][data-id=copper_ore][data-n=\"3\"]")
    check(R,'withdraw X (3) takes exactly 3',await ev(pg,"S.inv.copper_ore===3&&S.bank.copper_ore===9&&BXN===3"),await ev(pg,"[S.inv.copper_ore,S.bank.copper_ore,BXN]"))
    # 5. placeholders
    await act("[data-act=bphtog]");await act("[data-act=bwd][data-id=iron_ore]:last-of-type")
    ph=json.loads(await ev(pg,"JSON.stringify({ph:!!S.bph.iron_ore,row:!!document.querySelector('#pc .bph [data-act=bphrel][data-id=iron_ore]'),used:bankUsed()})"))
    check(R,'taking the last one leaves a placeholder that uses no slot',ph=={'ph':True,'row':True,'used':1},ph)
    await act("[data-act=bdep][data-id=iron_ore][data-n=\"1\"]")
    check(R,'depositing again fills the placeholder in the same tab',await ev(pg,"!S.bph.iron_ore&&S.bank.iron_ore===1&&!S.btab.iron_ore"))
    await act("[data-act=bwd][data-id=iron_ore][data-n=\"1\"]");await act("[data-act=bphrel][data-id=iron_ore]")
    check(R,'a placeholder can be released',await ev(pg,"!S.bph.iron_ore"))
    # 6. filters, search and sorting
    await ev(pg,"S.bank.mithril_sword=1;S.bank.cooked_meat=4;refreshPanel()")
    f=json.loads(await ev(pg,"(()=>{BF='gear';const a=bankList();BF='food';const b=bankList();BF='all';BQ='ore';const c=bankList();BQ='';S.bsort='value';const d=bankList();S.bsort='qty';const e=bankList();S.bsort='name';return JSON.stringify({a,b,c,d,e})})()"))
    check(R,'filters by category',f['a']==['mithril_sword'] and f['b']==['cooked_meat'],f)
    check(R,'search narrows the bank',f['c']==['copper_ore'],f)
    check(R,'sorting by value and by amount',f['d'][0]=='mithril_sword' and f['e'][0]=='copper_ore',f)
    # 7. deposit worn equipment, presets
    pre=json.loads(await ev(pg,"""(()=>{S.cx.warrior=XPT[40];S.inv={};const w=imake('mithril_sword',{e:2}),h=imake('mithril_helm',{});S.inv[w]=1;S.inv[h]=1;equip(w);equip(h);
      openPanel('bank');$('#pnm').value='Tank';document.querySelector('#pc [data-act=pset][data-n="0"]').click();
      const k=S.cls+'|0';const saved={p:S.presets[k],n:S.presetN[k]};document.querySelector('#pc [data-act=bdepeq]').click();
      const after={eq:Object.values(S.eq).filter(Boolean).length,bank:S.bank[w]||0};document.querySelector('#pc [data-act=pload][data-n="0"]').click();
      return JSON.stringify({saved,after,w,h,eqw:S.eq.weapon===w,eqh:S.eq.head===h,bankw:S.bank[w]||0})})()"""))
    check(R,'a preset saves the worn gear under its name',pre['saved']['n']=='Tank' and pre['saved']['p'].get('weapon')==pre['w'],pre)
    check(R,'deposit worn equipment empties every slot into the bank',pre['after']=={'eq':0,'bank':1},pre)
    check(R,'equipping the preset at the bank takes the pieces out of the bank and puts them on',pre['eqw'] and pre['eqh'] and pre['bankw']==0,pre)
    # 8. comparisons
    c=json.loads(await ev(pg,"(()=>{const a=imake('mithril_sword',{e:5}),b=imake('copper_sword',{});return JSON.stringify({up:itemDesc(a),down:itemDesc(b),eq:itemDesc(S.eq.weapon),pa:gstat(a).pow,pw:gstat(S.eq.weapon).pow})})()"))
    check(R,'comparison shows the real difference with the equipped item (enhancement included)',f"+{c['pa']-c['pw']} power" in c['up'] and 'compared with your' in c['up'],c)
    check(R,'a worse item shows a loss; the worn one says equipped','−' in c['down'] and '(equipped)' in c['eq'],c)
    # 9. reward inbox without an account: bag and bank full
    ib=json.loads(await ev(pg,"""(()=>{S.ibxL=[];S.bankX=0;S.inv={};S.bank={};const ks=Object.keys(ITEMS).filter(k=>!['mount','quest','tool'].includes(ITEMS[k].t)&&!HIDE.has(k)&&k!=='iron_bar'&&k!=='copper_bar'&&!stacks(k)&&!freeSlot(k));
      for(let i=0;i<bankSlots();i++)S.bank[ks[i]]=1;for(let i=0;i<BAG;i++)S.inv[ks[bankSlots()+i]]=1;
      addItem('iron_bar',2,'Dungeon reward');addItem('copper_bar',1,true);return JSON.stringify({l:S.ibxL.map(e=>[e.src,e.items]),used:bankUsed(),cap:bankSlots(),bar:S.bank.iron_bar||0})})()"""))
    check(R,'rewards that fit neither bag nor bank go to the inbox, not over the bank limit',ib['l']==[['Dungeon reward',{'iron_bar':2}],['Quest reward',{'copper_bar':1}]] and ib['used']==ib['cap'] and ib['bar']==0,ib)
    check(R,'the bag button shows how many rewards wait',await until(pg,"!$('#ibxn').hidden&&$('#ibxn').textContent==='2'",4000))
    await ev(pg,"openPanel('inbox')");await until(pg,"!!document.querySelector('#pc [data-act=iclaim]')",4000)
    check(R,'claim is disabled while there is no room',await ev(pg,"document.querySelector('#pc [data-act=iclaim]').disabled"))
    await ev(pg,"for(const k of Object.keys(S.inv).slice(0,5))delete S.inv[k];refreshPanel()");await pg.wait_for_timeout(200)
    await act("[data-act=iclaimall]")
    cl=json.loads(await ev(pg,"JSON.stringify({l:S.ibxL.length,a:have('iron_bar'),b:have('copper_bar'),badge:$('#ibxn').hidden})"))
    check(R,'claiming moves the rewards into the bag and empties the inbox',cl=={'l':0,'a':2,'b':1,'badge':True},cl)
    # 10. dungeon chest: what does not fit is kept in the inbox instead of being left behind
    lp=json.loads(await ev(pg,"""(()=>{const ks=Object.keys(ITEMS).filter(k=>!['mount','quest','tool'].includes(ITEMS[k].t)&&!HIDE.has(k)&&!stacks(k)&&!freeSlot(k)&&!S.bank[k]&&k!=='iron_ore');S.inv={};for(let i=0;i<BAG;i++)S.inv[ks[i]]=1;
      const g=new THREE.Group();scene.add(g);const L={items:[['iron_ore',3]],gold:5,x:500,z:P.z,g,beam:{material:{dispose(){}}}};LOOT.push(L);lootPile(L);
      return JSON.stringify({l:S.ibxL.map(e=>[e.src,e.items]),gone:!LOOT.includes(L)})})()"""))
    check(R,'a dungeon chest that does not fit sends the rest to the inbox',lp=={'l':[['Dungeon reward',{'iron_ore':3}]],'gone':True},lp)
    # 11. old save (v13) loads as v14
    await ev(pg,"S.ibxL=[];save()");sv=await ev(pg,"(()=>{const o=JSON.parse(JSON.stringify(S));o.v=13;['btabs','btab','bph','ibxL','ovf','presetN'].forEach(k=>delete o[k]);return JSON.stringify(o)})()")
    await pg.evaluate("s=>{localStorage.setItem('emberfall-save-v1',s)}",sv);await pg.reload();await pg.wait_for_timeout(1200)
    await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn',force=True);await until(pg,"typeof S!=='undefined'&&!!S&&state==='play'",40000)
    mg=json.loads(await ev(pg,"JSON.stringify({v:S.v,t:S.btabs,ib:S.ibxL,ph:S.bph,pn:S.presetN})"))
    check(R,'a v0.11.1 save loads as v14 with one Main tab and an empty inbox',mg=={'v':14,'t':[{'n':'Main'}],'ib':[],'ph':{},'pn':{}},mg)
    check(R,'no page errors',not pg.errs,pg.errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
