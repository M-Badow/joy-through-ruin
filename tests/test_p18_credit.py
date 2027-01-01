# v0.9.14 Phase 1.3 + 1.7 (multiplayer): only real participants get kill credit (XP, loot, quest progress, boss
# statistics); healers and tanks count; idle party members and unrelated players do not; gates open only for the
# participants and their party; Kaela's bounty is claimed through the world server once per server day.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
async def walk(pgs,tx,tz,fx=600,fz=8,steps=20):
    for k in range(1,steps+1):
        f=k/steps
        for i,pg in enumerate(pgs):await ev(pg,f"travel(({fx})+(({tx})+{i*3}-({fx}))*{f},({fz})+(({tz})-({fz}))*{f})")
        await pgs[0].wait_for_timeout(350)
async def kill(pg,sid):
    for _ in range(30):
        if await ev(pg,f"MSID[{sid}].dead"):return True
        await ev(pg,f"(()=>{{const m=MSID[{sid}];for(let i=0;i<10&&!m.dead;i++){{m.hp=1e9;hitMon(m,50)}}}})()");await pg.wait_for_timeout(1100)
    return await ev(pg,f"MSID[{sid}].dead")
async def main():
  build();build_mp();serve()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    a=await player(b,'Tank','warrior',errs);h=await player(b,'Healer','priest',errs);c=await player(b,'Stranger','mage',errs)
    for pg in (a,h,c):await until(pg,"mpOn",15000)
    for pg in (a,h,c):await ev(pg,"S.cx[S.cls]=XPT[60];for(const k in S.sx)S.sx[k]=XPT[40];S.flags.hollow=1;S.tut='done'")
    await ev(a,"mpSend({t:'pinv',to:'Healer'})");await until(h,"!$('#ask').hidden",5000);await ev(h,"$('#askY').click()")
    check(R,'Tank and Healer are in a party',await until(a,"PARTY.m.length===2",6000))
    for pg in (a,h,c):await ev(pg,"travel(600,8)")
    await a.wait_for_timeout(1500)
    sid=await ev(a,"MSID.find(m=>m.type==='gravelmaw').sid")
    bx,bz=json.loads(await ev(a,f"JSON.stringify([MSID[{sid}].g.position.x,MSID[{sid}].g.position.z])"))
    await walk([a,h,c],bx-4,bz)
    # 1. boss: only the Tank fights; the Healer stands by doing nothing; the Stranger watches
    k0={n:await ev(pg,"KILLS") for n,pg in (('a',a),('h',h),('c',c))}
    check(R,'Tank kills Gravelmaw',await kill(a,sid))
    await a.wait_for_timeout(2000)
    st={n:json.loads(await ev(pg,f"JSON.stringify([KILLS,(S.bk||{{}}).gravelmaw||0,gateOpen.gravelmaw===true])")) for n,pg in (('a',a),('h',h),('c',c))}
    check(R,'the fighter gets the kill, the boss count and the gate',st['a'][0]>k0['a'] and st['a'][1]==1 and st['a'][2],st)
    check(R,'an idle party member gets NO kill credit or boss count',st['h'][0]==k0['h'] and st['h'][1]==0,st)
    check(R,'...but the gate opens for them (same party)',st['h'][2],st)
    check(R,'an unrelated onlooker gets no credit, no boss count and no gate',st['c'][0]==k0['c'] and st['c'][1]==0 and not st['c'][2],st)
    # 2. a healer who heals the fighter during the fight is credited
    sid2=await ev(a,f"(()=>{{const b=MSID[{sid}];return MSID.filter(m=>HOLLOW(m)&&!m.d.boss&&!m.dead&&!m.off).sort((x,y)=>Math.hypot(x.x-b.x,x.z-b.z)-Math.hypot(y.x-b.x,y.z-b.z))[0].sid}})()")
    mx,mz=json.loads(await ev(a,f"JSON.stringify([MSID[{sid2}].x,MSID[{sid2}].z])"))
    await walk([a,h],mx-3,mz,fx=bx-4,fz=bz,steps=12)
    await ev(a,f"(()=>{{const m=MSID[{sid2}];m.hp=1e9;hitMon(m,.1)}})()");await a.wait_for_timeout(1500)
    await ev(a,"P.hp=Math.round(maxHP()*.5)");await a.wait_for_timeout(1500)   # the fighter is hurt; their state reaches the healer
    hk=await ev(h,"KILLS")
    await ev(h,"P.hp=maxHP();ABIL.priest.find(x=>x.n==='Heal').fn()");await h.wait_for_timeout(1500)
    check(R,'the healer\'s heal reached the fighter',await until(a,"LOGH.some(l=>/heals you/.test(l))",5000))
    await until(h,"Object.keys(PART).length===0",15000);await h.wait_for_timeout(1000)
    await kill(a,sid2);await a.wait_for_timeout(2000)
    check(R,'a healer who healed the fighter is credited with the kill',await ev(h,"KILLS")>hk,[hk,await ev(h,"KILLS")])
    # (the opening taps are small: the world server knows the monster's real health, and a full hit can kill it outright)
    # 3. tanking counts: the Healer (party member, same instance) takes hits from a monster the Tank then kills
    #    (v0.10.0: an unrelated player is in a different instance of the dungeon and cannot take part at all)
    sid3=await ev(a,f"(()=>{{const b=MSID[{sid2}];return MSID.filter(m=>HOLLOW(m)&&!m.d.boss&&!m.dead&&!m.off&&m.sid!=={sid2}).sort((x,y)=>Math.hypot(x.x-b.x,x.z-b.z)-Math.hypot(y.x-b.x,y.z-b.z))[0].sid}})()")
    tx,tz=json.loads(await ev(a,f"JSON.stringify([MSID[{sid3}].x,MSID[{sid3}].z])"))
    await walk([h],tx+2,tz,fx=mx-3,fz=mz,steps=10);await walk([a],tx-2,tz,fx=mx-3,fz=mz,steps=8)
    ck=await ev(h,"KILLS")
    await ev(a,f"(()=>{{const m=MSID[{sid3}];m.hp=1e9;hitMon(m,.1)}})()");await a.wait_for_timeout(1200)
    # the healer stands beside the monster as their own screen shows it (a monster hitting you is next to you)
    for _ in range(8):
      if await ev(h,f"Math.hypot(MSID[{sid3}].x-P.x,MSID[{sid3}].z-P.z)<6"):break
      await ev(h,f"(()=>{{const m=MSID[{sid3}],dx=m.x+2-P.x,dz=m.z-P.z,d=Math.hypot(dx,dz),s=Math.min(1,4/Math.max(d,.01));travel(P.x+dx*s,P.z+dz*s)}})()");await h.wait_for_timeout(400)
    await ev(h,f"P.target=MSID[{sid3}];P.combatT=0");await until(h,f"engagedSync().some(m=>m.sid==={sid3})",8000)
    await ev(h,f"partNote(Math.round(MSID[{sid3}].max*.1),0)")
    t0=await ev(h,'T');await until(h,f'T>{t0}+4',60000)
    await until(h,"Object.keys(PART).length===0",15000);await h.wait_for_timeout(1000)   # the report has gone to the world server
    await kill(a,sid3);await a.wait_for_timeout(2000)
    check(R,'a party member who tanked the monster (took its hits) is credited',await until(h,f"KILLS>{ck}",15000),[ck,await ev(h,"KILLS")])
    check(R,'an unrelated player is in a different instance of the dungeon',await ev(c,"MYINST")!=await ev(a,"MYINST"))
    # 4. the world server's welcome does not open gates for bosses other people killed
    await ev(c,"gateOpen.gravelmaw=false;mpWS.close()");await until(c,"mpOn",20000);await c.wait_for_timeout(1500)
    check(R,'reconnecting does not open someone else\'s gate',await ev(c,"gateOpen.gravelmaw===false"))
    # 5. Kaela's bounty: one claim per server day, recorded by the world server
    await ev(a,"S.q.q12={st:'done'};S.flags.bounty=1;S.inv.frost_heart=3;S.bty=null;S.btyT=null")
    g0=await ev(a,"S.gold")
    await ev(a,"const D=dialog;dialog=(l,cb)=>{cb&&cb()};bounty();dialog=D")
    check(R,'first bounty of the day is paid',await until(a,f"S.gold==={g0}+600",6000),await ev(a,"S.gold"))
    await ev(a,"S.bty=null;S.btyT=null;const D=dialog;dialog=(l,cb)=>{cb&&cb()};bounty();dialog=D");await a.wait_for_timeout(2500)
    check(R,'a second claim the same day is refused by the server even if the save is edited',await ev(a,"S.gold")==g0+600 and await ev(a,"S.inv.frost_heart")==2,[await ev(a,"S.gold"),await ev(a,"S.inv.frost_heart")])
    log=open('/tmp/wtest/wd.log').read()
    check(R,'no world-server errors','Uncaught' not in log,[l for l in log.splitlines() if 'rror' in l][:3])
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
