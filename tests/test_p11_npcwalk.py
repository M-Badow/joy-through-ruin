# v0.9.10: NPCs walk a round of waypoints instead of standing still.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import *
R=[]
async def main():
  build();serve()
  async with async_playwright() as p:
    b,ctx,pg=await page(p,1366,768);await start(pg,'warrior');await ev(pg,"S.tut='done';tutShow();P.x=60;P.z=-45")
    await pg.wait_for_timeout(800)
    rt=json.loads(await ev(pg,"JSON.stringify(Object.fromEntries(Object.entries(npcs).map(([k,e])=>[k,e.route?e.route.map(p=>p.map(v=>+v.toFixed(1))):null])))"))
    for k in ['maren','ilsa','aldous','sela','wren','torvald']:
      check(R,f"{k} has a walking round of 3+ stops",rt.get(k) and len(rt[k])>=3,rt.get(k))
    # every leg is a straight walk on free ground, in the same room (indoors) or outdoors, never through water or a door
    bad=json.loads(await ev(pg,"""(()=>{const bad=[];for(const id in npcs){const e=npcs[id],R=e.route;if(!R)continue;const room=roomOf(e.home.x,e.home.z);
      for(let i=0;i<R.length;i++){const[a,b]=[R[i],R[(i+1)%R.length]];const n=Math.ceil(Math.hypot(b[0]-a[0],b[1]-a[1])/.25);for(let j=0;j<=n;j++){const x=a[0]+(b[0]-a[0])*j/n,z=a[1]+(b[1]-a[1])*j/n;
       if(!freeAt(x,z)||roomOf(x,z)!==room||water(x,z)){bad.push([id,i,+x.toFixed(1),+z.toFixed(1)]);break}}}}return JSON.stringify(bad)})()"""))
    check(R,'every leg of every round is on free ground: no walls, furniture, water, or leaving the room',not bad,bad[:6])
    # they actually move while the player is away
    p0=json.loads(await ev(pg,"JSON.stringify(Object.fromEntries(['maren','ilsa','torvald','wren','aldous'].map(k=>[k,[npcs[k].x,npcs[k].z]])))"))
    t0=await ev(pg,'T');await until(pg,f'T>{t0}+14',120000)   # 14 seconds of game time (the clock runs slower on a busy machine)
    p1=json.loads(await ev(pg,"JSON.stringify(Object.fromEntries(['maren','ilsa','torvald','wren','aldous'].map(k=>[k,[npcs[k].x,npcs[k].z]])))"))
    moved={k:round(((p1[k][0]-p0[k][0])**2+(p1[k][1]-p0[k][1])**2)**.5,2) for k in p0}
    check(R,'NPCs walk around over time (14 s)',sum(1 for v in moved.values() if v>.5)>=4,moved)
    st=json.loads(await ev(pg,"JSON.stringify(['torvald','pell'].map(k=>[k,npcs[k].bld,roomOf(npcs[k].x,npcs[k].z)&&roomOf(npcs[k].x,npcs[k].z).id]))"))
    check(R,'Torvald and Pell stay inside their own buildings',all(a[1]==a[2] for a in st),st)
    f0=await ev(pg,"npcs.pell.g.rotation.y");t0=await ev(pg,'T');await until(pg,f'T>{t0}+12',120000);f1=await ev(pg,"npcs.pell.g.rotation.y")
    check(R,'Pell, who has no room to walk behind his counter, turns to look around instead of standing frozen',abs(f1-f0)>.05 and await ev(pg,"Math.hypot(npcs.pell.x-11,npcs.pell.z+10.5)<.01"),[f0,f1])
    leg=await ev(pg,"(()=>{const u=npcs.maren.g.userData;return Math.abs(u.legL.rotation.x)})()")
    # coming close: the NPC stops and turns to face you
    await ev(pg,"(()=>{const e=npcs.maren;P.x=e.x+2.5;P.z=e.z+.5})()");await pg.wait_for_timeout(1200)
    a=json.loads(await ev(pg,"JSON.stringify([npcs.maren.x,npcs.maren.z])"));await pg.wait_for_timeout(2500)
    bb=json.loads(await ev(pg,"JSON.stringify({p:[npcs.maren.x,npcs.maren.z],f:npcs.maren.g.rotation.y,want:Math.atan2(P.x-npcs.maren.x,P.z-npcs.maren.z)})"))
    df=abs((bb['f']-bb['want']+3.14159)%6.28318-3.14159)
    check(R,'when you come close, the NPC stops and turns to face you',abs(a[0]-bb['p'][0])<.01 and abs(a[1]-bb['p'][1])<.01 and df<.3,[a,bb])
    # talking still works wherever they are, and the quest guide follows them
    # stand on the side of Maren away from the shrine, so she is what E reaches (her route passes the shrine)
    await ev(pg,"(()=>{const e=npcs.maren,sh=inter.find(i=>/shrine/i.test(i.id||i.n||''))||{x:0,z:6};let dx=e.x-sh.x,dz=e.z-sh.z;const l=Math.hypot(dx,dz)||1;P.x=e.x+dx/l*1.6;P.z=e.z+dz/l*1.6})()")
    await until(pg,"!!near&&near===npcs.maren||(near&&near.npc==='maren')||(near&&near.id==='maren')",8000);await pg.keyboard.press('e')
    check(R,'pressing E next to a walking NPC starts the conversation',await until(pg,"!!DLG",8000))
    await ev(pg,"closeDialog&&closeDialog()") if await ev(pg,"typeof closeDialog==='function'") else None
    await pg.keyboard.press('Escape');await pg.wait_for_timeout(300)
    ok=await ev(pg,"(()=>{const e=npcs.ilsa;return Math.hypot(e.x-e.home.x,e.z-e.home.z)<=NPCWALK.ilsa.r+.01})()")
    check(R,'NPCs stay within their area',ok)
    await ev(pg,"P.x=-2;P.z=18;cam.yaw=Math.PI;cam.pitch=.5;cam.dist=14");await pg.wait_for_timeout(2500);await pg.screenshot(path='p11_walking.png')
    check(R,'no page errors',not pg.errs,pg.errs[:3]);await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
