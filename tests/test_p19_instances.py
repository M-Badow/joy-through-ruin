# v0.10.0 Phase 2.1: private dungeon instances. Each solo player or party gets its own copy of a dungeon (per difficulty):
# monsters, kills, gates and visible players are separate; a boss stays dead for the life of the instance; a player who
# drops out returns to the same instance; empty instances are cleaned up and the next entry is fresh.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
IDLE=8000   # instances are removed after 8 s empty in this test (10 minutes live)
async def walk(pg,tx,tz,fx,fz,steps=14):
    for k in range(1,steps+1):
        f=k/steps;await ev(pg,f"travel(({fx})+(({tx})-({fx}))*{f},({fz})+(({tz})-({fz}))*{f})");await pg.wait_for_timeout(300)
async def inst(pg): return await ev(pg,"MYINST")
async def main():
  build();build_mp();serve()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server(f"--var INST_IDLE_MS:{IDLE}"): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    a=await player(b,'Alpha','warrior',errs);c=await player(b,'Bravo','mage',errs);o=await player(b,'Outside','ranger',errs)
    for pg in (a,c,o):await until(pg,"mpOn",20000);await ev(pg,"S.cx[S.cls]=XPT[60];S.flags.hollow=1;S.tut='done'")
    check(R,'everyone starts in the open world',await inst(a) is None and await inst(c) is None)
    # 1. two solo players entering the Hollow get separate instances
    await ev(a,"travel(600,8)");await until(a,"!!MYINST",8000)
    await ev(c,"travel(600,8)");await until(c,"!!MYINST",8000)
    ia,ic=await inst(a),await inst(c)
    check(R,'a solo player entering a dungeon gets a private instance',bool(ia),ia)
    check(R,'a second solo player gets a different instance',bool(ic) and ic!=ia,[ia,ic])
    await a.wait_for_timeout(1500)
    check(R,'players in different instances do not see each other',not await ev(a,"!!(Object.values(MPL).find(r=>r.name==='Bravo'&&r.g))") and not await ev(c,"!!(Object.values(MPL).find(r=>r.name==='Alpha'&&r.g))"))
    check(R,'players in the open world do not see players inside instances',not await ev(o,"!!(Object.values(MPL).find(r=>(r.name==='Alpha'||r.name==='Bravo')&&r.g))"))
    # 2. a kill in one instance does not touch the other
    sid=await ev(a,"MSID.find(m=>HOLLOW(m)&&!m.d.boss&&!m.off&&Math.hypot(m.x-600,m.z-8)<40).sid")
    mx,mz=json.loads(await ev(a,f"JSON.stringify([MSID[{sid}].x,MSID[{sid}].z])"))
    await walk(a,mx-2,mz,600,8)
    for _ in range(12):
        if await ev(a,f"MSID[{sid}].dead"):break
        await ev(a,f"(()=>{{const m=MSID[{sid}];for(let i=0;i<10&&!m.dead;i++){{m.hp=1e9;hitMon(m,50)}}}})()");await a.wait_for_timeout(1100)
    check(R,'Alpha kills a monster in Alpha\'s instance',await ev(a,f"MSID[{sid}].dead"))
    await c.wait_for_timeout(1500)
    check(R,'the same monster is still alive in Bravo\'s instance',not await ev(c,f"MSID[{sid}].dead"))
    # 3. the boss stays dead for the life of the instance, and its gate stays open
    bsid=await ev(a,"MSID.find(m=>m.type==='gravelmaw').sid")
    bx,bz=json.loads(await ev(a,f"JSON.stringify([MSID[{bsid}].g.position.x,MSID[{bsid}].g.position.z])"))
    await walk(a,bx-4,bz,mx-2,mz,steps=18)
    for _ in range(30):
        if await ev(a,f"MSID[{bsid}].dead"):break
        await ev(a,f"(()=>{{const m=MSID[{bsid}];for(let i=0;i<12&&!m.dead;i++){{m.hp=1e9;hitMon(m,50)}}}})()");await a.wait_for_timeout(1100)
    check(R,'Alpha kills Gravelmaw',await ev(a,f"MSID[{bsid}].dead"))
    check(R,'the boss does not respawn inside the instance',await ev(a,f"MSID[{bsid}].rt")>=999000,await ev(a,f"MSID[{bsid}].rt"))
    check(R,'Alpha\'s gate opened',await ev(a,"gateOpen.gravelmaw===true"))
    check(R,'Bravo\'s gate (other instance) stays shut',await ev(c,"gateOpen.gravelmaw===false"))
    # 4. dropping out and reconnecting returns to the same instance with its state
    await ev(a,"gateOpen.gravelmaw=false;mpWS.close()")
    await until(a,"!mpOn",10000);await until(a,"mpOn",30000);await until(a,"!!MYINST",10000);await a.wait_for_timeout(2000)
    check(R,'after reconnecting Alpha is back in the same instance',await inst(a)==ia,[await inst(a),ia])
    check(R,'...with the boss still dead and the gate open',await ev(a,f"MSID[{bsid}].dead&&gateOpen.gravelmaw===true"))
    # 5. party members join the leader's instance; Normal and Heroic are separate
    await ev(a,"mpSend({t:'pinv',to:'Bravo'})");await until(c,"!$('#ask').hidden",6000);await ev(c,"$('#askY').click()")
    check(R,'Alpha and Bravo form a party',await until(c,"PARTY.m.length===2",6000))
    await ev(c,"travel(0,6)");await until(c,"MYINST===null",8000)
    check(R,'leaving the dungeon puts Bravo back in the open world',await inst(c) is None)
    await c.wait_for_timeout(IDLE+16000)   # Bravo's old instance is empty long enough to be cleaned up
    await ev(c,"travel(600,8)");await until(c,"!!MYINST",8000)
    check(R,'Bravo re-enters into the party\'s (Alpha\'s) instance',await inst(c)==ia,[await inst(c),ia])
    await c.wait_for_timeout(1500)
    check(R,'party members in one instance see each other',await ev(c,"!!(Object.values(MPL).find(r=>r.name==='Alpha'&&r.g))"))
    check(R,'...and share its state (boss dead, gate open)',await ev(c,f"MSID[{bsid}].dead&&gateOpen.gravelmaw===true"))
    await ev(o,"S.flags.heroic=1;S.cx[S.cls]=XPT[45];S.heroic=true;heroicApply();travel(600,8)");await until(o,"!!MYINST",8000)
    io=await inst(o)
    check(R,'a Heroic entry gets its own instance',bool(io) and io not in (ia,ic))
    check(R,'Heroic monsters are not the ones killed in Normal',not await ev(o,f"MSID[{bsid}].dead"))
    # 6. empty instances are cleaned up; the next entry is fresh
    await ev(a,"travel(0,6)");await ev(c,"travel(0,6)")
    await until(a,"MYINST===null",8000);await until(c,"MYINST===null",8000)
    await a.wait_for_timeout(IDLE+16000)
    await ev(a,"PARTY.m.length>1&&mpSend({t:'pleave'})");await a.wait_for_timeout(800)
    await ev(a,"travel(600,8)");await until(a,"!!MYINST",8000)
    ia2=await inst(a)
    check(R,'after the instance was empty long enough, re-entering starts a fresh one',ia2 and ia2!=ia,[ia2,ia])
    check(R,'...with the boss alive again',not await ev(a,f"MSID[{bsid}].dead"))
    log=open('/tmp/wtest/wd.log').read()
    check(R,'no world-server errors','Uncaught' not in log,[l for l in log.splitlines() if 'rror' in l][:3])
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
