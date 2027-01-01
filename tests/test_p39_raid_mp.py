# v0.12.5 Phase 6: the Shattered Crown online. A party becomes a raid (up to 10), the world server refuses the raid to a
# plain party, the raid shares one instance, a soak circle cast by one player reaches the others, a boss kill saves every
# participant to that instance for the week, and a saved player cannot enter a different raid instance that week.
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
    A=await player(b,'Raidlead','warrior',errs);print('.. A in',flush=True);B=await player(b,'Raidheal','priest',errs);print('.. B in',flush=True);C=await player(b,'Outsider','mage',errs);print('.. C in',flush=True)
    for i,pg in enumerate((A,B,C)):await until(pg,"mpOn",20000);await ev(pg,f"S.cx[S.cls]=XPT[60];S.tut='done';P.hp=maxHP();travel({20+i*3},30)")
    for k in range(10):
        for i,pg in enumerate((A,B,C)):await ev(pg,f"travel({20+i*3}+{k}*.4,30)")
        await A.wait_for_timeout(700)
    print('.. inviting',flush=True)
    await ev(A,"mpSend({t:'pinv',to:'Raidheal'})");await until(B,"!$('#ask').hidden",60000);await ev(B,"$('#askY').click()")
    await until(A,"PARTY.m.length===2",90000)
    # a plain party is refused at the raid
    await ev(A,"PARTY.raid=1;travel(2400,6);PARTY.raid=0")
    check(R,'the world server refuses the raid to a party that is not a raid group',await until(A,"LOGH.some(l=>/needs a raid group/.test(l))&&!inDungeon(P.x)",45000))
    await ev(A,"$('#pmenu').hidden=true;partyMenu(100,100);document.querySelector('#pmenu [data-pq=raid]').click()")
    check(R,'the leader converts the party to a raid; both see it',all([await until(pg,"PARTY.raid===1",45000) for pg in (A,B)]))
    check(R,'the party frames switch to the raid layout',await until(B,"$('#party').classList.contains('raid')&&/Raid 2\\/10/.test($('#party .ph').textContent)",10000))
    for pg in (A,B):await ev(pg,"travel(2400,6)")
    check(R,'both raiders enter the Shattered Crown',all([await until(pg,"!!MYINST&&dunKey()==='Shattered Crown'",20000) for pg in (A,B)]))
    check(R,'the raid shares one instance',len({await ev(pg,"MYINST") for pg in (A,B)})==1)
    # a soak circle from the leader's game appears for the healer too
    for pg in (A,B):await ev(pg,"travel(2400,-56)")
    await A.wait_for_timeout(2500)
    for pg in (A,B):await ev(pg,"P.dead=false;P.hp=maxHP();travel(2400,-56)")
    for _ in range(3):   # the healer must see the leader standing in the spot before the circle lands (slow machine: nudge and retry)
      if await until(B,"Object.values(MPL).some(r=>r.g&&!r.dead&&Math.hypot(r.x-2400,r.z+56)<4)",20000):break
      await ev(A,"travel(2400.5,-56);travel(2400,-56)")
    SK="__soakLog.length&&__soakLog[0][0]===2&&__soakLog[0][1]===2"
    for _ in range(2):   # slow machine: positions can drift while the circle charges, so allow one more cast
      await ev(B,"window.__soakLog=[]")
      await ev(A,"(()=>{const m=mons.find(q=>q.type==='vorn');bmCast(m,'soak',2400,-56,5,1.5,800,0xc06aff,{need:2,fail:300})})()")
      if await until(B,SK,40000):break
    check(R,'a soak circle reaches the other raider, and two players inside meet the need',await until(B,SK,1000),await ev(B,"JSON.stringify(window.__soakLog)"))
    # kill Vorn: both raiders are saved to this instance for the week
    # the raiders may have fallen to the hall's monsters by now: wake them, then strike fast enough that Vorn has no time to reset
    for pg in (A,B):await ev(pg,"if(P.dead){P.dead=false;$('#death')&&($('#death').hidden=true)}P.hp=maxHP();travel(2400,-56)")
    await A.wait_for_timeout(1500)
    await ev(B,"(()=>{const m=mons.find(q=>q.type==='vorn');P.dead=false;P.hp=maxHP();P.target=m;hitMon(m,600)})()")   # the healer takes part too
    await A.wait_for_timeout(500)
    for _ in range(60):
        done=await ev(A,"(()=>{const m=mons.find(q=>q.type==='vorn');if(m.dead)return true;P.dead=false;P.hp=maxHP();P.target=m;hitMon(m,2000);return false})()")
        if done:break
        await A.wait_for_timeout(150)
    check(R,'Vorn killed by one raider is dead for the other, and the gate opens for both',all([await until(pg,"mons.find(q=>q.type==='vorn').dead&&gateOpen.vorn",15000) for pg in (A,B)]))
    # leave and come back: the lockout is reported
    await ev(B,"travel(...RAID_EXIT)");await until(B,"!MYINST",10000);await B.wait_for_timeout(800);await ev(B,"travel(2400,6)")
    check(R,'coming back, the raider is told they are saved to this instance (1 boss down)',await until(B,"LOGH.some(l=>/Raid lockout: you are saved to this Shattered Crown \\(1 boss/.test(l))",15000))
    # the healer leaves the raid and forms a new raid with another player: a different instance is refused while saved
    await ev(B,"travel(...RAID_EXIT)");await until(B,"!MYINST",10000);await ev(B,"mpSend({t:'pleave'})");await until(B,"!PARTY.m.length",10000)
    await ev(B,"mpSend({t:'pinv',to:'Outsider'})");await until(C,"!$('#ask').hidden",10000);await ev(C,"$('#askY').click()");await until(B,"PARTY.m.length===2",10000)
    await ev(B,"mpSend({t:'praid',on:1})");await until(B,"PARTY.raid===1",10000)
    await ev(B,"travel(2400,6)")
    check(R,'a saved raider cannot enter a different Shattered Crown the same week',await until(B,"LOGH.some(l=>/saved to another Shattered Crown/.test(l))&&!inDungeon(P.x)",45000))
    check(R,'a raid of 2 can be turned back into a party',(await ev(B,"mpSend({t:'praid',on:0}),1")) and await until(C,"PARTY.raid===0",10000))
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  subprocess.run("pkill -f 'wrangler dev'",shell=True)
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
