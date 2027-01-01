# v0.12.6 Phase 6: world and guild bosses online. The world server keeps a world boss's health: everyone sees the same
# health, hits from several players add up, everyone who helped gets the kill and loot, and a player who logs in later sees
# it down. The Guild Proving Grounds give each guild one shared instance (no party needed), refuse players without a guild,
# and the guild's record shows the kill.
import asyncio,sys,json,subprocess,time
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
WALK="(async(x,z)=>{const sx=P.x,sz=P.z,n=Math.max(1,Math.ceil(Math.hypot(x-sx,z-sz)/5));for(let i=1;i<=n;i++){travel(sx+(x-sx)*i/n,sz+(z-sz)*i/n);await new Promise(r=>setTimeout(r,400))}})"
async def main():
  build();build_mp();serve()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  now=int(time.time()*1000);start=(now//7200000)*7200000   # Thornmaw's window starts on every even UTC hour
  shift=start+90000-now                                     # run the world server's boss clock 90 s into the window
  if not start_server(f'--var WB_SHIFT:{shift}'): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    A=await player(b,'Bossfighter','warrior',errs);B=await player(b,'Bosshelper','priest',errs)
    for i,pg in enumerate((A,B)):await until(pg,"mpOn",20000);await ev(pg,f"S.cx[S.cls]=XPT[45];S.tut='done';S.gold=5000;P.hp=maxHP();travel({20+i*3},30)")
    for k in range(10):
        for i,pg in enumerate((A,B)):await ev(pg,f"travel({20+i*3}+{k}*.4,30)")
        await A.wait_for_timeout(700)
    check(R,'both games see Thornmaw awake with the world server\'s health',all([await until(pg,"!WBM.thornmaw.dead&&WBM.thornmaw.max===40000",15000) for pg in (A,B)]))
    await asyncio.gather(*[ev(pg,f"{WALK}(-40,-106)") for pg in (A,B)])
    await A.wait_for_timeout(1500)
    for _ in range(4):
        await ev(A,"(()=>{const q=WBM.thornmaw;P.dead=false;P.hp=maxHP();P.target=q;hitMon(q,1000)})()");await A.wait_for_timeout(300)
    check(R,'a hit in one game lowers the boss\'s health in the other',await until(B,"WBM.thornmaw.hp<40000",10000),await ev(B,"WBM.thornmaw.hp"))
    await ev(B,"(()=>{const q=WBM.thornmaw;P.dead=false;P.hp=maxHP();P.target=q;hitMon(q,600)})()")
    await A.wait_for_timeout(600)
    for _ in range(80):
        if await ev(A,"(()=>{const q=WBM.thornmaw;if(q.dead)return true;P.dead=false;P.hp=maxHP();P.target=q;hitMon(q,2000);return false})()"):break
        await A.wait_for_timeout(120)
    check(R,'the world boss falls for both, and both are told how many helped',all([await until(pg,"WBM.thornmaw.dead&&LOGH.some(l=>/Thornmaw the Ancient has been defeated by 2 players/.test(l))",15000) for pg in (A,B)]))
    check(R,'both helpers get the kill and its loot',all([await until(pg,"((S.bk||{}).thornmaw||0)>0&&haveAll('ancient_bark')>=4",10000) for pg in (A,B)]))
    C=await player(b,'Latecomer','mage',errs);await until(C,"mpOn",20000);await C.wait_for_timeout(1500)
    check(R,'a player who logs in afterwards sees the world boss already down',await until(C,"!!S&&WBM.thornmaw.dead&&WBS.thornmaw&&WBS.thornmaw.dead",15000),await ev(C,"JSON.stringify({s:!!S,d:WBM.thornmaw.dead,w:WBS.thornmaw||null,c:wbCycle('thornmaw')})"))
    # the guild boss
    await ev(A,"mpSend({t:'gcreate',n:'Trial Seekers',tag:'TS'})");await until(A,"!!GUILD",10000)
    await ev(A,"mpSend({t:'ginv',to:'Bosshelper'})");await until(B,"!$('#ask').hidden",10000);await ev(B,"$('#askY').click()");await until(B,"!!GUILD",10000)
    for pg in (A,B):await ev(pg,"P.dead=false;P.hp=maxHP();travel(2600,6)")
    check(R,'two guild members without a party share one Proving Grounds instance',all([await until(pg,"!!MYINST&&dunKey()==='Guild Proving Grounds'",15000) for pg in (A,B)]) and len({await ev(pg,"MYINST") for pg in (A,B)})==1)
    await ev(C,"S.tut='done';travel(2600,6)")
    check(R,'a player without a guild is turned away',await until(C,"LOGH.some(l=>/for guilds/.test(l))&&!inDungeon(P.x)",15000))
    for pg in (A,B):await ev(pg,"P.dead=false;P.hp=maxHP();travel(2600,-56)")
    await A.wait_for_timeout(1500)
    await ev(B,"(()=>{const m=mons.find(q=>q.type==='grimhorn');P.dead=false;P.hp=maxHP();P.target=m;hitMon(m,600)})()")
    for _ in range(80):
        if await ev(A,"(()=>{const m=mons.find(q=>q.type==='grimhorn');if(m.dead)return true;P.dead=false;P.hp=maxHP();P.target=m;hitMon(m,2000);return false})()"):break
        await A.wait_for_timeout(150)
    check(R,'Grimhorn falls and the guild is told',all([await until(pg,"LOGH.some(l=>/Your guild defeated Grimhorn the Trial-Beast! \\(1 time\\)/.test(l))",15000) for pg in (A,B)]))
    await ev(B,"openPanel('guild')")
    check(R,'the guild panel shows the guild boss record',await until(B,"GUILD.gb&&GUILD.gb.k===1&&/Grimhorn defeated 1 time · already defeated this week/.test(($('#gbrec')||{}).textContent||'')",10000))
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  subprocess.run("pkill -f 'wrangler dev'",shell=True)
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
