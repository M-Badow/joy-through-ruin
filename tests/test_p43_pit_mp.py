# v0.12.7 Phase 6: the Ember Pit and working together, online. A party shares one pit: the leader's start reaches the other
# player, hits on a wave monster are shared, both clear the wave together; only the leader can start; and a party member's
# crafting reaches the other game for the working-together bonus.
import asyncio,sys,json,subprocess
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
async def main():
  build();build_mp();serve()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    A=await player(b,'Pitleader','warrior',errs);B=await player(b,'Pitfriend','ranger',errs)
    for i,pg in enumerate((A,B)):await until(pg,"mpOn",20000);await ev(pg,f"S.cx[S.cls]=XPT[20];S.tut='done';P.hp=maxHP();travel({20+i*3},30)")
    for k in range(4):
        for i,pg in enumerate((A,B)):await ev(pg,f"travel({20+i*3}+{k}*.4,30)")
        await A.wait_for_timeout(700)
    await ev(A,"mpSend({t:'pinv',to:'Pitfriend'})");await until(B,"!$('#ask').hidden",10000);await ev(B,"$('#askY').click()")
    await until(A,"PARTY.m.length===2",10000)
    # crafting together reaches the other game
    await ev(B,"coopT=0;coopPing('c')")
    check(R,'a party member\'s crafting reaches the other game',await until(A,"coopNear('c')||(COOP[Object.keys(COOP)[0]]||{}).k==='c'",10000))
    for pg in (A,B):await ev(pg,"travel(2800,6)")
    check(R,'the party shares one Ember Pit',all([await until(pg,"!!MYINST&&dunKey()==='Ember Pit'",20000) for pg in (A,B)]) and len({await ev(pg,"MYINST") for pg in (A,B)})==1)
    await ev(B,"LOGH.length=0;wvBegin()")
    check(R,'only the group leader can start the trial',await ev(B,"LOGH.some(l=>/Only the group leader/.test(l))&&!WV"))
    for pg in (A,B):await ev(pg,"travel(2800,-20)")
    await A.wait_for_timeout(1500)
    for pg in (A,B):await ev(pg,"travel(2800,-34)")
    await A.wait_for_timeout(1500)
    await ev(A,"wvBegin()")
    check(R,'the leader\'s start reaches the other player: both face wave 1',all([await until(pg,"WV&&WV.live&&WV.w===1&&mons.filter(m=>m.wv&&!m.dead).length===4",15000) for pg in (A,B)]))
    await ev(B,"(()=>{const q=mons.find(m=>m.wv&&m.wv[1]===0&&!m.dead);P.dead=false;P.hp=maxHP();P.target=q;hitMon(q,30)})()")
    check(R,'a hit in one game lowers the same wave monster in the other',await until(A,"(()=>{const q=mons.find(m=>m.wv&&m.wv[1]===0);return !q||q.hp<q.max})()",10000),[await ev(pg,"JSON.stringify(mons.filter(m=>m.wv).map(m=>[m.wv[1],Math.round(m.hp),m.max,m.state,Math.round(m.x),Math.round(m.z)]))") for pg in (A,B)])
    for _ in range(60):
        if await ev(A,"(()=>{const q=mons.find(m=>m.wv&&!m.dead);if(!q)return true;P.dead=false;P.hp=maxHP();P.target=q;hitMon(q,600);return false})()"):break
        await A.wait_for_timeout(150)
    await ev(B,"P.dead=false;P.hp=maxHP()")
    check(R,'the wave falls in both games and both are paid for clearing it',all([await until(pg,"WV&&WV.clr===1&&(S.wvb||0)>=1",15000) for pg in (A,B)]))
    check(R,'the leader\'s game starts wave 2 for both',all([await until(pg,"(P.dead=false,P.hp=maxHP(),WV&&WV.w===2&&mons.filter(m=>m.wv&&!m.dead).length===5)",30000) for pg in (A,B)]))
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  subprocess.run("pkill -f 'wrangler dev'",shell=True)
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
