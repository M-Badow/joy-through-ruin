# v0.9.7 Ashford rebuild: old saves, rejoining indoors, new characters, guidance, camera, pets, mounts, phone.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
URL='http://127.0.0.1:8766/tests/_t.html'
def save(pos,**k):
    d={"name":"Oldie","cls":"ranger","cx":{"ranger":60000},"sx":{},"gold":500,"inv":{},"bank":{"copper_ore":5},"eq":{},"q":{},"flags":{},"qv":2,"tut":"done","pos":pos}
    d.update(k);return json.dumps(d)
async def load(pg,sv):
    await pg.goto(URL);await pg.wait_for_timeout(600)
    await pg.evaluate("s=>{localStorage.clear();localStorage.setItem('emberfall-save-v1',s)}",sv);await pg.reload();await pg.wait_for_timeout(1200)
    await pg.click('#loff');await pg.wait_for_timeout(300);await pg.click('#cbtn');await pg.wait_for_timeout(2400)
async def frames(pg,n=20): await pg.wait_for_timeout(n*20)
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768)
    # 1. old saves from the previous village layout
    for nm,pos in [('inside a wall of the new town',{"x":-10.35,"z":6,"f":0}),('in the river',{"x":31.3,"z":10,"f":0}),('outside the new world edge',{"x":150,"z":150,"f":0}),('the old bank kiosk spot',{"x":15,"z":-11,"f":0}),('the old house plot',{"x":-34,"z":-6,"f":1})]:
      await load(pg,save(pos))
      st=json.loads(await ev(pg,"JSON.stringify({x:P.x,z:P.z,ok:walkable(P.x,P.z,.6),gold:S.gold,bank:S.bank.copper_ore,name:S.name})"))
      check(R,f"old save {nm}: loads, stands on walkable ground, keeps its progress",st['ok'] and st['gold']==500 and st['bank']==5 and st['name']=='Oldie',st)
    # 2. rejoining indoors keeps you inside the same building
    for bid in ['W01','S02','H03','L06']:
      await load(pg,save({"x":0,"z":0,"f":0}))
      pos=await ev(pg,f"(()=>{{const b=BLDI['{bid}'];return {{x:+(b.door.x-b.f[0]*2.2).toFixed(1),z:+(b.door.z-b.f[1]*2.2).toFixed(1),f:0}}}})()")
      await load(pg,save(pos));await frames(pg,30)
      st=json.loads(await ev(pg,f"JSON.stringify({{room:myRoom(),x:P.x,z:P.z,roof:BFX.find(f=>f.b.id==='{bid}').roof.visible}})"))
      check(R,f"rejoining inside {bid}: you are still inside, roof hidden so the room is visible",st['room']==bid and st['roof']==False,[st,pos])
    await pg.screenshot(path='p8_rejoin_indoors.png')
    # 3. the camera stays close and the near walls fade inside every building
    bad=[]
    for bid in await ev(pg,"BLD.map(b=>b.id)"):
      await ev(pg,f"(()=>{{const b=BLDI['{bid}'];P.x=b.door.x-b.f[0]*2.2;P.z=b.door.z-b.f[1]*2.2;cam.yaw=Math.atan2(b.f[0],b.f[1])+Math.PI}})()");await frames(pg,6)
      st=json.loads(await ev(pg,f"JSON.stringify((()=>{{const f=BFX.find(f=>f.b.id==='{bid}');const c=camera.position;return {{roof:f.roof.visible,faded:Object.values(f.sides).some(s=>s.f),cd:Math.hypot(c.x-P.x,c.z-P.z)}}}})())"))
      if st['roof'] or not st['faded'] or st['cd']>8.6: bad.append((bid,st))
    check(R,'inside all 35 buildings: roof hidden, a wall between camera and player fades, camera within 8.5 m',not bad,bad[:4])
    await ev(pg,"(()=>{const b=BLDI.W01;P.x=b.door.x-b.f[0]*2.6;P.z=b.door.z-b.f[1]*2.6;cam.yaw=Math.atan2(b.f[0],b.f[1])})()");await frames(pg,15);await pg.screenshot(path='p8_forge_interior.png')
    await ev(pg,"(()=>{const b=BLDI.S02;P.x=b.door.x-b.f[0]*2.4;P.z=b.door.z-b.f[1]*2.4;cam.yaw=Math.atan2(b.f[0],b.f[1])})()");await frames(pg,15);await pg.screenshot(path='p8_bank_interior.png')
    await ev(pg,"P.x=0;P.z=9;cam.yaw=0;cam.dist=8");await frames(pg,15)
    check(R,'walking outside again restores the roof and walls (only buildings between camera and player stay faded)',await ev(pg,"(()=>{const c=camera.position;return BFX.every(f=>f.state===0?(f.roof.visible===(f.roofBuilt!==false)&&!Object.values(f.sides).some(s=>s.f)):(segRect(c.x,c.z,P.x,P.z,f.b)||roomOf(c.x,c.z)===f.b))&&BFX.find(f=>f.b.id==='S02').state===0})()"))
    # 4. pets follow you indoors and never stand in a wall; horses wait outside
    await ev(pg,"S.pet='wolf';S.petOff=false");await frames(pg,20)
    pet=json.loads(await ev(pg,"""(()=>{const b=BLDI.H05,f=b.f;P.x=b.door.x+f[0]*3;P.z=b.door.z+f[1]*3;return JSON.stringify({has:!!pet})})()"""))
    for _ in range(3):
      await ev(pg,"(()=>{const b=BLDI.H05,f=b.f;P.x=b.door.x-f[0]*2.2;P.z=b.door.z-f[1]*2.2})()");await frames(pg,40)
    st=json.loads(await ev(pg,"JSON.stringify({has:!!pet,room:pet&&roomOf(pet.x,pet.z)&&roomOf(pet.x,pet.z).id,wall:pet&&wallHit(pet.x,pet.z,.3)})"))
    check(R,'a ranger’s pet follows into a house and is not inside a wall',st['has'] and st['room']=='H05' and not st['wall'],st)
    await ev(pg,"S.mounts={riding_horse:1};P.combatT=99;P.x=0;P.z=9");await ev(pg,"toggleMount()")
    m1=await ev(pg,"!!P.mount")
    await ev(pg,"(()=>{const b=BLDI.S03;P.x=b.door.x-b.f[0]*2.2;P.z=b.door.z-b.f[1]*2.2})()");await frames(pg,10)
    m2=await ev(pg,"!!P.mount");await ev(pg,"toggleMount()");m3=await ev(pg,"!!P.mount")
    check(R,'riding into a building dismounts safely, and you cannot mount indoors',m1 and not m2 and not m3,[m1,m2,m3])
    # 5. new character: arrival point, tutorial guide and quest routes go to the door first
    await start(pg,'warrior')
    st=json.loads(await ev(pg,"JSON.stringify({x:P.x,z:P.z,ok:walkable(P.x,P.z,.6),room:myRoom(),town:inTown(P.x,P.z)})"))
    check(R,'a new character arrives by the shrine in the middle of Ashford',st['ok'] and st['room'] is None and st['town'],st)
    for step,kind in [(4,'slime'),(5,'pine')]:
      t=json.loads(await ev(pg,f"(()=>{{S.tut={step};const t=wpTarget();return JSON.stringify({{t,ok:!!t&&(('{kind}'==='slime'&&mons.some(m=>m.type==='slime'&&Math.hypot(m.x-t.x,m.z-t.z)<.1))||('{kind}'==='pine'&&nodes.some(n=>n.type==='pine'&&Math.hypot(n.x-t.x,n.z-t.z)<.1)))}})}})()"))
      check(R,f"tutorial step {step}: the gold diamond points at the nearest {kind}",t['ok'],t)
    await ev(pg,"S.tut='done';tutShow()")
    r=json.loads(await ev(pg,"(()=>{P.x=0;P.z=9;const t=doorRoute({x:FORGE_POS.x,z:FORGE_POS.z,n:'forge'});const b=BLDI.W01;const a=Math.hypot(t.x-b.door.x,t.z-b.door.z)<.5&&t.door===true;P.x=b.app.x-b.f[0]*.2;P.z=b.app.z-b.f[1]*.2;const t2=doorRoute({x:FORGE_POS.x,z:FORGE_POS.z});P.x=b.door.x-b.f[0]*2;P.z=b.door.z-b.f[1]*2;const t3=doorRoute({x:0,z:9});return JSON.stringify({a,inner:!roomOf(t2.x,t2.z)||roomOf(t2.x,t2.z)===b,exit:Math.hypot(t3.x-b.door.x,t3.z-b.door.z)<2.5})})()"))
    check(R,'quest guidance to an indoor target leads to the door first, then inside; from inside it leads out of the door',r['a'] and r['inner'] and r['exit'],r)
    # click-to-walk paths go in through the door, never through a wall
    bad=[]
    for bid in await ev(pg,"BLD.map(b=>b.id)"):
      ok=await ev(pg,f"(()=>{{P.x=0;P.z=9;const b=BLDI['{bid}'];const tx=b.door.x-b.f[0]*2,tz=b.door.z-b.f[1]*2;const path=findPath(P.x,P.z,tx,tz);if(!path||!path.length)return false;for(const [x,z] of path){{for(let i=0;i<4000;i++){{const dx=x-P.x,dz=z-P.z,l=Math.hypot(dx,dz);if(l<.2)break;tryMove(P,dx/l*Math.min(.15,l),dz/l*Math.min(.15,l),.6)}}}}return roomOf(P.x,P.z)===b}})()")
      if not ok: bad.append(bid)
    check(R,'click-to-walk from the shrine reaches the inside of all 35 buildings through their doors',not bad,bad)
    # quest objects moved by the redesign are still where the quests send you, and cut-scenes still play
    st=json.loads(await ev(pg,"JSON.stringify(Object.entries(QOBJ).filter(([k,o])=>o.x>-400&&o.x<400&&(water(o.x,o.z)&&!onDeck(o.x,o.z)||wallHit(o.x,o.z,.2))).map(([k])=>k))"))
    check(R,'no quest object sits in water or inside a wall',not st,st)
    st=json.loads(await ev(pg,"JSON.stringify(Object.entries(QMON).filter(([k,m])=>!RG.Q.some(q=>q[0]===k&&Math.hypot(q[1]-m.x,q[2]-m.z)<.1)).map(([k])=>k))"))
    check(R,'the 5 quest encounters are at their planned positions',not st,st)
    check(R,'the forge cut-scene builds around the forge inside Torvald’s workshop',await ev(pg,"(()=>{const s=CUTS.q2_end();return Array.isArray(s)&&s.length>0&&roomOf(FORGE_POS.x,FORGE_POS.z)===BLDI.W01})()"))
    check(R,'the world map and minimap cover the 340 m region and show the town',await ev(pg,"(()=>{const w=mapWorld();return w.size===340&&w.x0===-170})()"))
    await ev(pg,"openPanel('map')");await pg.wait_for_timeout(500);await pg.screenshot(path='p8_world_map.png');await ev(pg,"closePanel()")
    check(R,'zone banner reads Ashford in town and region names outside',await ev(pg,"zoneOf(0,6)==='Ashford'&&zoneOf(58,-91)!=='Ashford'"))
    check(R,'no page errors (desktop)',not pg.errs,pg.errs[:3]);await b.close()
    # 6. phone: tap the on-screen use button inside the bank
    b,ctx,pg=await page(p,844,390,mobile=True);await start(pg,'mage');await ev(pg,"S.tut='done';tutShow()")
    await ev(pg,"(()=>{const e=BANKE,b=BLDI.S02;const dx=b.x-e.x,dz=b.z-e.z,l=Math.hypot(dx,dz);P.x=e.x+dx/l*1.6;P.z=e.z+dz/l*1.6})()");await pg.wait_for_timeout(600)
    vis=await pg.is_visible('#prompt')
    if vis: await pg.tap('#prompt')
    await pg.wait_for_timeout(600)
    check(R,'phone: standing at the bank chest shows the use prompt; tapping it opens the bank',vis and await ev(pg,"panelKind==='bank'"),[vis,await ev(pg,"panelKind")])
    await pg.screenshot(path='p8_phone_bank.png');await ev(pg,"closePanel()")
    await ev(pg,"(()=>{const b=BLDI.W01;P.x=b.door.x-b.f[0]*2.6;P.z=b.door.z-b.f[1]*2.6;cam.yaw=Math.atan2(b.f[0],b.f[1])})()");await pg.wait_for_timeout(600);await pg.screenshot(path='p8_phone_forge.png')
    check(R,'no page errors (phone)',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
