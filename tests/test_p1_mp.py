import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,flush,run_quest,until
from mp import *
R=[]
async def main():
  build();build_mp();serve()
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    a=await player(b,'Questa','warrior',errs);c=await player(b,'Buddy','priest',errs)
    await a.wait_for_timeout(2000)
    check(R,'two players connected',await until(a,"mpOn",20000)and await until(c,"mpOn",20000))
    # big quest XP jump: other player should see the new level within a few seconds, with no strike
    await ev(a,"S.cx.warrior=XPT[15]");await a.wait_for_timeout(1500)
    await ev(a,"addXP('c','warrior',6000)");lv=await ev(a,"clsLvl()")
    await until(c,f"(()=>{{const r=Object.values(MPL).find(r=>r.name==='Questa');return r&&r.lvl==={lv}}})()",20000)   # slow test machines: wait for the update
    seen=await ev(c,"(()=>{const r=Object.values(MPL).find(r=>r.name==='Questa');return r&&r.lvl})()")
    check(R,'other player sees the level after a 6,000 XP reward',seen==lv,f'self {lv}, seen {seen}')
    # quests stay per-player; named enemies are local
    await ev(a,"for(const k in S.sx)S.sx[k]=XPT[30]")
    r=await run_quest(a,'q1');check(R,'Cold Hearths completes online',r and '"done"' in r,r)
    check(R,'other player quest log untouched',await ev(c,"JSON.stringify(S.q)")=='{}')
    check(R,'named quest enemies are not in the shared monster list',await ev(a,"MSID.every(m=>!m.qid)"))
    # shared boss kill credit counts for the quest (v0.10.0: dungeons are private, so the two players group up first)
    cid=await ev(c,"USER.id");await ev(a,f"mpSend({{t:'pinv',id:'{cid}'}})");await until(c,"!$('#ask').hidden",8000);await ev(c,"$('#askY').click()");await until(a,"PARTY.m.length===2",8000)
    await ev(a,"S.q.q5={st:'active',step:7,p:0};S.flags.hollow=1;travel(600,8)");await ev(c,"travel(600,10)");await a.wait_for_timeout(1500)
    sid=await ev(a,"MSID.find(m=>m.type==='gravelmaw').sid")
    # v0.9.13: the server only accepts hits from near the monster, so both players stand beside it
    bx,bz=json.loads(await ev(a,f"JSON.stringify([MSID[{sid}].g.position.x,MSID[{sid}].g.position.z])"))
    for k in range(1,21):  # walk there in short steps so the server's speed check is satisfied
      f=k/20
      await ev(a,f"travel(600+({bx}+4-600)*{f},8+({bz}-8)*{f})");await ev(c,f"travel(600+({bx}-4-600)*{f},10+({bz}-10)*{f})");await a.wait_for_timeout(400)
    await a.wait_for_timeout(1000)
    await ev(a,f"(()=>{{const m=MSID[{sid}];hitMon(m,5)}})()");await a.wait_for_timeout(500)
    for _ in range(25):  # bursts: the server counts at most 14 hits a second per player
      if await ev(a,f"MSID[{sid}].dead"):break
      await ev(c,f"(()=>{{const m=MSID[{sid}];for(let i=0;i<12&&!m.dead;i++){{m.hp=1;hitMon(m,50)}}}})()");await a.wait_for_timeout(1100)
    check(R,'Gravelmaw killed by the group',await ev(a,f"MSID[{sid}].dead"))
    check(R,'shared Gravelmaw kill advances The Burning Seal for a player who hit it',await ev(a,"S.q.q5.step")>=8,await ev(a,"JSON.stringify(S.q.q5)"))
    # v0.9.7: two players walk into the same building through the door and see each other inside
    await ev(a,"travel(0,6)");await ev(c,"travel(0,6)");await a.wait_for_timeout(2500)
    for pg,off in ((a,-.8),(c,.8)):
      await ev(pg,f"(()=>{{const b=BLDI.S03;P.goto=makeGoto(b.door.x-b.f[0]*2.5+b.f[1]*{off},b.door.z-b.f[1]*2.5-b.f[0]*{off},.3)}})()")
    await until(a,"myRoom()==='S03'",90000);await until(c,"myRoom()==='S03'",90000);await a.wait_for_timeout(3000)
    # on a slow machine positions can take a while to arrive: wait until both games agree before checking
    W="(n=>{const r=Object.values(MPL).find(r=>r.name===n);return myRoom()==='S03'&&!!(r&&r.g&&r.g.visible&&roomOf(r.x,r.z)&&roomOf(r.x,r.z).id==='S03')})"
    for _ in range(2):   # slow machine: a player can drift out of the doorway; walk both back in and wait again
      if await until(c,W+"('Questa')",30000) and await until(a,W+"('Buddy')",30000):break
      for pg,off in ((a,-.8),(c,.8)):
        await ev(pg,f"(()=>{{const b=BLDI.S03;if(myRoom()!=='S03')P.goto=makeGoto(b.door.x-b.f[0]*2.5+b.f[1]*{off},b.door.z-b.f[1]*2.5-b.f[0]*{off},.3)}})()")
      await until(a,"myRoom()==='S03'",90000);await until(c,"myRoom()==='S03'",90000)
    st=json.loads(await ev(c,"JSON.stringify((()=>{const r=Object.values(MPL).find(r=>r.name==='Questa');return {me:myRoom(),seen:!!r,vis:!!(r&&r.g&&r.g.visible),room:r&&roomOf(r.x,r.z)&&roomOf(r.x,r.z).id}})())"))
    st2=json.loads(await ev(a,"JSON.stringify((()=>{const r=Object.values(MPL).find(r=>r.name==='Buddy');return {me:myRoom(),seen:!!r,vis:!!(r&&r.g&&r.g.visible),room:r&&roomOf(r.x,r.z)&&roomOf(r.x,r.z).id}})())"))
    check(R,'two players inside the Hearthside Inn see each other there',st['me']=='S03' and st['vis'] and st['room']=='S03' and st2['vis'] and st2['room']=='S03',[st,st2])
    check(R,'walking in through the door caused no movement strikes',await ev(a,"!document.body.innerText.includes('impossible movement')"))
    await c.screenshot(path='p8_two_players_inn.png')
    # v0.9.11: a snare or stun from one player reaches the monster another player is running
    sid=await ev(a,"(()=>{const m=MSID.find(m=>m&&!m.dead&&!m.d.boss&&!inDungeon(m.x));mClaim(m);return m.sid})()");await a.wait_for_timeout(1200)
    own=await ev(c,f"MSID[{sid}].owner")
    await ev(c,f"ccMon(MSID[{sid}],'root',5)")
    ok=await until(a,f"MSID[{sid}].root>3",4000)
    check(R,"one player's snare roots a monster another player is fighting (sent through the server to its owner)",ok and own and own!=await ev(c,"myId()"),[own,await ev(a,f"MSID[{sid}].root")])
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  subprocess.run("pkill -f 'wrangler dev'",shell=True)
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
