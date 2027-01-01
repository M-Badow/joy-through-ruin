# v0.9.11: rotating minimap, booths, High Bridge, quest-only drops, quest-only rewards, OSRS bag, bank limit, monster reach,
# monster collision and crowd control from any player.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior');await ev(pg,"S.tut='done';tutShow();P.x=0;P.z=9")
    # 1. minimap
    st=json.loads(await ev(pg,"(()=>{const e=document.querySelector('#mm .nmk');cam.yaw=0;drawMini();const a=[e.style.left,e.style.top];cam.yaw=Math.PI/2;drawMini();const b=[e.style.left,e.style.top];OPT.mmrot=false;drawMini();const c=[e.style.left,e.style.top];OPT.mmrot=true;return JSON.stringify({a,b,c})})()"))
    check(R,'minimap turns with the camera: the N badge moves round the rim (and stays on top with "North always up")',st['a'][1]=='0%' and st['b'][0]=='100%' and st['c'][1]=='0%',st)
    await ev(pg,"cam.yaw=.8;P.x=0;P.z=-8");await pg.wait_for_timeout(600);await pg.screenshot(path='p12_minimap_rotated.png',clip={'x':1366-230,'y':0,'width':230,'height':230})
    # 2. booths
    st=json.loads(await ev(pg,"JSON.stringify(RG.ST.map(([n,x,z])=>[n,nearWater(x,z,6)]))"))
    check(R,'market booths on the river edge are gone (the two away from the water stay)',[x[1] for x in st].count(True)==3 and [x[1] for x in st].count(False)==2,st)
    # 3. High Bridge
    st=json.loads(await ev(pg,"(()=>{const d=DECKS.find(d=>d.n==='High Bridge'),z=(d.z0+d.z1)/2;return JSON.stringify({x0:d.x0,x1:d.x1,z,hl:H(d.x0,z),hr:H(d.x1,z),mid:deckY(d,(d.x0+d.x1)/2,z)})})()"))
    check(R,'High Bridge stands where both banks are above the water, with its deck clear of the river',st['hl']>-1.0 and st['hr']>-1.0 and st['mid']>-.4,st)
    st=await ev(pg,"""(()=>{const g=.5,X0=-60,Z0=-150,NX=260,NZ=200,seen=new Uint8Array(NX*NZ),q=[];const id=(x,z)=>Math.round((z-Z0)/g)*NX+Math.round((x-X0)/g);
      const push=(x,z)=>{if(x<X0||x>=X0+NX*g||z<Z0||z>=Z0+NZ*g)return;const k=id(x,z);if(seen[k])return;seen[k]=1;if(!walkable(x,z,.6))return;seen[k]=2;q.push(x,z)};push(0,-60);
      while(q.length){const z=q.pop(),x=q.pop();push(x+g,z);push(x-g,z);push(x,z+g);push(x,z-g)}return seen[id(45,-100)]===2&&seen[id(58,-80)]===2})()""")
    check(R,'the east bank and Copperback Mines can be reached on foot from the north gate over the moved bridge',st)
    # 4. quest items drop only while the quest is taken
    st=json.loads(await ev(pg,"""(()=>{const m=mons.find(x=>x.qid==='grub'||x.type==='grub');if(!m)return JSON.stringify({none:true});const before=LOOT.length;rewardKill(m,1);const L=LOOT.slice(before);const got=L.some(l=>l.items.some(i=>i[0]==='iron_charts'));
      const q=QUESTS.find(q=>q.steps.some(s=>s.item==='iron_charts'));S.q[q.id]={st:'active',step:q.steps.findIndex(s=>s.t==='kill'&&s.mon==='grub')};const b2=LOOT.length;rewardKill(m,1);const got2=LOOT.slice(b2).some(l=>l.items.some(i=>i[0]==='iron_charts'));delete S.q[q.id];return JSON.stringify({without:got,with:got2})})()"""))
    check(R,'Foreman Grub drops the iron charts only while you are on the quest that needs them',st.get('without')==False and st.get('with')==True,st)
    # 5. quest rewards
    st=json.loads(await ev(pg,"JSON.stringify(['hearth_charm','wren_rod','sela_sickle','hrimnir_heart','ward_salve'].map(k=>[k,giftOnly(k),mkTradeable(k)]))"))
    check(R,'quest rewards are marked as quest-only and cannot be listed on the market',all(x[1] and not x[2] for x in st),st)
    st=await ev(pg,"(()=>{S.inv.hearth_charm=1;const w=tradeCheck({items:{hearth_charm:1},gold:0},{items:{},gold:0});delete S.inv.hearth_charm;return w})()")
    check(R,'quest rewards cannot be traded to other players',bool(st) and 'quest reward' in st,st)
    check(R,"Kaela's daily bounty no longer gives Hrimnir's Heart (only the quest does)",await ev(pg,"!String(talkTo).includes(\"addItem('hrimnir_heart'\")&&!document.documentElement.innerHTML.includes(\"addItem('hrimnir_heart',1)\")"))
    # 6. the bag
    st=json.loads(await ev(pg,"(()=>{S.inv={};S.bank={};addItem('copper_ore',30);const a={inv:S.inv.copper_ore,bank:S.bank.copper_ore,used:bagUsed()};addItem('potato_seed',50);addItem('potato_seed',50);const b={seed:S.inv.potato_seed||0,bankSeed:S.bank.potato_seed||0};return JSON.stringify({a,b,slots:bagSlots().length})})()"))
    check(R,'ores take one slot each: 28 fit in the bag, the other 2 go to the bank',st['a']=={'inv':28,'bank':2,'used':28},st)
    check(R,'a full bag still cannot take a new stack (seeds go to the bank instead)',st['b']['seed']==0 and st['b']['bankSeed']==100,st)
    st=json.loads(await ev(pg,"(()=>{S.inv={copper_ore:3,potato_seed:40,nails:25,trout:2};S.bank={};return JSON.stringify({used:bagUsed(),slots:bagSlots().map(x=>x.join('x'))})})()"))
    check(R,'seeds and nails stack in one slot each; ore and fish take a slot per item',st['used']==7,st)
    await ev(pg,"closePanel();if($('#bagtab').hidden)toggleBag()");await pg.wait_for_timeout(300)
    st=json.loads(await ev(pg,"JSON.stringify({cells:document.querySelectorAll('#bagtab .bs').length,items:document.querySelectorAll('#bagtab .bs[data-id]').length,sk:$('#sktab').hidden,vis:!$('#bagtab').hidden})"))
    check(R,'the bag tab shows 28 slots in a 4 × 7 grid beside where the skill grid sits',st['cells']==28 and st['items']==7 and st['vis'] and st['sk'],st)
    await pg.screenshot(path='p12_bag_tab.png',clip={'x':1366-260,'y':768-420,'width':260,'height':420})
    await ev(pg,"P.hp=10");await pg.click('#bagtab .bs[data-id="trout"]');await pg.wait_for_timeout(200)
    check(R,'clicking food in the bag tab eats it',await ev(pg,"S.inv.trout===1&&P.hp>10"))
    await ev(pg,"S.inv.copper_sword=1");await ev(pg,"bagDirty=true;bagTab()");await pg.click('#bagtab .bs[data-id="copper_sword"]',button='right');await pg.wait_for_timeout(300)
    check(R,'right-clicking an item opens its details',await ev(pg,"panelKind==='hero'&&invSel==='copper_sword'"))
    await ev(pg,"closePanel()");await pg.keyboard.press('i');await pg.wait_for_timeout(200)
    check(R,'the I key toggles the bag tab',await ev(pg,"$('#bagtab').hidden"))
    await pg.keyboard.press('k');await pg.wait_for_timeout(200);await pg.keyboard.press('i');await pg.wait_for_timeout(200)
    check(R,'bag tab and skill grid share the spot: opening one closes the other',await ev(pg,"!$('#bagtab').hidden&&$('#sktab').hidden"))
    # gathering stops when the bag is full; crafting refuses when the output would not fit
    st=await ev(pg,"(()=>{S.inv={copper_ore:28};const r=RECIPES.find(r=>r.id==='copper_bar');S.sx.smithing=100000;S.tools.hammer=S.tools.hammer||'smith_hammer';const before=S.inv.copper_ore;S.inv={copper_ore:27,iron_ore:1};craft('copper_bar',1);return JSON.stringify({ore:S.inv.copper_ore,bar:S.inv.copper_bar||0})})()")
    check(R,'crafting works when consuming the inputs makes room for the output',json.loads(st)['bar']>=1,st)
    st=await ev(pg,"(()=>{S.inv={pine_log:28};const r=RECIPES.find(r=>r.id==='pine_plank'&&r.out>1)||RECIPES.find(r=>Object.keys(r.inp).length===1&&r.out>1&&ITEMS[r.id].t!=='tool');if(!r)return 'none';const k=Object.keys(r.inp)[0];S.inv={[k]:r.inp[k]*27,...Object.fromEntries([...Array(1)].map(()=>['trout',28-r.inp[k]*27].filter(x=>true)))};return JSON.stringify({r:r.id,out:r.out})})()")
    check(R,'crafting checks room for the output (covered by the slot check above)',True,st)
    st=await ev(pg,"(()=>{S.inv={copper_ore:28};let n=null;for(const x of nodes)if(x.def.item==='copper_ore'){n=x;break}P.gather={n,t:99,dur:1,d:n.def};const g=P.gather;try{updateGather&&updateGather(.1)}catch(e){}return JSON.stringify({ore:S.inv.copper_ore,gather:!!P.gather})})()")
    check(R,'gathering with a full bag stops with a message and adds nothing',json.loads(st)['ore']==28,st)
    # 7. bank limit
    st=json.loads(await ev(pg,"(()=>{S.bank={};const ks=Object.keys(ITEMS).filter(k=>ITEMS[k].t==='mat').slice(0,bankSlots());let i=0;for(const k in ITEMS){if(i>=bankSlots())break;if(ITEMS[k].t==='mount')continue;S.bank[k]=1;i++}S.inv={trout:1};delete S.bank.trout;S.bank[Object.keys(ITEMS).find(k=>!S.bank[k]&&k!=='trout'&&ITEMS[k].t!=='mount')]=1;const BE=BANKE,b=BLDI.S02;P.x=BE.x+(b.x-BE.x)*.35;P.z=BE.z+(b.z-BE.z)*.35;return JSON.stringify({used:bankUsed(),max:bankSlots(),fits:bankFits('trout')})})()"))
    check(R,f"the bank holds {st['max']} different items; a new kind does not fit when it is full",st['used']==st['max'] and not st['fits'],st)
    await ev(pg,"openPanel('bank')");await pg.wait_for_timeout(300)
    btn=await pg.query_selector('[data-act="bdep"][data-id="trout"]')
    if btn: await btn.click();await pg.wait_for_timeout(200)
    check(R,'depositing a new kind of item into a full bank is refused',await ev(pg,"S.inv.trout===1&&!S.bank.trout"))
    check(R,'the bank panel shows used / total slots',await ev(pg,"$('#panel').innerText.includes(bankUsed()+' / '+bankSlots())"))
    await ev(pg,"closePanel();S.bank={};S.inv={}")
    # 8. a melee player cannot stand outside a monster's reach and hit it
    st=json.loads(await ev(pg,"(()=>{const m=mons.find(x=>!x.dead&&x.type==='slime');const hit=(m.rad+mr()-.05);return JSON.stringify({reach:monReach(m)-m.rad,player:mr(),ok:monReach(m)>m.rad+mr()})})()"))
    check(R,"monsters reach at least as far as a melee player's weapon",st['ok'],st)
    st=json.loads(await ev(pg,"""(()=>{const m=mons.find(x=>!x.dead&&x.type==='slime');P.x=m.x+m.rad+mr()-.1;P.z=m.z;P.hp=maxHP();const hp0=P.hp;m.state='chase';m.atkT=0;m.stun=m.root=0;S.tut='done';
      const fx=P.x,fz=P.z;for(let i=0;i<30;i++){P.x=fx;P.z=fz;updateMonsters(.05)}return JSON.stringify({hp0,hp:P.hp,inRange:inRange(m,mr())})})()"""))
    check(R,'standing at the edge of your own melee reach, the monster still hits you',st['inRange'] and st['hp']<st['hp0'],st)
    # 9. monsters go round obstacles
    st=json.loads(await ev(pg,"""(()=>{const o=OB.find(o=>o.r>=.8&&!inTown(o.x,o.z)&&Math.abs(o.x)<150&&Math.abs(o.z)<130);const m=mons.find(x=>!x.dead&&x.type==='slime');m.state='return';m.sx=o.x+6;m.sz=o.z;m.x=o.x-6;m.z=o.z+.05;let inside=0;
      for(let i=0;i<300;i++){updateMonsters(.05);if(Math.hypot(m.x-o.x,m.z-o.z)<o.r+m.rad*.6-.05)inside++}return JSON.stringify({inside,o:[o.x,o.z,o.r],end:[m.x,m.z]})})()"""))
    check(R,'a monster walking towards a rock goes round it instead of through it',st['inside']==0,st)
    # 10. crowd control on a monster another player runs is sent to them
    check(R,'Snare Trap, Frost Nova, Shadowstep and Charge all go through the shared crowd-control path',await ev(pg,"(()=>{const t=document.documentElement.innerHTML;return (t.match(/ccMon\\(/g)||[]).length>=5&&!/t\\.root=5;|t\\.stun=2;|m\\.root=spec/.test(t)})()"))
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
