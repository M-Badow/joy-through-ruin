import asyncio,sys
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,flush,run_quest
from mp import *
R=[]
async def main():
  build();build_mp();serve()
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    a=await player(b,'Questa','warrior',errs);c=await player(b,'Buddy','priest',errs)
    await a.wait_for_timeout(2000)
    check(R,'two players connected',await ev(a,"mpOn")and await ev(c,"mpOn"))
    # big quest XP jump: other player should see the new level within a few seconds, with no strike
    await ev(a,"S.cx.warrior=XPT[15]");await a.wait_for_timeout(1500)
    await ev(a,"addXP('c','warrior',6000)");await a.wait_for_timeout(5000)
    lv=await ev(a,"clsLvl()");seen=await ev(c,"(()=>{const r=Object.values(MPL).find(r=>r.name==='Questa');return r&&r.lvl})()")
    check(R,'other player sees the level after a 6,000 XP reward',seen==lv,f'self {lv}, seen {seen}')
    # quests stay per-player; named enemies are local
    await ev(a,"for(const k in S.sx)S.sx[k]=XPT[30]")
    r=await run_quest(a,'q1');check(R,'Cold Hearths completes online',r and '"done"' in r,r)
    check(R,'other player quest log untouched',await ev(c,"JSON.stringify(S.q)")=='{}')
    check(R,'named quest enemies are not in the shared monster list',await ev(a,"MSID.every(m=>!m.qid)"))
    # shared boss kill credit counts for the quest
    await ev(a,"S.q.q5={st:'active',step:7,p:0};S.flags.hollow=1;travel(600,8)");await ev(c,"travel(600,10)");await a.wait_for_timeout(1500)
    sid=await ev(a,"MSID.find(m=>m.type==='gravelmaw').sid")
    await ev(a,f"(()=>{{const m=MSID[{sid}];hitMon(m,5)}})()");await a.wait_for_timeout(500)
    await ev(c,f"(()=>{{const m=MSID[{sid}];for(let i=0;i<40&&!m.dead;i++){{m.hp=1;hitMon(m,50)}}}})()");await a.wait_for_timeout(2500)
    check(R,'Gravelmaw killed by the group',await ev(a,f"MSID[{sid}].dead"))
    check(R,'shared Gravelmaw kill advances The Burning Seal for a player who hit it',await ev(a,"S.q.q5.step")>=8,await ev(a,"JSON.stringify(S.q.q5)"))
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  subprocess.run("pkill -f 'wrangler dev'",shell=True)
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
