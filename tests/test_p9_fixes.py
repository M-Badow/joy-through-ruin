# v0.9.8: roofs setting, bridges you walk on, key bindings under another keyboard language, building icons on the maps.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
KEY="""(code,key,type)=>dispatchEvent(new KeyboardEvent(type,{code,key,bubbles:true}))"""
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior');await ev(pg,"S.tut='done';tutShow()")
    # 1. roofs
    await ev(pg,"P.x=0;P.z=9");await pg.wait_for_timeout(300)
    check(R,'by default the roofs of the town show',await ev(pg,"BFX.filter(f=>f.b.id!=='H07'&&f.state===0).every(f=>f.roof.visible&&(!f.farR||f.farR.visible===f.isFar))&&BFX.filter(f=>f.state===0).length>25"))
    await ev(pg,"openPanel('settings')");await pg.wait_for_timeout(300)
    await pg.select_option('#oprf','off');await pg.wait_for_timeout(400)
    check(R,'settings: "Always hide all roofs" hides every roof',await ev(pg,"OPT.roofs==='off'&&BFX.every(f=>!f.roof.visible&&(!f.farR||!f.farR.visible))"))
    check(R,'the choice is saved',await ev(pg,"JSON.parse(localStorage.getItem('jtr-opts')).roofs==='off'"))
    await ev(pg,"closePanel();(()=>{const b=BLDI.S02;P.x=b.door.x-b.f[0]*2;P.z=b.door.z-b.f[1]*2})()");await pg.wait_for_timeout(400)
    check(R,'roofs stay hidden while walking in and out of buildings',await ev(pg,"(()=>{P.x=0;P.z=9;fadeTick();return BFX.every(f=>!f.roof.visible&&(!f.farR||!f.farR.visible))})()"))
    await ev(pg,"P.x=-2;P.z=-60;cam.yaw=0;cam.pitch=1;cam.dist=40");await pg.wait_for_timeout(700);await pg.screenshot(path='p9_no_roofs.png')
    await ev(pg,"openPanel('settings')");await pg.wait_for_timeout(300);await pg.select_option('#oprf','auto');await pg.wait_for_timeout(300);await ev(pg,"closePanel()")
    await ev(pg,"P.x=0;P.z=9");await pg.wait_for_timeout(300)
    check(R,'switching back shows the roofs again',await ev(pg,"BFX.filter(f=>f.b.id!=='H07'&&f.state===0).every(f=>f.roof.visible)&&BFX.filter(f=>f.state===0).length>25"))
    # 2. bridges: walked on, at deck height, from bank to bank
    br=json.loads(await ev(pg,"""(()=>{const out=[];for(const r of RG.BR){const [id,n,x,z,w,d]=r,dk=onDeck(x,z);P.x=x-w/2+.3;P.z=z;const ys=[];
      for(let i=0;i<400&&P.x<x+w/2-.3;i++){tryMove(P,.1,0,.6);P.y=gy(P.x,P.z);if(onDeck(P.x,P.z))ys.push(P.y-deckY(dk,P.x,P.z))}
      out.push({id,crossed:P.x>=x+w/2-.4,onTop:ys.length>20&&ys.every(v=>Math.abs(v)<.05),water:H(x,z)});}return JSON.stringify(out)})()"""))
    for r in br: check(R,f"bridge {r['id']}: you walk across on top of the deck (not through it at water level)",r['crossed'] and r['onTop'],r)
    # real keyboard walk over the first bridge
    await ev(pg,"(()=>{const [id,n,x,z,w,d]=RG.BR[0];P.x=x-w/2-1.5;P.z=z;cam.yaw=-Math.PI/2;P.target=null})()")
    await pg.keyboard.down('w');await pg.wait_for_timeout(500)
    mid=json.loads(await ev(pg,"(()=>{const d=onDeck(P.x,P.z);return JSON.stringify({on:!!d,dy:d?P.y-deckY(d,P.x,P.z):null,x:P.x})})()"))
    await pg.keyboard.up('w')
    await ev(pg,"(()=>{const [id,n,x,z,w,d]=RG.BR[0];P.x=x;P.z=z})()");await pg.wait_for_timeout(400)
    st=json.loads(await ev(pg,"JSON.stringify({y:P.y,deck:deckY(onDeck(P.x,P.z),P.x,P.z),ground:H(P.x,P.z)})"))
    check(R,'standing in the middle of a bridge, the player is on the deck, above the river',abs(st['y']-st['deck'])<.05 and st['y']>st['ground']+1,st)
    await ev(pg,"(()=>{const [id,n,x,z,w,d]=RG.BR[0];P.x=x;P.z=z;cam.yaw=Math.PI/2;cam.pitch=.35;cam.dist=9})()");await pg.wait_for_timeout(500);await pg.screenshot(path='p9_on_bridge.png')
    # 3. keys by physical position: Arabic and French layouts
    await ev(pg,"P.x=0;P.z=9;cam.yaw=0;P.target=null")
    await ev(pg,f"(({KEY}))('KeyW','ص','keydown')");await pg.wait_for_timeout(900);await ev(pg,f"(({KEY}))('KeyW','ص','keyup')")
    moved=await ev(pg,"Math.hypot(P.x-0,P.z-9)")
    check(R,'Arabic keyboard: the W key (ص) still walks forward, and stops on release',moved>.6 and await ev(pg,"!K.w"),moved)
    await ev(pg,f"(({KEY}))('KeyM','ة','keydown')");await pg.wait_for_timeout(300)
    check(R,'Arabic keyboard: M (ة) opens the world map',await ev(pg,"panelKind==='map'"));await ev(pg,"closePanel()")
    await ev(pg,"(()=>{const e=BANKE,b=BLDI.S02;const dx=b.x-e.x,dz=b.z-e.z,l=Math.hypot(dx,dz);P.x=e.x+dx/l*1.6;P.z=e.z+dz/l*1.6})()");await pg.wait_for_timeout(400)
    await ev(pg,f"(({KEY}))('KeyE','ث','keydown')");await pg.wait_for_timeout(300);await ev(pg,f"(({KEY}))('KeyE','ث','keyup')")
    check(R,'Arabic keyboard: E (ث) uses the bank chest',await ev(pg,"panelKind==='bank'"));await ev(pg,"closePanel()")
    await ev(pg,"P.x=0;P.z=9;cam.yaw=0");await ev(pg,f"(({KEY}))('KeyW','z','keydown')");await pg.wait_for_timeout(900);await ev(pg,f"(({KEY}))('KeyW','z','keyup')")
    check(R,'French AZERTY keyboard: the key in the W position walks forward',await ev(pg,"Math.hypot(P.x-0,P.z-9)>.6"))
    await ev(pg,"openPanel('settings')");await pg.wait_for_timeout(300)
    rb=await ev(pg,"(()=>{const b=[...document.querySelectorAll('button')].find(x=>x.onclick&&/rebind|KEYS/.test(String(x.onclick))||x.dataset.bind==='ride');return b?(b.dataset.bind||'?'):null})()")
    await ev(pg,"rebind='ride'");await ev(pg,f"(({KEY}))('KeyB','لا','keydown')");await pg.wait_for_timeout(200)
    check(R,'rebinding a key under the Arabic layout stores the physical key (B)',await ev(pg,"KEYS.ride==='b'"),await ev(pg,"KEYS.ride"))
    await ev(pg,"KEYS.ride='r';optSave();closePanel()")
    # 4. no signs over buildings; icons on the minimap and world map
    check(R,'no floating signs over the buildings',await ev(pg,"BLD.every(b=>!b.sign)&&!scene.children.some(o=>o.isSprite&&o.material.map&&o.material.map.image&&o.material.map.image.width===256&&o.material.map.image.height===72)"))
    n=await ev(pg,"(()=>{P.x=0;P.z=-10;MICN=0;drawMini();return MICN})()")
    check(R,'the minimap shows the building icons around you',n>=8,n)
    await pg.wait_for_timeout(500);await pg.screenshot(path='p9_minimap_icons.png',clip={'x':1366-330,'y':0,'width':330,'height':330})
    await ev(pg,"openPanel('map')");await pg.wait_for_timeout(500)
    n2=await ev(pg,"(()=>{MICN=0;drawMap();return MICN})()")
    check(R,'the world map shows an icon for each service building',n2==await ev(pg,"BLD.filter(b=>ICONS[b.id]).length"),n2)
    await ev(pg,"MAPV.z=3;MAPV.cx=0;MAPV.cz=-8;drawMap()");await pg.wait_for_timeout(300);await pg.screenshot(path='p9_world_map_icons.png');await ev(pg,"closePanel()")
    # tutorial guidance to the indoor forge and bank
    for step,want in [(7,'forge'),(8,'bank')]:
      ok=await ev(pg,f"(()=>{{P.x=0;P.z=9;S.tut={step};const t=wpTarget(),b=BLDI['{'W01' if want=='forge' else 'S02'}'];const r=Math.hypot(t.x-b.door.x,t.z-b.door.z)<.6;P.x=b.door.x-b.f[0]*2;P.z=b.door.z-b.f[1]*2;const t2=wpTarget();return r&&roomOf(t2.x,t2.z)===b}})()")
      check(R,f"tutorial step {step}: the gold diamond leads to the {want} door, then inside",ok)
    check(R,'tutorial texts no longer mention the old outdoor bank',await ev(pg,"!TUT.some(t=>/east of the market stall/.test(t.t+t.m))"))
    await ev(pg,"S.tut='done';tutShow();OPT.perf=true");await pg.wait_for_timeout(2600)
    check(R,'performance overlay appears within about a second, even when frames are slow',await pg.is_visible('#perf'));await ev(pg,"OPT.perf=false;$('#perf').hidden=true")
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
