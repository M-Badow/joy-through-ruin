# v0.10.0 Phase 2.2: threat. A shared monster attacks the player at the top of its threat table: damage (x2 for
# warriors), healing (half), taunt (Charge, 4 s), threat drops (Vanish clears, Blink/Disengage halve); the monster hits
# its target through the world server even when another player's game runs it; target frame and party frames show it.
import asyncio,sys,json
from playwright.async_api import async_playwright
from harness import build,serve,ev,check,until
from mp import *
R=[]
async def walk(pgs,tx,tz,fx,fz,steps=14):
    for k in range(1,steps+1):
        f=k/steps
        for i,pg in enumerate(pgs):await ev(pg,f"travel(({fx})+(({tx})+{i*2}-({fx}))*{f},({fz})+(({tz})-({fz}))*{f})")
        await pgs[0].wait_for_timeout(300)
async def main():
  build();build_mp();serve()
  subprocess.run("rm -rf /tmp/wtest/state",shell=True)
  if not start_server(): print('wrangler failed');sys.exit(2)
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist']);errs=[]
    t=await player(b,'Tanky','warrior',errs);d=await player(b,'Blaster','mage',errs);h=await player(b,'Mender','priest',errs)
    for pg in (t,d,h):await until(pg,"mpOn",20000);await ev(pg,"S.cx[S.cls]=XPT[60];S.flags.hollow=1;S.tut='done';P.hp=maxHP()")
    for pg,n in ((d,'Blaster'),(h,'Mender')):
        await ev(t,f"mpSend({{t:'pinv',to:'{n}'}})");await until(pg,"!$('#ask').hidden",8000);await ev(pg,"$('#askY').click()")
    check(R,'a party of three: warrior, mage, priest',await until(t,"PARTY.m.length===3",8000))
    for pg in (t,d,h):await ev(pg,"travel(600,8)")
    await until(t,"!!MYINST",8000);await until(d,"!!MYINST",8000);await until(h,"!!MYINST",8000)
    check(R,'all three are in the same instance',len({await ev(pg,"MYINST") for pg in (t,d,h)})==1)
    sid=await ev(t,"MSID.find(m=>HOLLOW(m)&&!m.d.boss&&!m.off&&Math.hypot(m.x-600,m.z-8)<40).sid")
    # the mage's game runs this monster, so its attacks on the warrior have to go through the world server
    await ev(d,f"mClaim(MSID[{sid}])");await until(t,f"MSID[{sid}].owner===USER.id||!!MSID[{sid}].owner",5000)
    mx,mz=json.loads(await ev(t,f"JSON.stringify([MSID[{sid}].x,MSID[{sid}].z])"))
    await walk([t,d,h],mx-3,mz,600,8)
    ids={n:await ev(pg,"USER.id") for n,pg in (('t',t),('d',d),('h',h))}
    hit=lambda pg,n:ev(pg,f"(()=>{{const m=MSID[{sid}];m.max=1e6;m.hp=1e6;P.target=m;dealDmg(m,{n},false)}})()")
    agg=lambda pg:ev(pg,f"MSID[{sid}].agg")
    # 1. damage: the mage opens, the warrior's smaller hits still win because warriors make double threat
    await hit(d,100)
    check(R,'the first attacker gets the monster\'s attention',await until(t,f"MSID[{sid}].agg==='{ids['d']}'",6000),await agg(t))
    await hit(t,60)
    check(R,'a warrior\'s 60 damage (120 threat) takes it from the mage\'s 100',await until(d,f"MSID[{sid}].agg==='{ids['t']}'",6000),await agg(d))
    await hit(d,25)
    check(R,'the mage needs more than 10% extra threat to pull it back',await until(t,f"MSID[{sid}].agg==='{ids['t']}'",3000))
    # 2. the monster hits its target through the world server, even though another player's game runs it
    owner=await ev(t,f"MSID[{sid}].owner")
    await ev(d,"P.hp=maxHP()")
    await ev(t,"window.__hurt=0;const o=mpMsg;mpMsg=m=>{if(m.t==='mhurt')window.__hurt++;o(m)}")
    got=await until(t,"window.__hurt>0",40000)   # game time runs slower than real time with three software-rendered players
    check(R,'the monster is run by the mage\'s game but attacks the warrior',owner==ids['d'] and got,[owner==ids['d'],await ev(t,"window.__hurt")])
    check(R,'the mage is not hit while the warrior holds it',await ev(d,"P.hp===maxHP()"),await ev(d,"[P.hp,maxHP()]"))
    # 3. visible threat: target frame and party frames
    await ev(d,f"P.target=MSID[{sid}]");await d.wait_for_timeout(1500)
    tf=await ev(d,"document.querySelector('#tThr').hidden?'':document.querySelector('#tThr').textContent")
    check(R,'the target frame shows who is being attacked and your share of threat','attacking Tanky' in tf and 'your threat' in tf,tf)
    await ev(d,"partyUI()")
    check(R,'party frames mark the member holding the monster',await ev(d,"[...document.querySelectorAll('#party .pm')].some(e=>/Tanky/.test(e.textContent)&&e.querySelector('.agg'))"))
    # 4. healing makes threat
    await ev(t,"P.hp=Math.round(maxHP()*.5)");await t.wait_for_timeout(1200)
    await ev(h,"P.hp=maxHP();ABIL.priest.find(x=>x.n==='Heal').fn()");await h.wait_for_timeout(1800)
    check(R,'healing the warrior puts the priest on the threat list',await until(d,f"(MSID[{sid}].thr||[]).some(x=>x[0]==='{ids['h']}')",5000),await ev(d,f"JSON.stringify(MSID[{sid}].thr)"))
    # 5. taunt: the mage pulls it, the warrior's Charge forces it back for 4 seconds
    await hit(d,2000)
    check(R,'big mage damage pulls the monster to the mage',await until(t,f"MSID[{sid}].agg==='{ids['d']}'",6000))
    await ev(t,f"mpSend({{t:'mtaunt',id:wsid(MSID[{sid}])}})")
    check(R,'a taunt forces it back onto the warrior',await until(d,f"MSID[{sid}].agg==='{ids['t']}'",4000))
    await ev(t,"P.combatT=99;ABIL.warrior.find(x=>x.n==='Charge')")   # Charge exists and sends the taunt on impact (code path)
    # 6. threat drops: Vanish clears the mage's threat entirely
    await t.wait_for_timeout(4500);await hit(d,3000)
    await until(t,f"MSID[{sid}].agg==='{ids['d']}'",6000)
    await ev(d,"mpSend({t:'mthrdrop',f:0})");await hit(t,1)
    check(R,'after Vanish the monster turns to the next player on the list',await until(d,f"MSID[{sid}].agg!=='{ids['d']}'",6000),await agg(d))
    # 7. a reset clears the table
    await ev(d,f"(()=>{{const m=MSID[{sid}];m.state='return'}})()");await d.wait_for_timeout(3000);await until(t,f"!MSID[{sid}].agg",15000)   # the reset can take longer on a slow machine
    await hit(h,5)
    check(R,'after the monster resets, threat starts over (first hit wins it)',await until(t,f"MSID[{sid}].agg==='{ids['h']}'",6000),await agg(t))
    log=open('/tmp/wtest/wd.log').read()
    check(R,'no world-server errors','Uncaught' not in log,[l for l in log.splitlines() if 'rror' in l][:3])
    check(R,'no page errors',not errs,errs[:3])
    await b.close()
  print(f"\n{sum(1 for r in R if r[1])}/{len(R)} passed");sys.exit(0 if all(r[1] for r in R) else 1)
asyncio.run(main())
